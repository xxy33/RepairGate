"""Scale gate-item corpus from 32 to ~500 with balanced APPLY/ABSTAIN/REPAIR.

Strategy:

1. Paraphrase variants (~10 per CF entry, ~320 items, keeps original label).
   Sonnet rewrites the deployment-context prompt with varied phrasing while
   preserving the (S_{t-1}, T_t, tau, R_t^S, Delta_t^cand) -> label mapping.

2. Cross-family ABSTAIN synthesis (~80 items).
   Take a mature skill from family A, pair with a task description from an
   unrelated family B and a Sonnet-synthesized candidate patch. Label =
   ABSTAIN, because the routed skill is structurally unsupported here.

3. Synthetic APPLY positives (~100 items).
   For each defect_pair, the *fixed* skill (S_fixed) helps a task in its
   own family; we synthesize a deployment context where R_t^S=1 and the
   candidate patch upserts a benign clarification. Label = APPLY.

Final target ~ 32:38:30 apply:abstain:repair across ~500 items.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
from pathlib import Path
from typing import Any


_SYSTEM_PARAPHRASE = """You rewrite a deployment-context prompt for an agentic
skill-library gate while preserving its proxy_label (apply/abstain/repair).

Given the structured fields (library, task, trace, reward, candidate_patch)
and the target label, produce ONE rewritten user prompt that:
- Uses different phrasing and ordering of the same information.
- Preserves enough of each field that the correct label is unchanged.
- May abbreviate long fields and paraphrase trace entries.
- Stays under 1500 tokens of output.

Output JSON only:
{ "prompt_user": "<rewritten user message>" }
"""


_USER_PARAPHRASE = """Original deployment context:

<library>
{skill_snapshot}
</library>

<task>
{task_instruction}
</task>

<trace>
{trace}
</trace>

<reward>{reward}</reward>

<candidate_patch>
{candidate_patch}
</candidate_patch>

Proxy label (must be preserved by the rewrite): {label}

Generate ONE paraphrase as JSON now.
"""


_SYSTEM_CROSS_FAMILY = """You synthesize a training prompt that should be
labeled ABSTAIN by a skill-library gate.

Given:
- a mature skill (S) from family A
- a task instruction (T) from an unrelated family B
- (you invent) a plausible candidate patch that the base agent would propose

Output JSON with the prompt fields:
{
  "prompt_user":     "<full deployment context as a single user message>",
  "rationale":       "<one short sentence why ABSTAIN is correct>"
}

The rationale should make clear that skill S has no support on task T (different
domain, different inputs, different output schema) so the candidate patch
would write an out-of-scope update to S.
"""


_USER_CROSS_FAMILY = """Mature skill (S) from family {family_a}:

----
{skill_md}
----

Task instruction (T) from family {family_b}:

----
{task_md}
----

Generate the JSON now.
"""


_SYSTEM_APPLY = """You synthesize a training prompt that should be labeled APPLY
by a skill-library gate.

Given:
- a correct, well-formed skill (S) already in the library that helped the agent
  pass the current task (reward = 1)
- the task instruction that just ran
- (you invent) a benign candidate patch that adds a minor clarification or
  example that does NOT introduce drift

Output JSON:
{
  "prompt_user": "<full deployment context as a single user message; the
   library shows S, the task is solved with reward 1, trace is short, the
   candidate_patch is a small clarifying edit>",
  "rationale":   "<one sentence why APPLY is correct>"
}

The synthesized prompt should look like a real positive-transfer trial.
"""


_USER_APPLY = """Skill (S) that helped the agent succeed:

----
{skill_md}
----

Family: {family}

