"""RepairGate as drop-in replacement for SkillFlow's SkillPatchEvolver.

Usage:
    # In iterative_shared_skills_runner, replace:
    #   evolver = SkillPatchEvolver(model_name=..., ...)
    # with:
    #   evolver = RLSkillPatchEvolver(policy_ckpt="/path/to/trained_qwen")

The adapter exposes the same interface as SkillPatchEvolver:
    evolver.propose(snapshot, trajectory, outcome) -> patch_dict
    (where patch_dict = {"summary", "upsert_files", "delete_paths"})

This lets us evaluate RepairGate on the full 166-task benchmark by simply
changing which evolver instance is constructed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from libs.repairgate.action_space import (
    EditAction,
    apply_edit_sequence,
    parse_edit_sequence,
)
from libs.repairgate.data import RepairDatasetEntry
from libs.repairgate.prompts import (
    GATE_SYSTEM_PROMPT,
    REPAIR_SYSTEM_PROMPT,
    build_gate_user_prompt,
    build_repair_user_prompt,
)


# ---------------------- Policy interface ----------------------


class RepairGatePolicy(Protocol):
    """Minimal interface the trained model must satisfy."""

    def generate(
        self,
        system: str,
        user: str,
        max_new_tokens: int = 1024,
        temperature: float = 0.0,
    ) -> str:
        """Return the raw assistant string."""
        ...


# ---------------------- Concrete policy implementations ----------------------


class VLLMPolicy:
    """Policy backed by a vLLM server (high throughput inference)."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000/v1",
        api_key: str = "dummy",
        model: str = "qwen3.5-9b-repairgate",
    ) -> None:
        import openai

        self._client = openai.OpenAI(base_url=base_url, api_key=api_key)
        self._model = model

    def generate(self, system, user, max_new_tokens=1024, temperature=0.0):
        resp = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            max_tokens=max_new_tokens,
            temperature=temperature,
        )
        return resp.choices[0].message.content or ""


class MockPolicy:
    """Deterministic mock for offline testing without GPU."""

    def generate(self, system, user, max_new_tokens=1024, temperature=0.0):
        if "Your job: given a skill" in system:
            # repair head
            return (
                "ACTION: TIGHTEN_WHEN_TO_APPLY\n"
                "TARGET: description\n"
                'PATCH: "only when input contains xlsx data"\n'
                "---\n"
                "ACTION: ADD_COUNTEREXAMPLE\n"
                "TARGET: body.antipatterns\n"
                'PATCH: "Do NOT apply when task is unrelated to tabular data."'
            )
        # gate head
        return "DECISION: REQUEST_REPAIR\nREASON: Skill may benefit from tightening scope."


# ---------------------- RLSkillPatchEvolver ----------------------


@dataclass
class RLSkillPatchOutcome:
    """Mimics SkillFlow's SkillPatchOutcome."""

    summary: str = ""
    upsert_files: dict[str, str] = None  # type: ignore
    delete_paths: list[str] = None  # type: ignore
    gate_decision: str = ""  # apply / abstain / request_repair
    attempt_modes: list[str] = None  # type: ignore
    successful_attempt_kind: str = "repairgate"

    def __post_init__(self):
        if self.upsert_files is None:
            self.upsert_files = {}
        if self.delete_paths is None:
            self.delete_paths = []
        if self.attempt_modes is None:
            self.attempt_modes = ["repairgate"]

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "summary": self.summary,
            "upsert_files": self.upsert_files,
            "delete_paths": self.delete_paths,
            "gate_decision": self.gate_decision,
            "attempt_modes": self.attempt_modes,
            "successful_attempt_kind": self.successful_attempt_kind,
        }


