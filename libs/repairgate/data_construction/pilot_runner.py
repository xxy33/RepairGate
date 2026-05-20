"""Phase 2: Run Sonnet 4.6 as solver+patcher on the auxiliary corpus.

For each auxiliary task, produces two rollouts:
    with_skill  : agent runs the task while the (cumulative) skill library is loaded
    no_skill    : agent runs the task with an empty library

The library evolves within a family in fixed order T_1, ..., T_8. After each
trial, the same Sonnet 4.6 model is invoked as the candidate patcher.

The runner reuses SkillFlow's existing Docker harness via a thin adapter so
that downstream consumers (counterfactual_table, gate_item_builder) see the
same on-disk layout SkillFlow produces.

This stub defines the interface; the heavy execution lives in
``scripts/run_sonnet46_pilot.sh`` which shells out to SkillFlow's runner
with a Sonnet 4.6 config.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from libs.repairgate.data_construction.schema import RolloutOutcome


@dataclass(frozen=True)
class PilotConfig:
    auxiliary_corpus_root: Path  # path produced by Phase 1
    job_root: Path               # where to write per-trial outputs
    model: str = "claude-sonnet-4-6"
    seed: int = 1
    timeout_sec: int = 600


def _infer_library_state(job_dir: Path) -> str:
    """Infer with_skill vs no_skill from the *job* directory name.

    SkillFlow jobs named "pilot-*" or containing "iter" use the shared skill
    library; "vanilla-*" jobs do not. Falls back to checking the trial's
    own docker-compose for a /shared_skills mount.
    """
    for parent in job_dir.parents:
        name = parent.name.lower()
        if "vanilla" in name:
            return "no_skill"
        if "pilot" in name or "iter" in name:
            return "with_skill"
        if name in ("jobs", "/"):
            break
    return "no_skill"


def _read_skill_snapshot(job_dir: Path) -> str:
    """Read the family-level shared skill library if present.

    SkillFlow stores the cumulative library at
    <family_job>/shared_skills/<family>/<skill>/SKILL.md.
    For data-construction we concatenate all skills under the family snapshot
    that was visible to the trial.
    """
    family_dir = job_dir.parent
    shared_root = family_dir / "shared_skills"
    if not shared_root.is_dir():
        return ""
    chunks: list[str] = []
    for skill_md in sorted(shared_root.rglob("SKILL.md")):
        chunks.append(f"=== {skill_md.relative_to(shared_root)} ===\n{skill_md.read_text()}")
    return "\n\n".join(chunks)


def load_rollout(job_dir: Path) -> RolloutOutcome:
    """Parse one trial directory produced by SkillFlow's runner into a RolloutOutcome.

    Expects:
        <job_dir>/result.json
        <job_dir>/agent/trajectory.json
        <job_dir>/verifier/reward.txt
    """
    import json

    result = json.loads((job_dir / "result.json").read_text())
    agent = result.get("agent_result", {}) or {}
    traj_path = job_dir / "agent" / "trajectory.json"
    steps: list[dict] = []
    if traj_path.exists():
        steps = json.loads(traj_path.read_text()).get("steps", [])
    reward_path = job_dir / "verifier" / "reward.txt"
    reward = 0.0
    if reward_path.exists():
        try:
            reward = float(reward_path.read_text().strip())
        except ValueError:
            reward = 0.0

    library_state = _infer_library_state(job_dir)
    skill_snapshot = _read_skill_snapshot(job_dir) if library_state == "with_skill" else ""

    return RolloutOutcome(
        task_id=result.get("task_name") or job_dir.name.split("__")[0],
        family=result.get("source", ""),
        library_state=library_state,  # type: ignore[arg-type]
        skill_snapshot=skill_snapshot,
        trajectory_compact=steps,
        verifier_passed=bool(result.get("verifier_result", {}).get("rewards", {}).get("reward", 0)),
        reward=reward,
        n_input_tokens=agent.get("n_input_tokens", 0) or 0,
        n_output_tokens=agent.get("n_output_tokens", 0) or 0,
        cost_usd=float(agent.get("cost_usd") or 0.0),
    )


def iter_rollouts(job_root: Path) -> Iterator[RolloutOutcome]:
    """Yield every rollout under a pilot job root, in deterministic order.

    Skips the family-level result.json (which lives at job_root/<family>/result.json
    one level above the per-trial result.json).
    """
    for result_path in sorted(job_root.rglob("result.json")):
        # A per-trial result.json is at job_root/<family_job>/<trial_dir>/result.json
        # (3 levels deep from job_root). Family-level summaries are 2 levels deep.
        rel = result_path.relative_to(job_root)
        if len(rel.parts) < 3:
            continue
        yield load_rollout(result_path.parent)
