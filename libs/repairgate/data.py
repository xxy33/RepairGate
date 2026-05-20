"""Dataset construction for RepairGate.

Pipeline:
    SkillFlow iter run → jobs/<run>/<family>/<trial>/...
    ↓
    For each (trial, skill_that_was_used_or_should_have_been):
        - Extract (skill_before, trajectory, failed_tests, reward)
        - Find teacher's edit after this trial (from skill_patch_history.jsonl)
        - Compute counterfactual label if applicable
    ↓
    RepairDatasetEntry[]
    ↓
    Dump to JSONL for SFT / GRPO
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterator, Literal


# ---------------------- Schema ----------------------


@dataclass
class RepairDatasetEntry:
    """One training sample for RepairGate.

    Fields used by different heads:
    - gate_label + env_context → Gate head
    - skill_before + failure_trace → Repair head input
    - teacher_skill_after (or edit_actions) → Repair head label
    - downstream_delta_success → reward shaping signal
    """

    # Provenance
    family: str
    task: str
    trial_uri: str
    teacher_run: str             # "opus_teacher" or similar
    weak_run: str | None = None  # "qwen3coder_weak" for broken-skill samples

    # Skill state
    skill_id: str = ""
    skill_before_md: str = ""    # SKILL.md before this trial (may be "")
    teacher_skill_after_md: str = ""  # SKILL.md after teacher's patch

    # Trajectory
    failure_trace: list[dict[str, Any]] = field(default_factory=list)
    failed_tests: list[str] = field(default_factory=list)
    verifier_passed: bool = False
    agent_final_message: str = ""

    # Environment context (for gate head)
    env_observation: str = ""    # task instruction + brief file list
    task_summary: str = ""

    # Labels
    gate_label: Literal["apply", "abstain", "request_repair"] = "request_repair"
    repair_action_sequence: str = ""  # structured ACTION: ... format (Phase 2)

    # Counterfactual signal
    downstream_delta_success: float | None = None  # Δ(success) under edited skill
    counterfactual_present: bool = False  # True if we have both with/without-skill outcomes

    # Metadata
    reward_before: float = 0.0
    reward_after_teacher_edit: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ---------------------- Building from SkillFlow runs ----------------------


def load_skill_patch_history(family_job_dir: Path) -> list[dict[str, Any]]:
    """Load all skill patches generated in a family run, in order."""
    path = family_job_dir / "skill_patch_history.jsonl"
    if not path.exists():
        return []
    patches: list[dict[str, Any]] = []
    with path.open() as f:
        for line in f:
            line = line.strip()
            if line:
                patches.append(json.loads(line))
    return patches


def load_trial_result(trial_dir: Path) -> dict[str, Any] | None:
    """Load a trial's result.json (agent_result, verifier_result, etc.)."""
    p = trial_dir / "result.json"
    if not p.exists():
        return None
    with p.open() as f:
        return json.load(f)


def load_trial_reward(trial_dir: Path) -> float:
    """Binary reward from verifier/reward.txt (0 or 1)."""
    p = trial_dir / "verifier" / "reward.txt"
    if not p.exists():
        return 0.0
    try:
        return float(p.read_text().strip())
    except ValueError:
        return 0.0


def load_trial_trajectory(trial_dir: Path) -> list[dict[str, Any]]:
    """Load compacted trajectory.json if present."""
    p = trial_dir / "agent" / "trajectory.json"
    if not p.exists():
        return []
    with p.open() as f:
        tr = json.load(f)
    return tr.get("steps", [])


def load_trial_ctrf(trial_dir: Path) -> dict[str, Any]:
    """Load pytest ctrf summary (passed/failed test names)."""
    p = trial_dir / "verifier" / "ctrf.json"
    if not p.exists():
        return {}
    with p.open() as f:
        return json.load(f)


def extract_failed_test_names(ctrf: dict[str, Any]) -> list[str]:
    tests = ctrf.get("results", {}).get("tests", [])
    return [t.get("name", "") for t in tests if t.get("status") == "failed"]