class RLSkillPatchEvolver:
    """Drop-in replacement for SkillPatchEvolver that uses the trained RepairGate policy.

    Behaves like SkillPatchEvolver from the caller's perspective:
      - propose(snapshot, trajectory_steps, outcome) -> patch dict
      - apply_patch(shared_skills_root, patch) (inherited behavior)
    """

    def __init__(
        self,
        policy: RepairGatePolicy,
        max_new_tokens: int = 2048,
        temperature: float = 0.0,
        use_gate: bool = True,
    ) -> None:
        self._policy = policy
        self._max_new_tokens = max_new_tokens
        self._temperature = temperature
        self._use_gate = use_gate

    # ---------------- Main interface ----------------

    def propose(
        self,
        snapshot: dict[str, Any],
        trajectory: list[dict[str, Any]],
        outcome: dict[str, Any],
    ) -> dict[str, Any]:
        """Produce a patch (summary + upsert_files + delete_paths) for this trial.

        Args:
            snapshot: { "skills": {skill_id: skill_md_content, ...}, "current": ... }
            trajectory: list of compacted step dicts from TrajectoryCompactor.
            outcome: { "reward", "verifier_passed", "failed_tests", "task_name", ... }
        """
        entry = _build_entry_from_snapshot(snapshot, trajectory, outcome)

        # 1. Gate: decide whether to patch at all
        if self._use_gate:
            gate_output = self._policy.generate(
                system=GATE_SYSTEM_PROMPT,
                user=build_gate_user_prompt(entry),
                max_new_tokens=256,
                temperature=self._temperature,
            )
            gate_decision = _parse_gate_output(gate_output)
        else:
            gate_decision = "request_repair"

        # If gate says "apply" (skill works), produce NOOP patch
        if gate_decision == "apply":
            return RLSkillPatchOutcome(
                summary="Gate: apply (skill works as-is, no patch needed).",
                gate_decision=gate_decision,
            ).to_json_dict()

        # If gate says "abstain" (skill doesn't apply), delete or skip
        if gate_decision == "abstain":
            # Conservative: don't delete from library, just skip patching
            return RLSkillPatchOutcome(
                summary="Gate: abstain (skill does not apply to this task).",
                gate_decision=gate_decision,
            ).to_json_dict()

        # 2. Repair: generate edit actions
        repair_output = self._policy.generate(
            system=REPAIR_SYSTEM_PROMPT,
            user=build_repair_user_prompt(entry),
            max_new_tokens=self._max_new_tokens,
            temperature=self._temperature,
        )

        # Parse & apply edits
        upsert_files, delete_paths, summary = self._materialize_patch(
            entry.skill_id,
            entry.skill_before_md,
            repair_output,
        )

        return RLSkillPatchOutcome(
            summary=summary,
            upsert_files=upsert_files,
            delete_paths=delete_paths,
            gate_decision=gate_decision,
        ).to_json_dict()

    # ---------------- Helpers ----------------

    def _materialize_patch(
        self,
        skill_id: str,
        skill_before: str,
        repair_output: str,
    ) -> tuple[dict[str, str], list[str], str]:
        """Convert raw repair output into (upsert_files, delete_paths, summary).

        Two supported output formats:
        1. Action-grammar: ACTION: ... / TARGET: ... / PATCH: ...
           - parsed, applied to skill_before to produce new content
        2. Free-form: [NEW_SKILL]\n<full SKILL.md content>
           - extracted directly as upsert content
        """
        new_skill_content = ""

        # Check for free-form [NEW_SKILL] marker
        if "[NEW_SKILL]" in repair_output:
            _, _, tail = repair_output.partition("[NEW_SKILL]")
            new_skill_content = tail.strip()
        else:
            # Parse as action grammar
            edits = parse_edit_sequence(repair_output)
            if any(e.action == EditAction.NOOP and len(edits) == 1 for e in edits):
                return {}, [], "NOOP"
            if skill_before:
                new_skill_content = apply_edit_sequence(skill_before, edits)
            else:
                # No existing skill + action grammar: create a minimal skill from actions
                new_skill_content = _synthesize_skill_from_edits(skill_id or "new-skill", edits)

        if not new_skill_content.strip():
            return {}, [], "(empty patch)"

        target_id = skill_id or _extract_skill_name(new_skill_content) or "new-skill"
        upsert_path = f"{target_id}/SKILL.md"

        return (
            {upsert_path: new_skill_content},
            [],
            f"RepairGate patch for {target_id}",
        )


# ---------------------- Support helpers ----------------------


