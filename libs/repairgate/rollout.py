"""Counterfactual rollout for RepairGate training.

For each (skill, task) pair in the training set, we need both outcomes:
    with_skill  : agent runs with skill, what does it achieve?
    no_skill    : agent runs without skill, what does it achieve?

Δ = with_skill - no_skill is the signal the gate head should learn:
    Δ > 0  → skill helps       → gate = APPLY
    Δ < 0  → skill hurts       → gate = ABSTAIN
    Δ = 0  → skill neutral     → gate = REQUEST_REPAIR (edit might help)

This is offline: we compute Δ once, cache in counterfactual_table.jsonl, and
the reward function reads from cache during GRPO.

Cost reasoning:
    Full table = |skills| × |tasks| × 2 runs × $0.4/run ≈ $1-3k for 20 fams
    → We sample a subset: 3-5 representative tasks per skill → $100-300
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from libs.repairgate.data import RepairDatasetEntry, load_jsonl


# ---------------------- Data structures ----------------------


@dataclass
class CounterfactualRecord:
    """One counterfactual entry: (skill, task) → (with_skill_reward, no_skill_reward)."""

    skill_id: str
    task_key: str           # "<family>::<task>"
    skill_content_hash: str  # sha256 of skill_md to detect version drift
    with_skill: float        # binary reward (0 or 1) when skill is applied
    no_skill: float          # binary reward when skill is absent
    delta: float             # with_skill - no_skill
    # Provenance
    with_skill_trial: str = ""
    no_skill_trial: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ---------------------- Build from existing runs ----------------------


def build_cf_table_from_runs(
    iter_run_root: Path,
    vanilla_run_root: Path | None = None,
) -> list[CounterfactualRecord]:
    """Build CF records by pairing iter run (with skill) with vanilla run (no skill).

    For each task in iter_run:
        - with_skill reward = iter run's reward for this task (if T>1, uses skill)
        - no_skill reward   = vanilla run's reward for same task
                             (or iter run's T1 reward if vanilla missing)

    Note: This is a "cheap" CF construction — assumes T1 of a family ≈ vanilla
    (both start without skill). More precise: actually run vanilla explicitly.
    """
    iter_run_root = Path(iter_run_root)
    records: list[CounterfactualRecord] = []

    for family_job_dir in iter_run_root.iterdir():
        if not family_job_dir.is_dir():
            continue

        family_name = _parse_family_name(family_job_dir.name)
        trials = _list_trials_ordered(family_job_dir)
        if not trials:
            continue

        # T1 serves as "no-skill baseline" for this family
        t1_reward = _load_reward(trials[0][1])
        t1_task = trials[0][0]

        # Get the final skill content + identify which skill was updated per trial
        for trial_idx, (task_name, trial_dir) in enumerate(trials):
            reward = _load_reward(trial_dir)

            if trial_idx == 0:
                # T1 is the no-skill reference itself; can't compute CF
                continue

            # Skill-before of this trial: read from patch.json of previous trial
            # (that's the skill state entering this trial)
            prev_trial_dir = trials[trial_idx - 1][1]
            skill_before = _load_skill_before_trial(prev_trial_dir)
            if not skill_before:
                continue  # No skill yet, no CF to construct

            skill_id, skill_content = skill_before
            skill_hash = hashlib.sha256(skill_content.encode()).hexdigest()[:16]

            # Use vanilla run's reward if available; else fall back to T1
            if vanilla_run_root is not None:
                no_skill_r, no_skill_trial = _find_vanilla_reward(
                    vanilla_run_root, family_name, task_name
                )
            else:
                no_skill_r = t1_reward
                no_skill_trial = str(trials[0][1])

            records.append(
                CounterfactualRecord(
                    skill_id=skill_id,
                    task_key=f"{family_name}::{task_name}",
                    skill_content_hash=skill_hash,
                    with_skill=reward,
                    no_skill=no_skill_r,
                    delta=reward - no_skill_r,
                    with_skill_trial=str(trial_dir),
                    no_skill_trial=no_skill_trial,
                )
            )

    return records


# ---------------------- Helpers ----------------------


def _parse_family_name(job_dir_name: str) -> str:
    if "__" in job_dir_name:
        return job_dir_name.split("__", 1)[1]
    return job_dir_name


def _list_trials_ordered(
    family_job_dir: Path,
) -> list[tuple[str, Path]]:
    """Return (task_name, trial_dir) in execution order."""
    results: list[tuple[str, str, Path]] = []
    for trial_dir in family_job_dir.iterdir():
        if not trial_dir.is_dir() or trial_dir.name == "shared_skills":
            continue
        result_path = trial_dir / "result.json"
        if not result_path.exists():
            continue
        with result_path.open() as f:
            res = json.load(f)
        started = res.get("agent_execution", {}).get("started_at", "")
        task_name = trial_dir.name.rsplit("__", 1)[0]
        results.append((started, task_name, trial_dir))
    return [(name, path) for _, name, path in sorted(results)]


def _load_reward(trial_dir: Path) -> float:
    p = trial_dir / "verifier" / "reward.txt"
    if not p.exists():
        return 0.0
    try:
        return float(p.read_text().strip())
    except ValueError:
        return 0.0


def _load_skill_before_trial(
    prev_trial_dir: Path,
) -> tuple[str, str] | None:
    """Load the skill content that resulted FROM prev_trial's patch (= skill entering next trial)."""
    patch_path = prev_trial_dir / "skill_evolution" / "patch.json"
    if not patch_path.exists():
        return None
    try:
        with patch_path.open() as f:
            patch = json.load(f)
    except (json.JSONDecodeError, OSError):
        return None

    upsert_files = patch.get("upsert_files") or {}
    for rel_path, content in upsert_files.items():
        if rel_path.endswith("SKILL.md"):
            skill_id = Path(rel_path).parent.name or "root"
            return skill_id, content or ""
    return None


def _find_vanilla_reward(
    vanilla_root: Path, family: str, task_name: str
) -> tuple[float, str]:
    """Find reward from vanilla (baseline, no-skill) run for a specific task."""
    vanilla_root = Path(vanilla_root)
    if not vanilla_root.exists():
        return 0.0, ""

    pattern = f"*{family}*/{task_name}*"
    for trial_dir in vanilla_root.glob(pattern):
        r = _load_reward(trial_dir)
        if (trial_dir / "verifier" / "reward.txt").exists():
            return r, str(trial_dir)
    return 0.0, ""


# ---------------------- Dump / Load ----------------------


def dump_cf_table(records: list[CounterfactualRecord], output_path: Path) -> int:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w") as f:
        for r in records:
            f.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")
    return len(records)


# ---------------------- CLI ----------------------


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--iter-runs",
        type=Path,
        nargs="+",
        required=True,
        help="iter (skill) run root dirs",
    )
    ap.add_argument(
        "--vanilla-run",
        type=Path,
        default=None,
        help="optional vanilla (no-skill) run root for precise no_skill rewards",
    )
    ap.add_argument(
        "--output", type=Path, required=True, help="output counterfactual jsonl"
    )
    args = ap.parse_args()

    all_records: list[CounterfactualRecord] = []
    for run_root in args.iter_runs:
        if not run_root.exists():
            print(f"[warn] missing: {run_root}")
            continue
        all_records.extend(
            build_cf_table_from_runs(run_root, args.vanilla_run)
        )

    n = dump_cf_table(all_records, args.output)
    print(f"Wrote {n} CF records -> {args.output}")

    # Distribution
    positives = sum(1 for r in all_records if r.delta > 0)
    zeros = sum(1 for r in all_records if r.delta == 0)
    negatives = sum(1 for r in all_records if r.delta < 0)
    print(
        f"  delta distribution: +{positives} (apply), 0={zeros} (neutral), "
        f"-{negatives} (abstain)"
    )
    print(f"  unique skills: {len({r.skill_id for r in all_records})}")
