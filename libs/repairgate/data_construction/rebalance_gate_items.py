"""Rebalance gate_items.jsonl to paper's 32:38:30 apply:abstain:repair distribution.

Inputs:
    data/sft_sonnet46/gate_items.jsonl        (current, possibly skewed)
    data/sft_sonnet46/defect_pairs.jsonl      (source for REPAIR synthesis)
    test_tasks_auxiliary/                     (source for task instructions)

What this does:
    1. Read current gate_items.jsonl.
    2. Downsample ABSTAIN to target (~190).
    3. For each defect_pair (S_bad, S_fixed), synthesize one REPAIR gate item
       where the prompt shows the library = S_bad and the candidate patch is
       a plausible "patcher proposes a wrong narrow refinement" -- gate should
       fire REPAIR.
    4. Top up APPLY via additional synthetic-apply calls (if needed).
    5. Write rebalanced corpus back to gate_items.jsonl.

Target (paper Appendix E.4): apply:abstain:repair ~ 32:38:30
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import sys
from pathlib import Path

from libs.repairgate.data_construction._async_helpers import run_with_concurrency
from libs.repairgate.data_construction.scale_up_gate_items import (
    _extract_first_json_object,
    _truncate,
)


_SYSTEM_REPAIR = """You synthesize a training prompt that should be labeled
REPAIR by a skill-library gate.

Given:
- a drift-prone skill (S_bad) currently in the library
- a task (T) from the same family where the skill caused failure
- (you invent) a candidate patch that the base agent would propose -- it
  tries to extend or modify S_bad in an unhelpful way (e.g., adding a wider
  applicability clause when the skill should be narrowed)

Output JSON:
{
  "prompt_user": "<full deployment context as a single user message; library
   contains S_bad; task is the failure case; trace shows the failure; reward
   = 0; candidate_patch is the unhelpful proposed edit>",
  "rationale":   "<one sentence why REPAIR is correct: gate should override
   the candidate patch with a structured field-level repair on S_bad>"
}

The synthesized trace should look realistic (3-6 tool-call style bullets that
show the agent applying S_bad incorrectly)."""


_USER_REPAIR = """Drift class: {drift_class}
Family: {family}
Skill name: {skill_id}

Drift-prone skill (S_bad):

----
{s_bad}
----

Generate the JSON now."""


async def _call_sonnet_async(client, system: str, user: str, *, model: str, temperature: float) -> dict:
    # Stream to keep the proxy connection active on slower responses.
    chunks: list[str] = []
    async with client.messages.stream(
        model=model,
        max_tokens=6000,
        temperature=temperature,
        system=system,
        messages=[{"role": "user", "content": user}],
    ) as stream:
        async for piece in stream.text_stream:
            chunks.append(piece)
    return _extract_first_json_object("".join(chunks).strip())


async def _synth_repair_async(client, pair: dict, *, model: str) -> dict:
    user = _USER_REPAIR.format(
        drift_class=pair["drift_class"],
        family=pair["family"],
        skill_id=pair["skill_id"],
        s_bad=_truncate(pair["skill_bad_md"], 3000),
    )
    obj = await _call_sonnet_async(client, _SYSTEM_REPAIR, user, model=model, temperature=0.7)
    return {
        "proxy_label": "repair",
        "prompt_user": obj["prompt_user"],
        "prompt_system": "",
        "rationale": "synthetic repair: " + obj.get("rationale", ""),
    }


_SYSTEM_APPLY_REBAL = """You synthesize a training prompt that should be labeled APPLY
by a skill-library gate.

Given a correct skill (S) that helped the agent succeed, and its family,
output JSON {"prompt_user": "...", "rationale": "..."} where the prompt
shows: library contains S, task succeeded with reward 1, trace is short
and clean, candidate_patch is a small benign clarification (e.g. add a usage
example, fix a typo, append a non-restrictive comment) that should be APPLY-ed."""

_USER_APPLY_REBAL = """Skill (S):

----
{skill_md}
----

Family: {family}

