"""Scale Phase-6 repair-item corpus from 10 seeds to ~500 items.

For each (S_bad, S_fixed) seed in defect_pairs.jsonl we ask Sonnet 4.6 to
produce ~50 variants. Each variant is one of:

    - alt_fixed   : a different correct S_fixed (different wording, same intent)
    - alt_bad     : a different S_bad that exhibits the same drift mechanism
    - mixed       : both sides perturbed jointly

Each variant is paired with the corresponding ``gold_edit_sequence`` derived
by ``diff_to_action_sequence``. The output extends defect_pairs.jsonl in-place
and is consumed by repair_item_builder on the next orchestrate run.

Target distribution (paper Appendix E.4):
    D1 ~ 125, D2 ~ 125, D3 ~ 125, mixed ~ 75, edge ~ 50  --> 500 total
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

from libs.repairgate.data_construction.defect_injection import (
    diff_to_action_sequence,
)


_SYSTEM_VARIANT = """You are augmenting a training corpus for an agentic skill-library maintainer.
Given one (S_bad, S_fixed) pair, you produce a *new* (S_bad', S_fixed') variant
that exhibits the SAME drift mechanism but differs surface-textually.

Output EXACTLY this format, with the two markdown blocks unescaped and
unmodified between the markers:

===SBAD_START===
<full perturbed S_bad SKILL.md markdown here, verbatim>
===SBAD_END===
===SFIXED_START===
<full perturbed S_fixed SKILL.md markdown, same kind of fix>
===SFIXED_END===

Rules:
- Preserve the drift class (D1/D2/D3/mixed/edge) -- the mechanism stays the same.
- Vary one or more of: skill name/title, specific example values, surrounding
  context paragraphs, count and wording of preconditions, anti-pattern phrasing,
  numeric thresholds, file-path examples.
- The diff between your new (S_bad', S_fixed') should be similar in *kind* to
  the original (S_bad, S_fixed) diff but not identical.
- Each variant must be self-contained (not reference the original).
- Do not emit commentary, fences, or anything outside the four markers.
- Do not escape characters inside the markdown blocks; emit them verbatim."""


_USER_TEMPLATE = """Drift class: {drift_class}
Family: {family}
Skill: {skill_id}

Original S_bad:
----
{s_bad}
----

Original S_fixed (correct version):
----
{s_fixed}
----

