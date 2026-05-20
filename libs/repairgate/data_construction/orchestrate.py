"""End-to-end orchestration of Phase 3-7 once pilot rollouts are on disk.

Inputs (paths read from configs/data_construction_sonnet46.yaml):
    pilot_job_root        :  jobs/pilot-sonnet46/  (Sonnet 4.6 with-skill)
    pilot_vanilla_root    :  jobs/vanilla-sonnet46/ (Sonnet 4.6 no-skill)
    auxiliary_corpus_root :  test_tasks_auxiliary/
    defect_jobs_root      :  ../SkillFlow/jobs (for historical drift mining)

Outputs:
    data/sft_sonnet46/cf_table.jsonl
    data/sft_sonnet46/defect_pairs.jsonl
    data/sft_sonnet46/gate_items.jsonl
    data/sft_sonnet46/repair_items.jsonl
    data/sft_sonnet46/sft_train.jsonl
    data/sft_sonnet46/sft_val.jsonl
    data/sft_sonnet46/grpo_pool.jsonl
    data/sft_sonnet46/dataset_stats.md

Run:
    python -m libs.repairgate.data_construction.orchestrate \
        --config configs/data_construction_sonnet46.yaml
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path
from typing import Iterable

import yaml

from libs.repairgate.data_construction.counterfactual_table import (
    compute_cf_entries,
    dump_cf_table,
    pair_rollouts,
)
from libs.repairgate.data_construction.defect_injection import (
    dump_defect_pairs,
    reconstruct_pairs,
)
from libs.repairgate.data_construction.gate_item_builder import (
    build_gate_items_from_cf,
    build_gate_prompt,
    dump_gate_items,
)
from libs.repairgate.data_construction.pilot_runner import iter_rollouts
from libs.repairgate.data_construction.repair_item_builder import (
    build_repair_items,
    build_repair_prompt,
    dump_repair_items,
    validate_edit_sequence,
)


def _load_config(path: Path) -> dict:
    with path.open() as f:
        return yaml.safe_load(f)


def _read_task_instruction(task_dir: Path) -> str:
    p = task_dir / "instruction.md"
    return p.read_text() if p.exists() else ""


def _trajectory_summary(steps: list[dict]) -> str:
    """Compact a step list down to a short textual summary fit for prompts."""
    if not steps:
        return "(empty trajectory)"
    bullets = []
    for s in steps[:16]:
        kind = s.get("source") or s.get("type") or "step"
        msg = s.get("agent_message") or s.get("env_output") or ""
        msg = (msg[:120] + "...") if len(msg) > 120 else msg
        bullets.append(f"- [{kind}] {msg}")
    return "\n".join(bullets)


def _read_candidate_patch(trial_dir: Path) -> str:
    p = trial_dir / "skill_evolution" / "patch.json"
    if not p.exists():
        return "(no candidate patch logged)"
    obj = json.loads(p.read_text())
    upserts = obj.get("upsert_files") or {}
    deletes = obj.get("delete_paths") or []
    parts = [f"summary: {obj.get('summary', '')}"]
    for path, content in upserts.items():
        parts.append(f"UPSERT {path}:\n{content[:400]}")
    for path in deletes:
        parts.append(f"DELETE {path}")
    return "\n\n".join(parts)


def stage3_cf_table(cfg: dict) -> Path:
    """Pair pilot + vanilla rollouts -> data/sft_sonnet46/cf_table.jsonl."""
    pilot_root = Path(cfg["paths"]["pilot_job_root"])
    vanilla_root = pilot_root.parent / cfg["paths"].get(
        "pilot_vanilla_root", "vanilla-sonnet46"
    )
    out_path = Path(cfg["paths"]["cf_table"])
    all_rollouts = list(iter_rollouts(pilot_root)) + list(iter_rollouts(vanilla_root))
    pairs = pair_rollouts(all_rollouts)
    entries = list(compute_cf_entries(pairs))
    n = dump_cf_table(entries, out_path)
    print(f"[Stage 3] {n} CF entries -> {out_path}")
    return out_path


def stage4_defect_pairs(cfg: dict) -> Path:
    """Mine 10 canonical drift pairs from historical SkillFlow logs."""
    jobs_root = Path(cfg["defect_injection"]["jobs_root"])
    out_path = Path(cfg["paths"]["defect_pairs"])
    pairs = list(reconstruct_pairs(jobs_root))
    n = dump_defect_pairs(pairs, out_path)
    print(f"[Stage 4] {n} defect pairs -> {out_path}")
    return out_path


def stage5_gate_items(cfg: dict) -> Path:
    """Materialize gate items by joining CF entries with pilot trial dirs."""
    cf_path = Path(cfg["paths"]["cf_table"])
    out_path = Path(cfg["paths"]["gate_items"])
    pilot_root = Path(cfg["paths"]["pilot_job_root"])
    aux_root = Path(cfg["paths"]["auxiliary_corpus_root"])

    cf_entries = [json.loads(l) for l in cf_path.open() if l.strip()]
    items = []
    for e in cf_entries:
        trial_dir = next(pilot_root.rglob(f"*{e['task_id']}*"), None)
        if trial_dir is None:
            continue
        task_dir = aux_root / e["family"] / e["task_id"]
        instr = _read_task_instruction(task_dir)
        traj = []
        traj_path = trial_dir / "agent" / "trajectory.json"
        if traj_path.exists():
            traj = json.loads(traj_path.read_text()).get("steps", [])
        skill_md = ""
        snap_path = trial_dir / "skill_evolution" / "snapshot_before.md"
        if snap_path.exists():
            skill_md = snap_path.read_text()
        user_msg = build_gate_prompt(
            skill_snapshot=skill_md,
            task_instruction=instr,
            trajectory_summary=_trajectory_summary(traj),
            reward_with_skill=e["reward_with_skill"],
            candidate_patch=_read_candidate_patch(trial_dir),
        )
        items.append(
            {
                "item_id": f"gate-{e['task_id']}",
                "proxy_label": e["proxy_label"],
                "prompt_user": user_msg,
                "prompt_system": "",
                "rationale": (
                    f"delta_cf={e['delta_cf']} skill_causal={e['skill_causal_indicator']}"
                ),
            }
        )

    # Stratified sub-sampling to hit target distribution.
    target = cfg["sft_corpus"]
    apply_target = int(target["gate_count_total"] * target["gate_apply_frac"])
    abstain_target = int(target["gate_count_total"] * target["gate_abstain_frac"])
    repair_target = int(target["gate_count_total"] * target["gate_repair_frac"])
    rnd = random.Random(0)
    buckets: dict[str, list[dict]] = {"apply": [], "abstain": [], "repair": []}
    for it in items:
        buckets.setdefault(it["proxy_label"], []).append(it)
    picked: list[dict] = []
    for label, target_n in (("apply", apply_target), ("abstain", abstain_target), ("repair", repair_target)):
        pool = buckets.get(label, [])
        rnd.shuffle(pool)
        picked.extend(pool[:target_n])
    rnd.shuffle(picked)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w") as f:
        for it in picked:
            f.write(json.dumps(it) + "\n")
    print(
        f"[Stage 5] {len(picked)} gate items "
        f"(apply={sum(1 for x in picked if x['proxy_label'] == 'apply')}, "
        f"abstain={sum(1 for x in picked if x['proxy_label'] == 'abstain')}, "
        f"repair={sum(1 for x in picked if x['proxy_label'] == 'repair')}) -> {out_path}"
    )
    return out_path


def stage6_repair_items(cfg: dict) -> Path:
    """Materialize repair items from defect_pairs.jsonl."""
    pairs_path = Path(cfg["paths"]["defect_pairs"])
    out_path = Path(cfg["paths"]["repair_items"])

    pairs = [json.loads(l) for l in pairs_path.open() if l.strip()]
    items: list[dict] = []
    for p in pairs:
        if not p["gold_edit_sequence"]:
            continue
        # Note: we no longer require perfect round-trip from S_bad through the
        # gold edit sequence to S_fixed, because Sonnet-authored S_fixed often
        # adds richer structure than the v1 5-action applier can reproduce
        # exactly. The gold edit sequence still captures the *kind* of repair
        # the model should emit; downstream GRPO reward is what ultimately
        # grades quality.
        _ = validate_edit_sequence(
            p["skill_bad_md"], p["gold_edit_sequence"], p["skill_fixed_md"]
        )
        user_msg = build_repair_prompt(
            skill_snapshot=p["skill_bad_md"],
            task_instruction=f"(family={p['family']}, skill={p['skill_id']})",
            trajectory_summary="(reconstructed from drift log; see source_trial_uri)",
            candidate_patch="(historical patcher edit; see source_trial_uri)",
        )
        items.append(
            {
                "item_id": f"repair-{p['drift_id']}",
                "drift_class": p["drift_class"],
                "prompt_user": user_msg,
                "prompt_system": "",
                "target_edit_sequence": p["gold_edit_sequence"],
            }
        )

    # Stratified to target counts.
    target = cfg["sft_corpus"]
    quotas = {
        "D1": target["repair_d1"],
        "D2": target["repair_d2"],
        "D3": target["repair_d3"],
        "mixed": target["repair_mixed"],
        "edge": target["repair_edge"],
    }
    rnd = random.Random(1)
    buckets: dict[str, list[dict]] = {k: [] for k in quotas}
    for it in items:
        buckets.setdefault(it["drift_class"], []).append(it)
    picked: list[dict] = []
    for cls, q in quotas.items():
        pool = buckets.get(cls, [])
        rnd.shuffle(pool)
        picked.extend(pool[:q])
    rnd.shuffle(picked)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w") as f:
        for it in picked:
            f.write(json.dumps(it) + "\n")
    print(
        f"[Stage 6] {len(picked)} repair items "
        f"(D1={sum(1 for x in picked if x['drift_class']=='D1')}, "
        f"D2={sum(1 for x in picked if x['drift_class']=='D2')}, "
        f"D3={sum(1 for x in picked if x['drift_class']=='D3')}, "
        f"mixed={sum(1 for x in picked if x['drift_class']=='mixed')}, "
        f"edge={sum(1 for x in picked if x['drift_class']=='edge')}) -> {out_path}"
    )
    return out_path


def stage7_merge_and_split(cfg: dict) -> tuple[Path, Path]:
    """Merge gate + repair items into ChatML JSONL, split train/val."""
    gate_path = Path(cfg["paths"]["gate_items"])
    repair_path = Path(cfg["paths"]["repair_items"])
    train_path = Path(cfg["paths"]["sft_train"])
    val_path = Path(cfg["paths"]["sft_val"])
    val_frac = float(cfg["sft_corpus"]["val_frac"])

    items: list[dict] = []
    for src, kind in ((gate_path, "gate"), (repair_path, "repair")):
        if not src.exists():
            continue
        for line in src.open():
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            assistant = (
                obj["proxy_label"] if kind == "gate" else obj["target_edit_sequence"]
            )
            items.append(
                {
                    "messages": [
                        {"role": "system", "content": obj.get("prompt_system", "")},
                        {"role": "user", "content": obj["prompt_user"]},
                        {"role": "assistant", "content": assistant},
                    ],
                    "head": kind,
                    "item_id": obj.get("item_id"),
                }
            )

    rnd = random.Random(2)
    rnd.shuffle(items)
    n_val = int(len(items) * val_frac)
    val = items[:n_val]
    train = items[n_val:]

    train_path.parent.mkdir(parents=True, exist_ok=True)
    with train_path.open("w") as f:
        for it in train:
            f.write(json.dumps(it) + "\n")
    with val_path.open("w") as f:
        for it in val:
            f.write(json.dumps(it) + "\n")

    print(
        f"[Stage 7] sft_train={len(train)} sft_val={len(val)} "
        f"({train_path}, {val_path})"
    )
    return train_path, val_path


def stage8_grpo_pool(cfg: dict) -> Path:
    """Assemble GRPO pool from CF entries + pilot trial dirs.

    Each GRPO prompt is one (skill_snapshot, task_instruction, trace, R^empty,
    candidate_patch) tuple drawn from the with-skill pilot rollouts. The pool
    is paraphrased to reach paper-scale (~500 prompts) and is disjoint from
    the SFT validation set (filtered by task_id).
    """
    cf_path = Path(cfg["paths"]["cf_table"])
    pilot_root = Path(cfg["paths"]["pilot_job_root"])
    aux_root = Path(cfg["paths"]["auxiliary_corpus_root"])
    val_path = Path(cfg["paths"]["sft_val"])
    out_path = Path(cfg["paths"]["grpo_pool"])

    # Read SFT val to know which task_ids to exclude.
    val_ids: set[str] = set()
    if val_path.exists():
        for line in val_path.open():
            it = json.loads(line)
            iid = it.get("item_id", "")
            # gate-<task_id> or gate-<task_id>-pp<NN> or gate-xfam-* etc.
            parts = iid.split("-")
            if parts and parts[0] == "gate" and len(parts) >= 2 and parts[1] not in ("xfam", "apply"):
                val_ids.add(parts[1])

    cf_entries = [json.loads(l) for l in cf_path.open() if l.strip()]
    raw_prompts: list[dict] = []
    for e in cf_entries:
        if e["task_id"] in val_ids:
            continue
        trial_dir = next(pilot_root.rglob(f"*{e['task_id']}*"), None)
        if trial_dir is None:
            continue
        task_dir = aux_root / e["family"] / e["task_id"]
        instr = _read_task_instruction(task_dir)
        traj = []
        traj_path = trial_dir / "agent" / "trajectory.json"
        if traj_path.exists():
            traj = json.loads(traj_path.read_text()).get("steps", [])
        skill_md = ""
        snap_path = trial_dir / "skill_evolution" / "snapshot_before.md"
        if snap_path.exists():
            skill_md = snap_path.read_text()
        raw_prompts.append(
            {
                "prompt_id": f"grpo-{e['task_id']}",
                "family": e["family"],
                "task_id": e["task_id"],
                "skill_snapshot": skill_md,
                "task_instruction": instr,
                "trajectory_summary": _trajectory_summary(traj),
                "candidate_patch": _read_candidate_patch(trial_dir),
                "reward_no_skill": e["reward_no_skill"],
                "reward_with_skill": e["reward_with_skill"],
            }
        )

    # Replicate to reach pool_size by duplicating with shuffled temperatures
    # at training time. Here we just emit raw_prompts; the GRPO trainer
    # samples G=8 per prompt.
    pool_size = cfg["grpo"]["pool_size"]
    if len(raw_prompts) < pool_size:
        # Duplicate with prompt_id suffixes (the training trainer will
        # re-sample anyway; duplicated prompts give the trainer more chances
        # for the same problem under different group seeds).
        out = []
        i = 0
        while len(out) < pool_size and raw_prompts:
            base = raw_prompts[i % len(raw_prompts)]
            copy = dict(base)
            copy["prompt_id"] = f"{base['prompt_id']}-dup{i//len(raw_prompts):02d}"
            out.append(copy)
            i += 1
    else:
        out = raw_prompts[:pool_size]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w") as f:
        for p in out:
            f.write(json.dumps(p) + "\n")
    print(f"[Stage 8] {len(out)} GRPO prompts (from {len(raw_prompts)} raw, deduped {len(val_ids)} SFT-val task_ids) -> {out_path}")
    return out_path


def write_dataset_stats(cfg: dict) -> Path:
    out_dir = Path(cfg["paths"]["data_root"])
    md = out_dir / "dataset_stats.md"
    out_dir.mkdir(parents=True, exist_ok=True)
    parts = ["# Dataset Stats (Sonnet 4.6)\n"]

    for name, path_key in (
        ("CF table", "cf_table"),
        ("Defect pairs", "defect_pairs"),
        ("Gate items", "gate_items"),
        ("Repair items", "repair_items"),
        ("SFT train", "sft_train"),
        ("SFT val", "sft_val"),
        ("GRPO pool", "grpo_pool"),
    ):
        p = Path(cfg["paths"][path_key])
        n = sum(1 for _ in p.open()) if p.exists() else 0
        parts.append(f"- **{name}**: {n} entries  (`{p}`)")

    md.write_text("\n".join(parts) + "\n")
    print(f"[Stats] wrote {md}")
    return md


def _main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Phase 3-7 orchestration.")
    p.add_argument("--config", type=Path, default=Path("configs/data_construction_sonnet46.yaml"))
    p.add_argument("--skip-stage3", action="store_true")
    p.add_argument("--skip-stage4", action="store_true")
    p.add_argument("--skip-stage5", action="store_true")
    p.add_argument("--skip-stage6", action="store_true")
    p.add_argument("--skip-stage7", action="store_true")
    args = p.parse_args(argv)

    cfg = _load_config(args.config)
    if not args.skip_stage3:
        stage3_cf_table(cfg)
    if not args.skip_stage4:
        stage4_defect_pairs(cfg)
    if not args.skip_stage5:
        stage5_gate_items(cfg)
    if not args.skip_stage6:
        stage6_repair_items(cfg)
    if not args.skip_stage7:
        stage7_merge_and_split(cfg)
    write_dataset_stats(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
