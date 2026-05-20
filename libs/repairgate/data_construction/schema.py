"""Shared dataclasses for the data-construction pipeline.

All entries are frozen so they are safe to pass between stages without
accidental in-place mutation. Each entry serializes to JSON via the
``to_dict()`` helper.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal


@dataclass(frozen=True)
class AuxiliaryTask:
    """One auxiliary corpus task produced by Sonnet 4.6 + manual review.

    Maps to a SkillFlow-protocol task directory under
    ``test_tasks_auxiliary/<family>/<NN-task-name>/`` containing
    ``instruction.md``, ``tests/test_*.py``, ``environment/data/``,
    and ``task.toml``.
    """

    family: Literal[
        "tabular-cleaning",
        "document-transformation",
        "stateful-operations",
        "synthetic-finance",
    ]
    task_id: str           # zero-padded index within family, e.g. "01-csv-dedup"
    title: str             # short human-readable title
    instruction_md: str    # full task description handed to the agent
    pytest_source: str     # full pytest file content
    sample_data: dict[str, str]  # filename -> base64-encoded content
    difficulty: Literal["easy", "medium", "hard"] = "easy"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RolloutOutcome:
    """One pilot rollout: Sonnet 4.6 solves a task under one library state."""

    task_id: str
    family: str
    library_state: Literal["with_skill", "no_skill"]
    skill_snapshot: str         # full SKILL.md text (empty for no_skill)
    trajectory_compact: list[dict[str, Any]]
    verifier_passed: bool
    reward: float               # binary {0.0, 1.0}
    n_input_tokens: int = 0
    n_output_tokens: int = 0
    cost_usd: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CFEntry:
    """One paired counterfactual entry: with-skill vs no-skill on same task.

    Defines the proxy gate label per Eq. (3) of the paper:
        delta_cf > 0  -> APPLY
        delta_cf < 0  -> REPAIR
        delta_cf = 0 AND R_S=0 AND skill_causal -> REPAIR
        otherwise      -> ABSTAIN
    """

    task_id: str
    family: str
    reward_with_skill: float
    reward_no_skill: float
    delta_cf: int               # in {-1, 0, +1}
    skill_causal_indicator: int # 0 or 1, manual or defect-injection flag
    proxy_label: Literal["apply", "abstain", "repair"]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DefectPair:
    """One (S_bad, S_fixed) pair used to construct repair items.

    Reconstructed from historical Opus 4.5 SkillFlow drift logs (D1/D2/D3 +
    edge cases). The gold action sequence is the diff mapped onto the
    structured repair protocol (action_space.EditAction).
    """

    drift_id: str               # e.g. "D2-calc-engine-embedded-data-repair"
    drift_class: Literal["D1", "D2", "D3", "mixed", "edge"]
    family: str
    skill_id: str
    skill_bad_md: str
    skill_fixed_md: str
    gold_edit_sequence: str     # ACTION:/TARGET:/PATCH: text per applier format
    source_trial_uri: str = ""  # provenance from SkillFlow jobs

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class GateItem:
    """One SFT gate item.

    Input is the deployment context x_t = (S_{t-1}, T_t, tau, R_S, Delta_cand)
    serialized into a ChatML user message. The assistant message contains
    only the gate decision (no edit sequence).
    """

    item_id: str
    proxy_label: Literal["apply", "abstain", "repair"]
    prompt_user: str            # full user message text
    prompt_system: str = ""     # optional system message
    rationale: str = ""         # short trace of why this label, for auditing

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RepairItem:
    """One SFT repair item.

    Input is the deployment context with gate already firing REPAIR.
    The assistant message contains the gold structured edit sequence.
    """

    item_id: str
    drift_class: Literal["D1", "D2", "D3", "mixed", "edge"]
    prompt_user: str
    prompt_system: str = ""
    target_edit_sequence: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
