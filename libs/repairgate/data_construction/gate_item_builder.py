"""Phase 5: Assemble ~500 SFT gate items.

Distribution: APPLY:ABSTAIN:REPAIR ~ 32:38:30 (per paper Appendix E.4).

Sources:
    (a) Per-task counterfactual labels from the CF table.
    (b) Cross-family ABSTAIN pairs: route a mature skill from one family
        to a structurally unrelated family task.
    (c) Intermediate-snapshot pairs: early skill snapshot + later task to
        elicit ABSTAIN/REPAIR when the snapshot has become drift-prone.

Each item is a ChatML-style (system, user, assistant) tuple where the
assistant message is exactly the gate decision string ('apply' /
'abstain' / 'repair'). The deployment input x_t includes Delta_t^cand.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Iterator

from libs.repairgate.data_construction.schema import CFEntry, GateItem


def build_gate_prompt(
    *,
    skill_snapshot: str,
    task_instruction: str,
    trajectory_summary: str,
    reward_with_skill: float,
    candidate_patch: str,
) -> str:
    """Render the deployment-style x_t into a single user message.

    Layout matches the deployment prompt template used by the trained policy.
    """
    return (
        "<library>\n"
        f"{skill_snapshot or '(empty)'}\n"
        "</library>\n\n"
        "<task>\n"
        f"{task_instruction}\n"
        "</task>\n\n"
        "<trace>\n"
        f"{trajectory_summary}\n"
        "</trace>\n\n"
        f"<reward>{reward_with_skill}</reward>\n\n"
        "<candidate_patch>\n"
        f"{candidate_patch}\n"
        "</candidate_patch>\n\n"
        "Decide: apply, abstain, or repair.\n"
        "Respond with the gate decision only."
    )


def build_gate_items_from_cf(entries: Iterable[CFEntry]) -> Iterator[GateItem]:
    """Convert each CFEntry into a stub GateItem.

    The real prompt fields (skill_snapshot, task_instruction, trajectory, ...)
    must be looked up from the pilot rollout corpus alongside the CF entry.
    This function emits a skeleton with provenance only; the loader stage is
    plugged in by the orchestration script.
    """
    for e in entries:
        yield GateItem(
            item_id=f"gate-{e.task_id}",
            proxy_label=e.proxy_label,
            prompt_user="",  # to be filled by orchestration script
            prompt_system="",
            rationale=(
                f"task={e.task_id} family={e.family} "
                f"R_S={e.reward_with_skill} R_empty={e.reward_no_skill} "
                f"delta_cf={e.delta_cf} skill_causal={e.skill_causal_indicator}"
            ),
        )


def dump_gate_items(items: Iterable[GateItem], out_path: Path) -> int:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with out_path.open("w") as f:
        for it in items:
            f.write(json.dumps(it.to_dict()) + "\n")
            n += 1
    return n
