"""Phase 7: Assemble ~500 GRPO prompts, disjoint from the SFT validation split.

Each GRPO prompt contains the deployment-time x_t plus a precomputed
candidate patch Delta_t^cand and the precomputed R_t^empty for
counterfactual reward normalization. The prompt is reused across G=8
group samples during GRPO; only the candidate edits emitted by the
policy vary.

Constraints per paper Appendix E.5:
    - Docker environment runs deterministically.
    - Policy-emitted edits can be applied mechanically to SKILL.md.
    - Verifier reward distinguishes good from bad edits with low variance.
    - Per-prompt rollout time is bounded.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Iterator


@dataclass(frozen=True)
class GRPOPrompt:
    """One GRPO prompt entry."""

    prompt_id: str
    family: str
    task_id: str
    skill_snapshot: str
    task_instruction: str
    trajectory_summary: str
    candidate_patch: str
    reward_no_skill: float
    reward_with_skill: float  # current library, before policy edits

    def to_dict(self) -> dict:
        return asdict(self)


def filter_disjoint(
    candidates: Iterable[GRPOPrompt],
    sft_val_task_ids: set[str],
) -> Iterator[GRPOPrompt]:
    """Drop any candidate whose task_id is in the SFT validation set."""
    for c in candidates:
        if c.task_id not in sft_val_task_ids:
            yield c


def dump_grpo_pool(prompts: Iterable[GRPOPrompt], out_path: Path) -> int:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with out_path.open("w") as f:
        for p in prompts:
            f.write(json.dumps(p.to_dict()) + "\n")
            n += 1
    return n
