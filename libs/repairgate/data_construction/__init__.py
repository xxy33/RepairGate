"""Data construction pipeline for RepairGate v2 (Sonnet 4.6 teacher).

Pipeline stages, run in order:

    1. auxiliary_corpus      : generate 4 families x 8 tasks via Sonnet 4.6
                               (instruction.md + pytest + sample data)
    2. pilot_runner          : run Sonnet 4.6 as solver+patcher on each task
                               under both with-skill and no-skill conditions
                               -> rollouts/<task>/{with_skill,no_skill}/
    3. counterfactual_table  : aggregate paired rollouts into cf_table.jsonl
                               with proxy gate labels per Eq. (3) of the paper
    4. defect_injection      : reconstruct 10 canonical drift instances from
                               historical Opus 4.5 SkillFlow logs; produce
                               (S_bad, S_fixed) pairs + gold action sequences
    5. gate_item_builder     : assemble ~500 SFT gate items
                               (APPLY:ABSTAIN:REPAIR ~ 32:38:30)
    6. repair_item_builder   : assemble ~500 SFT repair items
                               (D1 125 / D2 125 / D3 125 / mixed 75 / edge 50)
    7. grpo_pool_builder     : assemble ~500 GRPO prompts, disjoint from SFT val

All outputs land under data/sft_sonnet46/.
"""

from libs.repairgate.data_construction.schema import (
    AuxiliaryTask,
    CFEntry,
    DefectPair,
    GateItem,
    RepairItem,
    RolloutOutcome,
)

__all__ = [
    "AuxiliaryTask",
    "CFEntry",
    "DefectPair",
    "GateItem",
    "RepairItem",
    "RolloutOutcome",
]
