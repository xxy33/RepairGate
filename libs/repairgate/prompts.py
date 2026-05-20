"""Prompt templates for RepairGate.

Two tasks share a backbone but use different prompts:
    - repair: given (skill, trace) → produce edit action sequence
    - gate:   given (skill, env_context) → produce apply/abstain/request_repair

During SFT we use both prompts; GRPO rollout uses a prompt based on the query.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

from libs.repairgate.data import RepairDatasetEntry


# ----------------------- System Prompts -----------------------

REPAIR_SYSTEM_PROMPT = """You are RepairGate, a skill library maintainer.

Your job: given a skill file (SKILL.md) that was used on a task and the task's\
 failure trace, decide what structured edits to apply to the skill to prevent\
 similar failures in the future.

Output a sequence of edit actions in this exact format:

ACTION: <ACTION_NAME>
TARGET: <target_path>
PATCH: "<content>"
---
ACTION: <next>
...

Available actions:
- ADD_PRECONDITION: add a precondition/constraint that narrows when the skill applies.
  TARGET: "description" or section name. PATCH: the new condition text.
- TIGHTEN_WHEN_TO_APPLY: rewrite the description.when_to_apply to be more specific.
  TARGET: "description". PATCH: full new description text.
- ADD_COUNTEREXAMPLE: append a counterexample warning to Anti-patterns section.
  TARGET: "body.examples" or "body.antipatterns". PATCH: warning text.
- DELETE_CLAUSE: remove a specific clause/section/line from the skill.
  TARGET: regex pattern or literal substring. PATCH: empty.
- SPLIT: split the skill into two narrower skills. TARGET: sibling_skill_name. PATCH: new skill summary.
- MERGE: merge this skill with another. TARGET: other_skill_id. PATCH: rationale.
- NOOP: leave unchanged.

Rules:
- Prefer minimal edits; fix the specific failure cause, not broad rewrites.
- If the trace shows the skill was fundamentally misapplied (wrong domain),\
 prefer TIGHTEN_WHEN_TO_APPLY over rewriting content.
- If the trace shows the same mistake appears across sessions, use ADD_COUNTEREXAMPLE.
- Use NOOP only if the trace does not justify a change."""


GATE_SYSTEM_PROMPT = """You are RepairGate's application gate.

Your job: given a skill and a new task's context, decide whether to:
  APPLY          - use the skill as-is
  ABSTAIN        - do NOT use the skill (skill does not apply to this task)
  REQUEST_REPAIR - the skill is relevant but needs modification first

Output exactly one line:

DECISION: <APPLY | ABSTAIN | REQUEST_REPAIR>
REASON: <brief 1-2 sentence justification>

Prefer ABSTAIN over applying a potentially mismatched skill: false-apply is more\
 costly than false-abstain (drift propagates, abstention only wastes one call).
"""


# ----------------------- User Prompts -----------------------


def build_repair_user_prompt(entry: RepairDatasetEntry) -> str:
    """Build the user prompt for the repair head."""
    skill_block = entry.skill_before_md or "(empty library — skill does not exist yet)"

    trace_block = _compact_trace(entry.failure_trace, max_steps=20, max_chars_per_step=400)

    failed_tests = (
        ", ".join(entry.failed_tests) if entry.failed_tests else "(none; task passed)"
    )

    return f"""[TASK]
Family: {entry.family}
Task:   {entry.task}
Verifier passed: {entry.verifier_passed}
Failed tests: {failed_tests}

[CURRENT SKILL]
{skill_block}

[COMPACTED EXECUTION TRACE]
{trace_block}

