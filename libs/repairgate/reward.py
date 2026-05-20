"""Reward function for RepairGate GRPO training.

Design: all rewards must be COMPUTABLE IN < 500ms per rollout (GRPO with G=8
makes ~8 calls per step, so reward latency directly gates training speed).

To achieve this, we DON'T re-run the downstream agent at training time.
Instead, we precompute counterfactual outcomes offline and look them up.

Reward components:
    r_task       = downstream Δsuccess under edited skill (lookup)
    r_length     = -α * (len(edit) / L_max)          [anti-bloat]
    r_overlap    = -β * max_j Jaccard(edit, lib_j)   [anti-inflation]
    r_gate       = asymmetric correct/incorrect gate decision

    R = r_task + α*r_length + β*r_overlap + γ*r_gate
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


# ---------------------- Config ----------------------


@dataclass
class RewardConfig:
    alpha_length: float = 0.05
    beta_overlap: float = 0.10
    gamma_gate: float = 0.5
    # Gate asymmetric penalties
    gate_false_apply_penalty: float = -2.0
    gate_false_abstain_penalty: float = -0.5
    gate_correct_reward: float = 1.0
    # Length normalization max (tokens-ish; tune to base model tokenizer)
    max_edit_tokens: int = 2048
    # Shingle size for Jaccard
    shingle_size: int = 5


# ---------------------- Reward computation ----------------------


@dataclass
class RewardBreakdown:
    """Per-component scores (useful for logging and ablation)."""

    r_task: float = 0.0
    r_length: float = 0.0
    r_overlap: float = 0.0
    r_gate: float = 0.0
    total: float = 0.0

    counterfactual_hit: bool = False  # did we find a CF lookup?

    extras: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "r_task": self.r_task,
            "r_length": self.r_length,
            "r_overlap": self.r_overlap,
            "r_gate": self.r_gate,
            "total": self.total,
            "cf_hit": self.counterfactual_hit,
            **self.extras,
        }


class CounterfactualTable:
    """Lookup table: (skill_id, task_key) -> (with_skill_reward, no_skill_reward).

    Built offline from teacher + weak runs. Loaded once, queried per rollout.
    """

    def __init__(self, path: Path | None = None):
        self._table: dict[tuple[str, str], tuple[float, float]] = {}
        if path and path.exists():
            self.load(path)

    def load(self, path: Path) -> None:
        """Load precomputed CF table from JSON/JSONL.

        Expected format (JSONL, one record per line):
            {"skill_id": "...", "task_key": "family::task",
             "with_skill": 0 or 1, "no_skill": 0 or 1}
        """
        import json

        self._table.clear()
        with path.open() as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                r = json.loads(line)
                key = (r["skill_id"], r["task_key"])
                self._table[key] = (float(r["with_skill"]), float(r["no_skill"]))

    def query(
        self, skill_id: str, task_key: str
    ) -> tuple[float, float] | None:
        """Return (with_skill, no_skill) reward, or None if not found."""
        return self._table.get((skill_id, task_key))

    def __len__(self) -> int:
        return len(self._table)


# ---------------------- Reward computation ----------------------


def compute_reward(
    skill_edit: str,
    skill_id: str,
    task_key: str,
    current_library: list[str],
    gate_decision: str = "apply",
    true_gate_label: str | None = None,
    cf_table: CounterfactualTable | None = None,
    cfg: RewardConfig | None = None,
) -> RewardBreakdown:
    """Compute the full RepairGate reward for one policy output.

    Args:
        skill_edit: policy's proposed new SKILL.md content (post-edit)
        skill_id: which skill is being edited
        task_key: "<family>::<task_name>" — used to index CF table
        current_library: list of other SKILL.md contents in library (for overlap)
        gate_decision: one of {'apply', 'abstain', 'request_repair'}
        true_gate_label: ground-truth gate label from dataset (for supervised reward)
        cf_table: optional counterfactual lookup table
        cfg: hyperparameters (defaults if None)

    Returns:
        RewardBreakdown with per-component values.
    """
    cfg = cfg or RewardConfig()
    out = RewardBreakdown()

    # r_task: counterfactual Δsuccess
    if cf_table is not None:
        lookup = cf_table.query(skill_id, task_key)
        if lookup is not None:
            with_skill, no_skill = lookup
            out.r_task = with_skill - no_skill
            out.counterfactual_hit = True
        else:
            out.r_task = 0.0
    else:
        out.r_task = 0.0

    # r_length: anti-bloat
    edit_tokens = _approx_tokens(skill_edit)
    out.r_length = -cfg.alpha_length * min(edit_tokens / cfg.max_edit_tokens, 2.0)

    # r_overlap: anti-inflation (high Jaccard overlap with other skills is bad)
    if current_library:
        overlaps = [
            _jaccard_shingles(skill_edit, other, cfg.shingle_size)
            for other in current_library
            if other
        ]
        out.r_overlap = -cfg.beta_overlap * (max(overlaps) if overlaps else 0.0)
    else:
        out.r_overlap = 0.0

    # r_gate: asymmetric correct/incorrect decision
    if true_gate_label is None:
        out.r_gate = 0.0
    else:
        out.r_gate = _gate_reward(gate_decision, true_gate_label, cfg)

    out.r_gate *= cfg.gamma_gate

    out.total = out.r_task + out.r_length + out.r_overlap + out.r_gate
    return out


def _gate_reward(
    decision: str, true_label: str, cfg: RewardConfig
) -> float:
    """Asymmetric gate reward.

    Penalty hierarchy:
      - Apply wrong skill (false apply)       : -2.0  (causes drift)
      - Abstain when should apply (false abstain) : -0.5 (wastes skill)
      - Request repair when not needed            : -0.3
      - Correct match                           : +1.0
    """
    if decision == true_label:
        return cfg.gate_correct_reward

    # False apply (we said apply but should have abstained) — worst
    if decision == "apply" and true_label == "abstain":
        return cfg.gate_false_apply_penalty

    # False abstain (we said abstain but should have applied) — medium
    if decision == "abstain" and true_label == "apply":
        return cfg.gate_false_abstain_penalty

    # Other mismatches — small penalty
    return -0.3


# ---------------------- Helpers ----------------------


def _approx_tokens(s: str) -> int:
    """Rough token count (approx 4 chars/token for English; OK for bucketing)."""
    return max(1, len(s) // 4)


_SHINGLE_SPLIT_RE = re.compile(r"\s+")


def _jaccard_shingles(a: str, b: str, k: int) -> float:
    """Jaccard similarity over k-word shingles. Cheap, deterministic."""
    sa = _shingles(a, k)
    sb = _shingles(b, k)
    if not sa or not sb:
        return 0.0
    inter = len(sa & sb)
    union = len(sa | sb)
    return inter / max(union, 1)


def _shingles(text: str, k: int) -> set[str]:
    words = [w for w in _SHINGLE_SPLIT_RE.split(text.lower()) if w]
    if len(words) < k:
        return {" ".join(words)} if words else set()
    return {" ".join(words[i : i + k]) for i in range(len(words) - k + 1)}


# ---------------------- CLI sanity ----------------------


if __name__ == "__main__":
    # Quick sanity test
    skill_edit = """---
name: lab-data-harmonization
description: Harmonize medical laboratory data...
---
# Lab Data Harmonization

## Core Workflow
1. Parse values
2. Convert units with verification
""" * 2

    cfg = RewardConfig()
    r = compute_reward(
        skill_edit=skill_edit,
        skill_id="lab-data-harmonization",
        task_key="Medical-Data-Standardization::electrolyte-rounding",
        current_library=[],
        gate_decision="apply",
        true_gate_label="request_repair",  # mismatch → negative reward
        cf_table=None,  # no CF; r_task = 0
        cfg=cfg,
    )
    print("Reward breakdown:")
    import json as _json
    print(_json.dumps(r.to_dict(), indent=2))

    # Confirm performance: 10k calls in < 5s
    import time
    start = time.time()
    for _ in range(10000):
        compute_reward(
            skill_edit, "skill", "task",
            current_library=[skill_edit[:500]],
            gate_decision="apply",
            true_gate_label="apply",
        )
    elapsed = time.time() - start
    print(f"\n10k calls: {elapsed:.2f}s ({elapsed/10:.1f}ms per call avg)")
    assert elapsed < 5.0, f"Too slow: {elapsed}s"
