"""veRL-compatible reward function for RepairGate GRPO training.

Entry point signature matches veRL's custom_reward_function protocol:
    compute_grpo_reward(data_source, solution_str, ground_truth, extra_info) -> float

Where:
    data_source: prompt dict from train_files jsonl
    solution_str: policy's full output string (repair output or gate output)
    ground_truth: usually unused in our case (we use CF lookup)
    extra_info: our config (cf_table_path, weights)

Called once per (prompt, rollout) pair; GRPO G=8 means 8 calls per prompt.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from libs.repairgate.action_space import parse_edit_sequence, apply_edit_sequence
from libs.repairgate.reward import (
    CounterfactualTable,
    RewardConfig,
    compute_reward,
)


# ---------------------- veRL custom reward entrypoint ----------------------


_CF_TABLE: CounterfactualTable | None = None
_CFG: RewardConfig | None = None


def _get_cf_table(path: str | None) -> CounterfactualTable:
    global _CF_TABLE
    if _CF_TABLE is None:
        _CF_TABLE = CounterfactualTable(Path(path) if path else None)
    return _CF_TABLE


def _get_cfg(extra_info: dict[str, Any]) -> RewardConfig:
    global _CFG
    if _CFG is None:
        _CFG = RewardConfig(
            alpha_length=float(extra_info.get("alpha_length", 0.05)),
            beta_overlap=float(extra_info.get("beta_overlap", 0.10)),
            gamma_gate=float(extra_info.get("gamma_gate", 0.5)),
        )
    return _CFG


def compute_grpo_reward(
    data_source: dict[str, Any] | str,
    solution_str: str,
    ground_truth: Any = None,
    extra_info: dict[str, Any] | None = None,
) -> float:
    """veRL-compatible reward entry.

    Expected data_source (after veRL parses train jsonl):
        {
            "prompt": str,
            "skill_id": str,
            "task_key": str,              # "family::task"
            "true_gate": str,             # 'apply' / 'abstain' / 'request_repair'
            "skill_before": str,          # current skill content (for anti-overlap)
            "other_skills": list[str],    # other SKILL.md in library
            "head": str,                  # 'repair' or 'gate'
        }
    """
    if isinstance(data_source, str):
        # veRL may pass just the prompt string; fall back to neutral reward
        return 0.0

    extra_info = extra_info or {}
    cf_table = _get_cf_table(extra_info.get("cf_table_path"))
    cfg = _get_cfg(extra_info)

    head = data_source.get("head", "repair")

    if head == "repair":
        # Extract edited skill from solution
        edited_skill = _extract_edited_skill(solution_str, data_source.get("skill_before", ""))
        gate_decision = "apply"  # for repair head, skip gate reward
        true_gate = None  # disable gate reward component
    elif head == "gate":
        gate_decision = _extract_gate_decision(solution_str)
        edited_skill = data_source.get("skill_before", "")
        true_gate = data_source.get("true_gate")
    else:
        return 0.0

    breakdown = compute_reward(
        skill_edit=edited_skill,
        skill_id=data_source.get("skill_id", ""),
        task_key=data_source.get("task_key", ""),
        current_library=data_source.get("other_skills", []),
        gate_decision=gate_decision,
        true_gate_label=true_gate,
        cf_table=cf_table,
        cfg=cfg,
    )

    return breakdown.total


# ---------------------- Helpers ----------------------


def _extract_edited_skill(solution_str: str, skill_before: str) -> str:
    """Parse solution into either (a) free-form [NEW_SKILL] or (b) ACTION grammar."""
    if "[NEW_SKILL]" in solution_str:
        _, _, tail = solution_str.partition("[NEW_SKILL]")
        return tail.strip()

    edits = parse_edit_sequence(solution_str)
    if not edits:
        return skill_before
    return apply_edit_sequence(skill_before, edits)


def _extract_gate_decision(solution_str: str) -> str:
    """Extract lowercase gate decision."""
    for line in solution_str.splitlines():
        if line.strip().upper().startswith("DECISION:"):
            _, _, val = line.partition(":")
            d = val.strip().lower()
            if d in ("apply", "abstain", "request_repair"):
                return d
            if "apply" in d:
                return "apply"
            if "abstain" in d:
                return "abstain"
            if "repair" in d:
                return "request_repair"
    return "request_repair"  # conservative default


# ---------------------- Build GRPO training prompts ----------------------

# Pipeline: repair_dataset.jsonl -> grpo_prompts_{train,val}.jsonl
# Each row is a prompt for one head. Reward fn reads skill_id/task_key/head from it.

def build_grpo_prompts(
    repair_dataset_path: Path,
    output_train: Path,
    output_val: Path,
    val_ratio: float = 0.1,
) -> tuple[int, int]:
    """Convert RepairDatasetEntry jsonl into GRPO prompt jsonl."""
    import json
    import random

    from libs.repairgate.data import load_jsonl
    from libs.repairgate.prompts import (
        GATE_SYSTEM_PROMPT,
        REPAIR_SYSTEM_PROMPT,
        build_gate_user_prompt,
        build_repair_user_prompt,
    )

    entries = list(load_jsonl(repair_dataset_path))
    random.seed(42)
    random.shuffle(entries)

    n_val = max(1, int(len(entries) * val_ratio))
    val_entries = entries[:n_val]
    train_entries = entries[n_val:]

    def write(entries_, out_path):
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w") as f:
            for e in entries_:
                for head in ("repair", "gate"):
                    sys_p = REPAIR_SYSTEM_PROMPT if head == "repair" else GATE_SYSTEM_PROMPT
                    user_p = (
                        build_repair_user_prompt(e) if head == "repair" else build_gate_user_prompt(e)
                    )
                    # Combine system+user for a single prompt field (veRL will chat-format)
                    prompt = f"<|im_start|>system\n{sys_p}<|im_end|>\n<|im_start|>user\n{user_p}<|im_end|>\n<|im_start|>assistant\n"
                    f.write(
                        json.dumps(
                            {
                                "prompt": prompt,
                                "skill_id": e.skill_id,
                                "task_key": f"{e.family}::{e.task}",
                                "true_gate": e.gate_label,
                                "skill_before": e.skill_before_md,
                                "other_skills": [],
                                "head": head,
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )

    write(train_entries, output_train)
    write(val_entries, output_val)
    return len(train_entries) * 2, len(val_entries) * 2


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", type=Path, default=Path("data/repair_dataset.jsonl"))
    ap.add_argument(
        "--train-out", type=Path, default=Path("data/grpo_prompts_train.jsonl")
    )
    ap.add_argument(
        "--val-out", type=Path, default=Path("data/grpo_prompts_val.jsonl")
    )
    ap.add_argument("--val-ratio", type=float, default=0.1)
    args = ap.parse_args()

    n_train, n_val = build_grpo_prompts(
        args.dataset, args.train_out, args.val_out, args.val_ratio
    )
    print(f"Wrote {n_train} train / {n_val} val GRPO prompts")
    print(f"  train: {args.train_out}")
    print(f"  val:   {args.val_out}")