[AGENT'S FINAL MESSAGE]
{entry.agent_final_message[:600]}

[INSTRUCTION]
Produce a structured edit action sequence to improve the skill based on this trace.
If the trace does not justify a change, output: ACTION: NOOP
"""


def build_gate_user_prompt(entry: RepairDatasetEntry) -> str:
    """Build the user prompt for the gate head."""
    skill_block = entry.skill_before_md or "(empty library)"

    return f"""[CANDIDATE SKILL]
{skill_block}

[NEW TASK CONTEXT]
Family: {entry.family}
Task:   {entry.task}

Task summary:
{entry.task_summary[:1500]}

[INSTRUCTION]
Decide whether to apply, abstain, or request repair of the skill for this task."""


# ----------------------- Target (SFT labels) -----------------------


def build_repair_target(entry: RepairDatasetEntry) -> str:
    """Build the SFT target for repair head.

    For Phase 0/1 (SFT), we have two options:
      (a) Reconstruct edit action sequence from (skill_before, teacher_skill_after) by diffing
      (b) Use a FREE-FORM target = teacher_skill_after directly (no action grammar)

    Option (a) is more principled but harder; Option (b) lets the model learn
    to regenerate the edited skill, and the action parser at eval time still
    produces discrete actions via comparison. We START with (b) for SFT then
    introduce action grammar during GRPO.

    TODO: implement action-space diffing (phase 2).
    """
    if not entry.teacher_skill_after_md:
        return "ACTION: NOOP\n"
    # For SFT, train model to output NEW SKILL directly (simpler signal)
    # During GRPO we can switch to ACTION grammar.
    return f"""[NEW_SKILL]
{entry.teacher_skill_after_md}
"""


def build_gate_target(entry: RepairDatasetEntry) -> str:
    """Build the SFT target for gate head."""
    decision = entry.gate_label.upper()
    # Simple reason based on outcome
    if decision == "APPLY":
        reason = "Task succeeded with the current skill; no modification needed."
    elif decision == "ABSTAIN":
        reason = "Current skill's scope does not cover this task; using it would likely cause drift."
    else:
        reason = "Skill is relevant but current trace shows failure modes that need addressing."
    return f"DECISION: {decision}\nREASON: {reason}\n"


# ----------------------- SFT format (ChatML for Qwen) -----------------------


def entry_to_sft_messages(
    entry: RepairDatasetEntry, head: str
) -> list[dict[str, str]]:
    """Convert one entry into chat messages for a specific head.

    Args:
        entry: RepairDatasetEntry
        head:  'repair' or 'gate'
    Returns:
        list of {"role": "system"/"user"/"assistant", "content": str}
    """
    if head == "repair":
        return [
            {"role": "system", "content": REPAIR_SYSTEM_PROMPT},
            {"role": "user", "content": build_repair_user_prompt(entry)},
            {"role": "assistant", "content": build_repair_target(entry)},
        ]
    if head == "gate":
        return [
            {"role": "system", "content": GATE_SYSTEM_PROMPT},
            {"role": "user", "content": build_gate_user_prompt(entry)},
            {"role": "assistant", "content": build_gate_target(entry)},
        ]
    raise ValueError(f"Unknown head: {head}")


# ----------------------- Helpers -----------------------


def _compact_trace(
    steps: list[dict[str, Any]], max_steps: int, max_chars_per_step: int
) -> str:
    """Format trajectory steps into a readable block."""
    if not steps:
        return "(no trace available)"

    out: list[str] = []
    shown = steps[:max_steps]
    if len(steps) > max_steps:
        out.append(f"(showing first {max_steps} of {len(steps)} steps)")

    for i, step in enumerate(shown):
        source = step.get("source", "?")
        msg = step.get("message") or ""
        if not msg and step.get("tool_calls"):
            tc = step["tool_calls"]
            if isinstance(tc, list) and tc:
                msg = f"(tool: {tc[0].get('name', '?')} args={str(tc[0].get('arguments', ''))[:150]})"
        obs = step.get("observation") or ""
        if msg and len(msg) > max_chars_per_step:
            msg = msg[:max_chars_per_step] + "...[truncated]"
        if obs and len(obs) > max_chars_per_step:
            obs = obs[:max_chars_per_step] + "...[truncated]"

        out.append(f"--- Step {i} [{source}] ---")
        if msg:
            out.append(msg)
        if obs:
            out.append(f"[obs] {obs}")
    return "\n".join(out)


# ----------------------- Build SFT JSONL ----------------------


def build_sft_jsonl(
    entries: list[RepairDatasetEntry],
    output_path,
    heads: tuple[str, ...] = ("repair", "gate"),
) -> int:
    """Convert repair-dataset entries into SFT JSONL format.

    Each entry produces up to len(heads) training samples.
    Format: {"messages": [{"role": ..., "content": ...}, ...]}
    """
    from pathlib import Path

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    n = 0
    with output_path.open("w") as f:
        for entry in entries:
            for head in heads:
                msgs = entry_to_sft_messages(entry, head)
                f.write(json.dumps({"messages": msgs}, ensure_ascii=False) + "\n")
                n += 1
    return n


# ----------------------- CLI ----------------------


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    from libs.repairgate.data import load_jsonl

    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", type=Path, required=True,
                    help="repair_dataset.jsonl from data.py")
    ap.add_argument("--output", type=Path, required=True,
                    help="SFT jsonl path")
    ap.add_argument("--heads", nargs="+", default=["repair", "gate"])
    args = ap.parse_args()

    entries = list(load_jsonl(args.dataset))
    n = build_sft_jsonl(entries, args.output, tuple(args.heads))
    print(f"Input: {len(entries)} repair entries")
    print(f"Output: {n} SFT samples (heads={args.heads}) -> {args.output}")