Generate JSON now."""


async def _synth_apply_async(client, skill_md: str, family: str, *, model: str) -> dict:
    user = _USER_APPLY_REBAL.format(skill_md=_truncate(skill_md, 3000), family=family)
    obj = await _call_sonnet_async(client, _SYSTEM_APPLY_REBAL, user, model=model, temperature=0.7)
    return {
        "proxy_label": "apply",
        "prompt_user": obj["prompt_user"],
        "prompt_system": "",
        "rationale": "synthetic apply: " + obj.get("rationale", ""),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--gate-items", type=Path, default=Path("data/sft_sonnet46/gate_items.jsonl"))
    p.add_argument("--defect-pairs", type=Path, default=Path("data/sft_sonnet46/defect_pairs.jsonl"))
    p.add_argument("--out", type=Path, default=Path("data/sft_sonnet46/gate_items.jsonl"))
    p.add_argument("--model", default="claude-sonnet-4-6")
    p.add_argument("--confirm", action="store_true")
    p.add_argument(
        "--target-counts",
        default="apply:160,abstain:190,repair:150",
        help="Target absolute counts per label (paper ratio 32:38:30 of 500).",
    )
    p.add_argument("--concurrency", type=int, default=10)
    args = p.parse_args(argv)

    targets: dict[str, int] = {}
    for spec in args.target_counts.split(","):
        k, n = spec.split(":")
        targets[k.strip()] = int(n.strip())

    items = [json.loads(l) for l in args.gate_items.open() if l.strip()]
    pairs = [json.loads(l) for l in args.defect_pairs.open() if l.strip()] \
        if args.defect_pairs.exists() else []

    rnd = random.Random(7)

    # Current buckets
    buckets: dict[str, list[dict]] = {"apply": [], "abstain": [], "repair": []}
    for it in items:
        buckets.setdefault(it["proxy_label"], []).append(it)

    print(f"Current: {dict((k, len(v)) for k, v in buckets.items())}")
    print(f"Targets: {targets}")

    plan_repair = max(0, targets["repair"] - len(buckets["repair"]))
    plan_apply = max(0, targets["apply"] - len(buckets["apply"]))
    plan_abstain_drop = max(0, len(buckets["abstain"]) - targets["abstain"])

    print(f"Plan: synthesize {plan_repair} REPAIR + {plan_apply} APPLY; downsample ABSTAIN by {plan_abstain_drop}")
    if not args.confirm:
        print("Dry run; re-run with --confirm.")
        return 0

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ANTHROPIC_API_KEY not set", file=sys.stderr)
        return 2

    asyncio.run(
        _run_synthesis(
            pairs=pairs,
            buckets=buckets,
            plan_repair=plan_repair,
            plan_apply=plan_apply,
            model=args.model,
            api_key=api_key,
            concurrency=args.concurrency,
            rnd=rnd,
        )
    )

    # Downsample ABSTAIN
    if plan_abstain_drop > 0:
        rnd.shuffle(buckets["abstain"])
        buckets["abstain"] = buckets["abstain"][: targets["abstain"]]

    # Merge + shuffle + emit
    out: list[dict] = buckets["apply"] + buckets["abstain"] + buckets["repair"]
    rnd.shuffle(out)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w") as f:
        for it in out:
            f.write(json.dumps(it) + "\n")

    from collections import Counter
    dist = Counter(it["proxy_label"] for it in out)
    pct = {k: round(100 * v / len(out), 1) for k, v in dist.items()}
    print(f"\nWrote {len(out)} gate items.")
    print(f"  final distribution: {dict(dist)}  ({pct})")
    return 0


async def _run_synthesis(
    *,
    pairs: list,
    buckets: dict,
    plan_repair: int,
    plan_apply: int,
    model: str,
    api_key: str,
    concurrency: int,
    rnd: random.Random,
) -> None:
    import anthropic
    import httpx

    client = anthropic.AsyncAnthropic(
        api_key=api_key,
        timeout=httpx.Timeout(600.0, connect=20.0, read=600.0, write=60.0),
        max_retries=2,
    )
    sem = asyncio.Semaphore(concurrency)
    done_repair = 0
    done_apply = 0
    lock = asyncio.Lock()

    async def one_repair(idx: int) -> None:
        nonlocal done_repair
        pair = rnd.choice(pairs)
        async with sem:
            try:
                item = await _synth_repair_async(client, pair, model=model)
                item["item_id"] = f"gate-repair-syn-{idx:03d}"
                async with lock:
                    buckets["repair"].append(item)
                    done_repair += 1
                    if done_repair % 20 == 0 or done_repair == plan_repair:
                        print(f"  repair progress: {done_repair}/{plan_repair}", flush=True)
            except Exception as exc:
                async with lock:
                    done_repair += 1
                print(f"  FAIL repair-{idx}: {type(exc).__name__}", flush=True)

    async def one_apply(idx: int) -> None:
        nonlocal done_apply
        pair = rnd.choice(pairs)
        async with sem:
            try:
                item = await _synth_apply_async(client, pair["skill_fixed_md"], pair["family"], model=model)
                item["item_id"] = f"gate-apply-syn-{idx:03d}"
                async with lock:
                    buckets["apply"].append(item)
                    done_apply += 1
                    if done_apply % 20 == 0 or done_apply == plan_apply:
                        print(f"  apply progress: {done_apply}/{plan_apply}", flush=True)
            except Exception as exc:
                async with lock:
                    done_apply += 1
                print(f"  FAIL apply-{idx}: {type(exc).__name__}", flush=True)

    repair_tasks = [one_repair(k) for k in range(plan_repair)] if pairs else []
    apply_tasks = [one_apply(k) for k in range(plan_apply)] if pairs else []
    print(f"Dispatching {len(repair_tasks)} REPAIR + {len(apply_tasks)} APPLY (concurrency={concurrency})", flush=True)
    await asyncio.gather(*repair_tasks, *apply_tasks)
    await client.close()


if __name__ == "__main__":
    raise SystemExit(main())
