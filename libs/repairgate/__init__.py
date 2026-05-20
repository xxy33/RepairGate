"""RepairGate: RL-trained skill editor + abstention gate for agentic systems.

Main components:
- action_space: 7 structured edit actions on skill files
- policy: Qwen3.5-9B with dual heads (repair + gate)
- reward: Δsuccess + length/overlap regularizers + counterfactual gate reward
- data: dataset construction from teacher + weak student runs
- rollout: frozen downstream agent rollouts for reward computation
- train_sft: cold-start SFT entry
- train_grpo: multi-task GRPO entry
- eval: SkillFlow-integrated evaluation (drop-in replacement for SkillPatchEvolver)
"""

from libs.repairgate.action_space import (
    EDIT_ACTIONS,
    GATE_DECISIONS,
    EditAction,
    GateDecision,
    parse_edit_sequence,
    apply_edit_sequence,
)

__all__ = [
    "EDIT_ACTIONS",
    "GATE_DECISIONS",
    "EditAction",
    "GateDecision",
    "parse_edit_sequence",
    "apply_edit_sequence",
]