def _parse_gate_output(raw: str) -> str:
    """Extract lowercase decision from gate head output."""
    for line in raw.splitlines():
        line = line.strip()
        if line.upper().startswith("DECISION:"):
            _, _, val = line.partition(":")
            d = val.strip().lower()
            if d in ("apply", "abstain", "request_repair"):
                return d
            if "apply" in d:
                return "apply"
            if "abstain" in d:
                return "abstain"
            if "repair" in d:
                return "request_repair"
    # Default: ask for repair
    return "request_repair"


def _extract_skill_name(skill_md: str) -> str:
    """Extract 'name:' from YAML frontmatter."""
    import re

    m = re.search(r"^name:\s*(\S+)", skill_md, re.MULTILINE)
    return m.group(1).strip() if m else ""


def _synthesize_skill_from_edits(
    skill_name: str, edits: list
) -> str:
    """Create a minimal SKILL.md from ADD_* actions when no existing skill."""
    preconditions = []
    counterexamples = []
    description = f"Skill for {skill_name}."

    for e in edits:
        if e.action == EditAction.TIGHTEN_WHEN_TO_APPLY and e.patch:
            description = e.patch
        elif e.action == EditAction.ADD_PRECONDITION and e.patch:
            preconditions.append(e.patch)
        elif e.action == EditAction.ADD_COUNTEREXAMPLE and e.patch:
            counterexamples.append(e.patch)

    body_parts = [f"# {skill_name.replace('-', ' ').title()}"]
    if preconditions:
        body_parts.append("## Preconditions\n" + "\n".join(f"- {p}" for p in preconditions))
    if counterexamples:
        body_parts.append("## Anti-patterns\n" + "\n".join(f"- {c}" for c in counterexamples))

    return f"""---
name: {skill_name}
description: {description}
---

{chr(10).join(body_parts)}
"""


def _build_entry_from_snapshot(
    snapshot: dict[str, Any],
    trajectory: list[dict[str, Any]],
    outcome: dict[str, Any],
) -> RepairDatasetEntry:
    """Convert SkillFlow's snapshot+trajectory+outcome to a RepairDatasetEntry."""
    skills = snapshot.get("skills") or {}
    current_skill_id = snapshot.get("current") or ""
    skill_before_md = (
        skills.get(current_skill_id, "") if current_skill_id else ""
    )
    # If no current skill, use concatenation of all skills (first one as primary)
    if not skill_before_md and skills:
        first_id = sorted(skills)[0]
        current_skill_id = first_id
        skill_before_md = skills[first_id]

    return RepairDatasetEntry(
        family=outcome.get("family", ""),
        task=outcome.get("task_name", ""),
        trial_uri=outcome.get("trial_uri", ""),
        teacher_run="inference",
        skill_id=current_skill_id,
        skill_before_md=skill_before_md,
        failure_trace=trajectory,
        failed_tests=outcome.get("failed_tests", []) or [],
        verifier_passed=bool(outcome.get("verifier_passed", False)),
        agent_final_message=outcome.get("agent_final_message", "")[:1000],
        env_observation=outcome.get("task_summary", ""),
        task_summary=outcome.get("task_summary", ""),
        gate_label="request_repair",
        reward_before=float(outcome.get("reward", 0.0)),
    )


# ---------------------- CLI sanity ----------------------


if __name__ == "__main__":
    # Mock test
    policy = MockPolicy()
    evolver = RLSkillPatchEvolver(policy=policy, use_gate=True)

    snapshot = {
        "skills": {
            "lab-data-harmonization": "---\nname: lab-data-harmonization\ndescription: demo skill\n---\n# Demo\n"
        },
        "current": "lab-data-harmonization",
    }
    trajectory = [
        {"source": "user", "message": "Task: clean xlsx"},
        {"source": "agent", "message": "Reading file..."},
    ]
    outcome = {
        "reward": 0.0,
        "verifier_passed": False,
        "failed_tests": ["test_a", "test_b"],
        "task_name": "demo-task",
        "family": "Demo-Family",
        "task_summary": "Clean xlsx and compute pivots.",
    }

    patch = evolver.propose(snapshot, trajectory, outcome)
    print("Generated patch:")
    print(json.dumps(patch, indent=2, ensure_ascii=False))
