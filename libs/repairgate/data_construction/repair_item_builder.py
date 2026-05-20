"""Phase 6: Assemble ~500 SFT repair items.

Coverage:
    D1 format-substring     ~125 items
    D2 calc-engine          ~125
    D3 logic-specialization ~125
    mixed defects           ~75
    edge-case actions       ~50  (SPLIT_SKILL / MERGE_SKILLS / DELETE_CLAUSE / NOOP)

For each DefectPair, we instantiate the repair head's training prompt:
    user = deployment context x_t with gate already firing REPAIR
    assistant = gold structured edit sequence (ACTION:/TARGET:/PATCH:)

The released v1 environment reward is determined by re-applying the edit
sequence with the field-level applier and verifying the resulting library
state matches skill_fixed_md (see action_space.apply_edit_sequence).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Iterator

from libs.repairgate.data_construction.schema import DefectPair, RepairItem


def build_repair_prompt(
    *,
    skill_snapshot: str,
    task_instruction: str,
    trajectory_summary: str,
    candidate_patch: str,
) -> str:
    """Render the deployment-style x_t for the repair head, gate=REPAIR.

    Note: the repair head receives the same x_t fields as the gate, plus
    the inference-time hint that gate has emitted REPAIR. We do not include
    R_S in the visible prompt because reward fed to the head is the
    counterfactually-normalized one (see paper Section 3.5).
    """
    return (
        "<library>\n"
        f"{skill_snapshot}\n"
        "</library>\n\n"
        "<task>\n"
        f"{task_instruction}\n"
        "</task>\n\n"
        "<trace>\n"
        f"{trajectory_summary}\n"
        "</trace>\n\n"
        "<candidate_patch>\n"
        f"{candidate_patch}\n"
        "</candidate_patch>\n\n"
        "<gate>repair</gate>\n\n"
        "Emit the structured edit sequence."
    )


def validate_edit_sequence(skill_bad: str, gold_seq: str, skill_fixed: str) -> bool:
    """Re-apply gold_seq to skill_bad and check structural equivalence to skill_fixed.

    Uses ``libs.repairgate.action_space.apply_edit_sequence`` so this stays
    in lockstep with the field-level applier shipped in the release artifact.
    """
    try:
        from libs.repairgate.action_space import (
            apply_edit_sequence,
            parse_edit_sequence,
        )
    except ImportError:  # pragma: no cover
        return False
    edits = parse_edit_sequence(gold_seq)
    applied = apply_edit_sequence(skill_bad, edits)
    return applied.strip() == skill_fixed.strip()


def build_repair_items(pairs: Iterable[DefectPair]) -> Iterator[RepairItem]:
    """Convert each DefectPair into a stub RepairItem.

    Real prompt fields (skill_snapshot, task, trajectory, candidate_patch)
    are looked up by the orchestration script alongside the pair.
    """
    for p in pairs:
        yield RepairItem(
            item_id=f"repair-{p.drift_id}",
            drift_class=p.drift_class,
            prompt_user="",  # to be filled by orchestration script
            target_edit_sequence=p.gold_edit_sequence,
        )


def dump_repair_items(items: Iterable[RepairItem], out_path: Path) -> int:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with out_path.open("w") as f:
        for it in items:
            f.write(json.dumps(it.to_dict()) + "\n")
            n += 1
    return n