def list_family_trials(family_job_dir: Path) -> list[tuple[str, Path]]:
    """Return trials sorted by start time (execution order == family's difficulty order).

    Returns: [(task_name, trial_dir), ...]
    """
    results: list[tuple[float, str, Path]] = []
    for trial_dir in family_job_dir.iterdir():
        if not trial_dir.is_dir() or trial_dir.name == "shared_skills":
            continue
        res = load_trial_result(trial_dir)
        if res is None:
            continue
        started = res.get("agent_execution", {}).get("started_at", "")
        # Sort by started_at string (ISO format sorts chronologically)
        task_name = trial_dir.name.rsplit("__", 1)[0]
        results.append((started, task_name, trial_dir))
    return [(name, path) for _, name, path in sorted(results)]


def build_repair_entries_from_teacher_run(
    teacher_job_root: Path,
    run_name: str = "opus_teacher",
) -> Iterator[RepairDatasetEntry]:
    """Yield RepairDatasetEntry for each trial in a teacher iter run.

    Each trial produces AT MOST one entry with the paired (skill_before, teacher_edit).
    Entry's `gate_label` is inferred:
        - reward==1 & skill used  -> 'apply'
        - reward==0 & teacher deletes skill -> 'abstain'
        - reward==0 & teacher modifies skill -> 'request_repair'
        - reward==0 & no skill yet (T1) -> 'request_repair'
    """
    teacher_job_root = Path(teacher_job_root)

    for family_job_dir in teacher_job_root.iterdir():
        if not family_job_dir.is_dir():
            continue

        family_name = _parse_family_name(family_job_dir.name)
        patches = load_skill_patch_history(family_job_dir)
        trials = list_family_trials(family_job_dir)

        if not trials:
            continue

        # Align patches to trials: patch_i is generated AFTER trial_i
        # So patch[0] is the patch after T1, skill_before for T1 = empty
        shared_skills_root = (
            family_job_dir / "shared_skills" / family_name
        )

        for trial_idx, (task_name, trial_dir) in enumerate(trials):
            result = load_trial_result(trial_dir)
            if result is None:
                continue

            reward = load_trial_reward(trial_dir)
            trajectory = load_trial_trajectory(trial_dir)
            ctrf = load_trial_ctrf(trial_dir)
            failed_tests = extract_failed_test_names(ctrf)

            # Skill state BEFORE this trial = skill library after previous patch
            # (For T1, skill_before is empty)
            skill_before_md = _snapshot_skill_at(
                family_job_dir, shared_skills_root, trial_idx
            )

            # Teacher's patch content: each trial has patch.json under skill_evolution/
            # with upsert_files: {relpath: full_content}
            teacher_skill_after_md = ""
            skill_id = ""
            patch_json_path = trial_dir / "skill_evolution" / "patch.json"
            if patch_json_path.exists():
                try:
                    with patch_json_path.open() as f:
                        patch_obj = json.load(f)
                    upsert_files = patch_obj.get("upsert_files") or {}
                    # Use first SKILL.md in the upsert as primary
                    for rel_path, content in upsert_files.items():
                        if rel_path.endswith("SKILL.md"):
                            skill_id = Path(rel_path).parent.name or "root"
                            teacher_skill_after_md = content or ""
                            break
                except (json.JSONDecodeError, OSError):
                    pass

            # Agent final message
            final_message = ""
            for step in reversed(trajectory):
                if step.get("source") == "agent" and step.get("message"):
                    msg = step["message"]
                    if msg != "(tool use)":
                        final_message = msg[:1000]
                        break

            # Gate label heuristic
            if reward > 0.5:
                gate_label = "apply"
            else:
                patch_delete = patch_json_path.exists() and _has_only_deletes(
                    patch_json_path
                )
                gate_label = "abstain" if patch_delete else "request_repair"

            # Task summary from instruction (best effort)
            task_summary = _load_task_summary(trial_dir, task_name)

            yield RepairDatasetEntry(
                family=family_name,
                task=task_name,
                trial_uri=str(trial_dir),
                teacher_run=run_name,
                skill_id=skill_id,
                skill_before_md=skill_before_md,
                teacher_skill_after_md=teacher_skill_after_md,
                failure_trace=trajectory[:80],  # cap to avoid huge samples
                failed_tests=failed_tests,
                verifier_passed=reward > 0.5,
                agent_final_message=final_message,
                env_observation=task_summary,
                task_summary=task_summary,
                gate_label=gate_label,
                reward_before=reward,
            )


