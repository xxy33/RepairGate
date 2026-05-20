"""Phase 3: Pair with-skill and no-skill rollouts into the counterfactual table.

Implements Eq. (1) and Eq. (3) of the paper:
    delta_cf = R^S - R^empty     in {-1, 0, +1}
    proxy_label =
        APPLY    if delta_cf > 0
        REPAIR   if delta_cf < 0  OR  (delta_cf=0 AND R^S=0 AND skill_causal=1)
        ABSTAIN  otherwise
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Iterator

from libs.repairgate.data_construction.schema import CFEntry, RolloutOutcome


def pair_rollouts(
    rollouts: Iterable[RolloutOutcome],
) -> dict[str, dict[str, RolloutOutcome]]:
    """Group rollouts by (task_id) and split into with/no skill buckets."""
    pairs: dict[str, dict[str, RolloutOutcome]] = {}
    for r in rollouts:
        pairs.setdefault(r.task_id, {})[r.library_state] = r
    return pairs


def compute_cf_entries(
    pairs: dict[str, dict[str, RolloutOutcome]],
    *,
    skill_causal_flags: dict[str, int] | None = None,
) -> Iterator[CFEntry]:
    """Emit one CFEntry per fully-paired task."""
    skill_causal_flags = skill_causal_flags or {}
    for task_id, bucket in sorted(pairs.items()):
        with_skill = bucket.get("with_skill")
        no_skill = bucket.get("no_skill")
        if with_skill is None or no_skill is None:
            continue  # incomplete pair, skip
        delta = int(round(with_skill.reward - no_skill.reward))
        delta = max(-1, min(1, delta))
        causal = int(skill_causal_flags.get(task_id, 0))
        if delta > 0:
            label = "apply"
        elif delta < 0:
            label = "repair"
        elif with_skill.reward == 0 and causal == 1:
            label = "repair"
        else:
            label = "abstain"
        yield CFEntry(
            task_id=task_id,
            family=with_skill.family,
            reward_with_skill=with_skill.reward,
            reward_no_skill=no_skill.reward,
            delta_cf=delta,
            skill_causal_indicator=causal,
            proxy_label=label,  # type: ignore[arg-type]
        )


def dump_cf_table(entries: Iterable[CFEntry], out_path: Path) -> int:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with out_path.open("w") as f:
        for e in entries:
            f.write(json.dumps(e.to_dict()) + "\n")
            n += 1
    return n