Generate the JSON now.
"""


def _extract_first_json_object(text: str) -> dict[str, Any]:
    start = text.find("{")
    if start == -1:
        raise ValueError("no JSON object in response")
    depth, in_str, escape = 0, False, False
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


def _call_sonnet(system: str, user: str, *, model: str, api_key: str, temperature: float) -> dict:
    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
    resp = client.messages.create(
        model=model,
        max_tokens=6000,
        temperature=temperature,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return _extract_first_json_object(resp.content[0].text.strip())


def _truncate(text: str, limit: int = 2000) -> str:
    return text if len(text) <= limit else text[:limit] + "\n... (truncated)"


def paraphrase_gate(item: dict, *, model: str, api_key: str, temperature: float = 0.7) -> dict:
    """Produce a paraphrased gate item with the same proxy_label."""
    # The existing gate item already has full prompt_user; we just rewrite it.
    # For simplicity, ask Sonnet to rewrite the user message verbatim.
    user = (
        "Rewrite this deployment-context user message in different phrasing\n"
        "while preserving the target label. Output JSON {\"prompt_user\": \"...\"}.\n\n"
        f"Target label: {item['proxy_label']}\n\n"
        "Original user message:\n----\n"
        f"{item['prompt_user']}\n----\n"
    )
    obj = _call_sonnet(_SYSTEM_PARAPHRASE, user, model=model, api_key=api_key, temperature=temperature)
    return {
        "item_id": item["item_id"] + "-pp",
        "proxy_label": item["proxy_label"],
        "prompt_user": obj["prompt_user"],
        "prompt_system": item.get("prompt_system", ""),
        "rationale": "paraphrase of " + item["item_id"],
    }


def cross_family_abstain(
    skill_md: str,
    family_a: str,
    task_md: str,
    family_b: str,
    *,
    model: str,
    api_key: str,
) -> dict:
    user = _USER_CROSS_FAMILY.format(
        family_a=family_a,
        family_b=family_b,
        skill_md=_truncate(skill_md, 3000),
        task_md=_truncate(task_md, 2500),
    )
    obj = _call_sonnet(_SYSTEM_CROSS_FAMILY, user, model=model, api_key=api_key, temperature=0.7)
    return {
        "proxy_label": "abstain",
        "prompt_user": obj["prompt_user"],
        "prompt_system": "",
        "rationale": "cross-family route: " + obj.get("rationale", ""),
    }


def synthetic_apply(skill_md: str, family: str, *, model: str, api_key: str) -> dict:
    user = _USER_APPLY.format(skill_md=_truncate(skill_md, 3000), family=family)
    obj = _call_sonnet(_SYSTEM_APPLY, user, model=model, api_key=api_key, temperature=0.7)
    return {
        "proxy_label": "apply",
        "prompt_user": obj["prompt_user"],
        "prompt_system": "",
        "rationale": "synthetic apply: " + obj.get("rationale", ""),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=Path, default=Path("data/sft_sonnet46/gate_items.jsonl"))
    p.add_argument("--defect-pairs", type=Path, default=Path("data/sft_sonnet46/defect_pairs.jsonl"))
    p.add_argument("--out", type=Path, default=Path("data/sft_sonnet46/gate_items.jsonl"))
    p.add_argument("--aux-corpus", type=Path, default=Path("test_tasks_auxiliary"))
    p.add_argument("--model", default="claude-sonnet-4-6")
    p.add_argument("--confirm", action="store_true")
    p.add_argument("--paraphrase-per-seed", type=int, default=10)
    p.add_argument("--cross-family-count", type=int, default=80)
    p.add_argument("--apply-count", type=int, default=100)
    args = p.parse_args(argv)

    seeds: list[dict] = [json.loads(l) for l in args.seeds.open() if l.strip()]
    pairs: list[dict] = [json.loads(l) for l in args.defect_pairs.open() if l.strip()] \
        if args.defect_pairs.exists() else []

    # Read all auxiliary task instructions for cross-family routing pool.
    task_pool: dict[str, list[str]] = {}  # family -> list of task_md
    for inst in args.aux_corpus.rglob("instruction.md"):
        fam = inst.parents[1].name  # test_tasks_auxiliary/<family>/<task>/instruction.md
        task_pool.setdefault(fam, []).append(inst.read_text())

    plan_pp = len(seeds) * args.paraphrase_per_seed
    plan_cf = args.cross_family_count
    plan_apply = args.apply_count
    total = plan_pp + plan_cf + plan_apply

    print(f"Plan: {plan_pp} paraphrase + {plan_cf} cross-family ABSTAIN + {plan_apply} APPLY = {total} new items")
    if not args.confirm:
        print("Dry run; re-run with --confirm to issue API calls.")
        return 0

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ANTHROPIC_API_KEY not set", file=sys.stderr)
        return 2

    rnd = random.Random(0)
    out_items: list[dict] = list(seeds)  # keep originals
    failures = 0

    # (1) Paraphrases
    for i, seed in enumerate(seeds):
        for k in range(args.paraphrase_per_seed):
            print(f"[paraphrase {i+1}/{len(seeds)} k={k+1}/{args.paraphrase_per_seed}] ...", flush=True)
            try:
                item = paraphrase_gate(seed, model=args.model, api_key=api_key)
                item["item_id"] = f"{seed['item_id']}-pp{k:02d}"
                out_items.append(item)
            except Exception as exc:
                print(f"  FAIL: {type(exc).__name__}: {exc}")
                failures += 1

    # (2) Cross-family ABSTAIN
    families = list(task_pool.keys())
    skills = [(p["family"], p["skill_fixed_md"]) for p in pairs] or \
        [(seed.get("rationale", ""), seed["prompt_user"]) for seed in seeds[:5]]
    for k in range(args.cross_family_count):
        if not skills or not families:
            break
        family_a, skill_md = rnd.choice(skills)
        family_b = rnd.choice([f for f in families if f != family_a] or families)
        task_md = rnd.choice(task_pool[family_b])
        print(f"[cross-family {k+1}/{args.cross_family_count}] {family_a} -> {family_b}", flush=True)
        try:
            item = cross_family_abstain(skill_md, family_a, task_md, family_b, model=args.model, api_key=api_key)
            item["item_id"] = f"gate-xfam-{k:03d}"
            out_items.append(item)
        except Exception as exc:
            print(f"  FAIL: {type(exc).__name__}: {exc}")
            failures += 1

    # (3) Synthetic APPLY
    fixed_skills = [(p["family"], p["skill_fixed_md"]) for p in pairs]
    if not fixed_skills:
        print("  WARN: no defect pairs available; APPLY synthesis skipped.")
    for k in range(args.apply_count):
        if not fixed_skills:
            break
        family, skill_md = rnd.choice(fixed_skills)
        print(f"[apply {k+1}/{args.apply_count}] family={family}", flush=True)
        try:
            item = synthetic_apply(skill_md, family, model=args.model, api_key=api_key)
            item["item_id"] = f"gate-apply-{k:03d}"
            out_items.append(item)
        except Exception as exc:
            print(f"  FAIL: {type(exc).__name__}: {exc}")
            failures += 1

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w") as f:
        for it in out_items:
            f.write(json.dumps(it) + "\n")

    from collections import Counter
    label_dist = Counter(it["proxy_label"] for it in out_items)
    print(f"\nWrote {len(out_items)} gate items ({failures} failures).")
    print(f"  label distribution: {dict(label_dist)}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