def _has_only_deletes(patch_json_path: Path) -> bool:
    """True if patch has delete_paths but no upsert_files."""
    try:
        with patch_json_path.open() as f:
            p = json.load(f)
        return bool(p.get("delete_paths")) and not p.get("upsert_files")
    except (json.JSONDecodeError, OSError):
        return False


def _parse_family_name(job_dir_name: str) -> str:
    """
    job_dir_name example:
      iter-opus45-batch1__Cross-Format-Data-Reconciliation
    → Cross-Format-Data-Reconciliation
    """
    if "__" in job_dir_name:
        return job_dir_name.split("__", 1)[1]
    return job_dir_name


def _snapshot_skill_at(
    family_job_dir: Path,
    shared_skills_root: Path,
    trial_idx: int,
) -> str:
    """Concatenate all SKILL.md files present just before trial_idx.

    Simplification: we only snapshot the FINAL state for now; a precise
    per-trial snapshot requires replaying patches or storing per-trial
    snapshots during the run. Phase 0 uses final-state approximation.

    TODO: implement precise replay using skill_patch_history.jsonl.
    """
    if trial_idx == 0:
        return ""  # T1 starts with empty library

    if not shared_skills_root.exists():
        return ""

    parts: list[str] = []
    for skill_md in sorted(shared_skills_root.rglob("SKILL.md")):
        parts.append(f"### {skill_md.parent.name}\n{skill_md.read_text()}")
    return "\n\n".join(parts)


def _load_task_summary(trial_dir: Path, task_name: str) -> str:
    """Best-effort extract of task instruction."""
    # trial_dir like .../jobs/<job>/<family_job>/<trial>/
    # corresponding test_tasks path:
    # test_tasks/<family>/<task_stem>/instruction.md
    # task_name in trial_dir is truncated to 32 chars, need to find original
    root = Path(__file__).resolve().parents[2]  # SkillFlow root
    for candidate in root.glob(f"test_tasks/*/{task_name}*"):
        instr = candidate / "instruction.md"
        if instr.exists():
            return instr.read_text()[:2000]
    return ""


# ---------------------- Dump / Load JSONL ----------------------


def dump_jsonl(entries: Iterator[RepairDatasetEntry], output_path: Path) -> int:
    """Write entries to JSONL. Returns count written."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with output_path.open("w") as f:
        for e in entries:
            f.write(json.dumps(e.to_dict(), ensure_ascii=False, default=str) + "\n")
            count += 1
    return count


def load_jsonl(input_path: Path) -> Iterator[RepairDatasetEntry]:
    """Load entries back. Lazy iterator."""
    with input_path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            yield RepairDatasetEntry(**d)


# ---------------------- CLI ----------------------


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--teacher-runs", type=Path, nargs="+", required=True,
                    help="one or more teacher iter-run root dirs (e.g. jobs/iter-teacher-opus46-medical)")
    ap.add_argument("--output", type=Path, required=True,
                    help="output jsonl path")
    args = ap.parse_args()

    all_entries: list[RepairDatasetEntry] = []
    for run_root in args.teacher_runs:
        if not run_root.exists():
            print(f"[warn] skipping missing: {run_root}")
            continue
        for entry in build_repair_entries_from_teacher_run(run_root):
            all_entries.append(entry)

    n = dump_jsonl(iter(all_entries), args.output)
    print(f"Wrote {n} entries to {args.output}")

    # Stats
    print(f"  family coverage: {len({e.family for e in all_entries})} families")
    print(f"  gate_label dist: {({'apply':sum(e.gate_label=='apply' for e in all_entries), 'abstain':sum(e.gate_label=='abstain' for e in all_entries), 'request_repair':sum(e.gate_label=='request_repair' for e in all_entries)})}")
    print(f"  has teacher_edit: {sum(bool(e.teacher_skill_after_md) for e in all_entries)}")