Generate one variant (S_bad', S_fixed') JSON below. Make it textually distinct
from the originals while exhibiting the same drift mechanism.
"""


def _extract_first_json_object(text: str) -> dict[str, Any]:
    """Legacy JSON parser kept for any caller that still uses it."""
    start = text.find("{")
    if start == -1:
        raise ValueError("no JSON object in response")
    depth = 0
    in_str = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start : i + 1])
    raise ValueError("unterminated JSON object")


_SBAD_OPEN = "===SBAD_START==="
_SBAD_CLOSE = "===SBAD_END==="
_SFIXED_OPEN = "===SFIXED_START==="
_SFIXED_CLOSE = "===SFIXED_END==="


def _extract_delimited(text: str) -> dict[str, str]:
    """Parse the marker-delimited output of the variant prompt.

    Returns {"skill_bad_md": ..., "skill_fixed_md": ...}.
    Raises ValueError if any marker is missing or out of order.
    """
    def _between(open_tag: str, close_tag: str) -> str:
        i = text.find(open_tag)
        if i < 0:
            raise ValueError(f"missing marker {open_tag!r}")
        j = text.find(close_tag, i + len(open_tag))
        if j < 0:
            raise ValueError(f"missing marker {close_tag!r}")
        return text[i + len(open_tag) : j].strip("\n")

    return {
        "skill_bad_md": _between(_SBAD_OPEN, _SBAD_CLOSE),
        "skill_fixed_md": _between(_SFIXED_OPEN, _SFIXED_CLOSE),
    }


async def _call_sonnet_async(client, system: str, user: str, *, model: str, temperature: float) -> dict:
    # Largest seed (D1-hwpx) takes ~200s and emits ~12.7K tokens. Default
    # httpx read timeout (~10min) is fine when streaming; without streaming
    # local proxies (clash/v2ray) drop the idle connection after ~2-5 min.
    chunks: list[str] = []
    async with client.messages.stream(
        model=model,
        max_tokens=16384,
        temperature=temperature,
        system=system,
        messages=[{"role": "user", "content": user}],
    ) as stream:
        async for piece in stream.text_stream:
            chunks.append(piece)
    text = "".join(chunks).strip()
    return _extract_delimited(text)


async def generate_variant_async(
    client,
    seed: dict,
    *,
    model: str,
    temperature: float = 0.8,
) -> dict:
    user = _USER_TEMPLATE.format(
        drift_class=seed["drift_class"],
        family=seed["family"],
        skill_id=seed["skill_id"],
        s_bad=seed["skill_bad_md"],
        s_fixed=seed["skill_fixed_md"],
    )
    obj = await _call_sonnet_async(client, _SYSTEM_VARIANT, user, model=model, temperature=temperature)
    return obj


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument(
        "--seeds",
        type=Path,
        default=Path("data/sft_sonnet46/defect_pairs.jsonl"),
        help="Existing defect-pairs JSONL acting as seeds.",
    )
    p.add_argument(
        "--out",
        type=Path,
        default=Path("data/sft_sonnet46/defect_pairs.jsonl"),
        help="Output JSONL (defaults to overwriting in-place after merge).",
    )
    p.add_argument("--model", default="claude-sonnet-4-6")
    p.add_argument("--confirm", action="store_true")
    p.add_argument("--variants-per-seed", type=int, default=50)
    p.add_argument("--temperature", type=float, default=0.8)
    p.add_argument(
        "--concurrency",
        type=int,
        default=10,
        help="Max concurrent Anthropic API calls (default 10).",
    )
    p.add_argument(
        "--target-counts",
        default="D1:125,D2:125,D3:125,mixed:75,edge:50",
        help="Comma-separated per-drift-class quotas.",
    )
    args = p.parse_args(argv)

    seeds: list[dict] = []
    with args.seeds.open() as f:
        for line in f:
            line = line.strip()
            if line:
                seeds.append(json.loads(line))
    if not seeds:
        print(f"No seeds found in {args.seeds}", file=sys.stderr)
        return 2

    # Compute quota per seed.
    quotas: dict[str, int] = {}
    for spec in args.target_counts.split(","):
        cls, n = spec.split(":")
        quotas[cls.strip()] = int(n.strip())

    seeds_by_cls: dict[str, list[dict]] = {}
    for s in seeds:
        seeds_by_cls.setdefault(s["drift_class"], []).append(s)

    plan: list[tuple[dict, int]] = []  # (seed, n_variants_to_generate)
    for cls, target_n in quotas.items():
        pool = seeds_by_cls.get(cls, [])
        if not pool:
            print(f"  WARN: no seed for class {cls}; skipping its quota of {target_n}")
            continue
        # Distribute target_n across seeds as evenly as possible.
        per = target_n // len(pool)
        remainder = target_n % len(pool)
        for i, seed in enumerate(pool):
            n = per + (1 if i < remainder else 0)
            plan.append((seed, n))

    total = sum(n for _, n in plan)
    print(f"Plan: {total} variants across {len(plan)} seeds.")
    if not args.confirm:
        for seed, n in plan:
            print(f"  {seed['drift_id']:<40} class={seed['drift_class']} -> {n} variants")
        print("\nDry run; re-run with --confirm to issue API calls.")
        return 0

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ANTHROPIC_API_KEY not set", file=sys.stderr)
        return 2

    new_pairs: list[dict] = list(seeds)  # preserve originals
    # Incremental progress: write each new variant as soon as it returns.
    # The .inprogress.jsonl file is the source of truth across restarts:
    # if it exists from a prior run, we resume — already-produced uids are
    # skipped and new variants are appended.
    incremental_path = args.out.with_suffix(".inprogress.jsonl")
    incremental_path.parent.mkdir(parents=True, exist_ok=True)

    completed_uids: set[str] = set()
    if incremental_path.exists() and incremental_path.stat().st_size > 0:
        for line in incremental_path.open():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue  # tolerate a partial last line from a hard kill
            uid = obj.get("drift_id")
            if uid:
                completed_uids.add(uid)
                new_pairs.append(obj)
        print(f"Resume: found {len(completed_uids)} already-completed variants in {incremental_path.name}")

    asyncio.run(
        _run_all(
            plan=plan,
            new_pairs=new_pairs,
            model=args.model,
            api_key=api_key,
            temperature=args.temperature,
            concurrency=args.concurrency,
            incremental_out=incremental_path,
            completed_uids=completed_uids,
        )
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w") as f:
        for p_ in new_pairs:
            f.write(json.dumps(p_) + "\n")
    print(f"\nWrote {len(new_pairs)} pairs -> {args.out}")
    print(f"  (incremental copy at {incremental_path})")
    return 0


async def _run_all(
    *,
    plan: list,
    new_pairs: list,
    model: str,
    api_key: str,
    temperature: float,
    concurrency: int,
    incremental_out: Path | None = None,
    completed_uids: set[str] | None = None,
) -> None:
    import anthropic
    import httpx

    completed_uids = completed_uids or set()
    # 10-min total budget per request; small connect timeout fails fast on
    # dead proxies; large read/write covers long streaming responses.
    client = anthropic.AsyncAnthropic(
        api_key=api_key,
        timeout=httpx.Timeout(600.0, connect=20.0, read=600.0, write=60.0),
        max_retries=2,
    )
    sem = asyncio.Semaphore(concurrency)
    total_planned = sum(n for _, n in plan)
    done = len(completed_uids)
    succeeded = len(completed_uids)
    failed = 0
    lock = asyncio.Lock()
    # Append mode — never truncates; survives kills.
    fh = incremental_out.open("a") if incremental_out else None
    if completed_uids:
        print(f"Skipping {len(completed_uids)} previously-completed variants.", flush=True)

    async def one_call(seed: dict, var_idx: int) -> None:
        nonlocal done, succeeded, failed
        uid = f"{seed['drift_id']}-var{var_idx:03d}"
        if uid in completed_uids:
            return
        async with sem:
            try:
                v = await generate_variant_async(client, seed, model=model, temperature=temperature)
                s_bad = v["skill_bad_md"]
                s_fixed = v["skill_fixed_md"]
                edit_seq = diff_to_action_sequence(s_bad, s_fixed, seed["drift_class"])
                entry = {
                    "drift_id": uid,
                    "drift_class": seed["drift_class"],
                    "family": seed["family"],
                    "skill_id": seed["skill_id"],
                    "skill_bad_md": s_bad,
                    "skill_fixed_md": s_fixed,
                    "gold_edit_sequence": edit_seq,
                    "source_trial_uri": seed.get("source_trial_uri", ""),
                }
                async with lock:
                    new_pairs.append(entry)
                    if fh is not None:
                        fh.write(json.dumps(entry) + "\n")
                        fh.flush()
                        os.fsync(fh.fileno())
                    succeeded += 1
                    done += 1
                    if done % 10 == 0 or done == total_planned:
                        print(
                            f"  progress: {done}/{total_planned} "
                            f"(succ={succeeded} fail={failed})",
                            flush=True,
                        )
            except Exception as exc:
                async with lock:
                    failed += 1
                    done += 1
                print(f"  FAIL {uid}: {type(exc).__name__}: {str(exc)[:80]}", flush=True)

    tasks = []
    for seed, n in plan:
        for k in range(n):
            tasks.append(one_call(seed, k))
    print(f"Dispatching {len(tasks)} calls (skip={len(completed_uids)}) with concurrency={concurrency} ...", flush=True)
    await asyncio.gather(*tasks)
    await client.close()
    if fh is not None:
        fh.close()


if __name__ == "__main__":
    raise SystemExit(main())
