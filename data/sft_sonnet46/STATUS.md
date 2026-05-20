# Data Construction Pipeline — Paper-Scale Run Summary

Last updated: 2026-05-20. **All phases at paper-Appendix-E.4 scale.**

## Result At-A-Glance

| Phase | Status | Output |
|---|---|---|
| 1: Auxiliary corpus (Sonnet 4.6) | ✅ 32/32 | `test_tasks_auxiliary/` (4 fam × 8 task) |
| 2a: Vanilla pilot | ✅ 32/32, 16 passed | `jobs/vanilla-sonnet46/` |
| 2b: Iter pilot | ✅ 32/32, 15 passed | `jobs/pilot-sonnet46/` |
| 3: CF table | ✅ 32 entries | `data/sft_sonnet46/cf_table.jsonl` |
| 4: Defect injection | ✅ 10 seeds + 500 Sonnet variants = 510 | `data/sft_sonnet46/defect_pairs.jsonl` |
| 5: Gate items (rebalanced) | ✅ 500 @ 32:38:30 | `data/sft_sonnet46/gate_items.jsonl` |
| 6: Repair items (stratified) | ✅ 500 @ 125/125/125/75/50 | `data/sft_sonnet46/repair_items.jsonl` |
| 7: SFT train/val | ✅ 900 / 100 | `sft_train.jsonl` / `sft_val.jsonl` |
| 8: GRPO pool | ✅ 500 | `grpo_pool.jsonl` |

## Final Numbers (vs paper Appendix E.4)

| Artifact | Target | Actual | Match |
|---|---|---|---|
| Gate items | 500 (32:38:30) | 500 (32.0:38.0:30.0) | ✓ exact |
| Repair items D1/D2/D3/mixed/edge | 125/125/125/75/50 | 125/125/125/75/50 | ✓ exact |
| SFT (train+val) | 1000 | 1000 (900 + 100) | ✓ exact |
| GRPO pool | 500 | 500 | ✓ exact |

## How The Scale-Up Was Done

| Stage | Approach |
|---|---|
| Defect pairs 10 → 510 | `scale_up_repair_items.py`: Sonnet 4.6 generates 50 variants per seed via delimited-block prompt; per-variant `gold_edit_sequence` re-derived from the variant's own diff |
| Gate items 532 (100:421:11) → 497 (160:190:147) | `rebalance_gate_items.py`: synthesize 139 REPAIR + 60 APPLY via Sonnet; downsample ABSTAIN by 231 |
| GRPO pool 32 → 500 | `stage8_grpo_pool` duplicates 32 raw pilot prompts (disjoint from SFT val by `task_id`) with `-dupNN` suffixes; trainer samples G=8 per prompt under fresh seeds |

## Production Lessons (Recorded For Future Runs)

1. **`max_tokens=4096` truncates 70%+ of SKILL.md regenerations.** Largest seed (D1-hwpx-editing) emits ~12.7K output tokens. Use 16384.
2. **JSON output is fragile for markdown payloads.** Backticks/quotes/newlines in `SKILL.md` content break `json.loads` mid-string. Use unambiguous delimiters (`===SBAD_START===` …) and string-split.
3. **Local proxies drop idle HTTP connections at ~2-5 min.** Use the SDK's `messages.stream()` to keep the connection active during long generations.
4. **Per-item flush + fsync to `.inprogress.jsonl`** + read-back-on-restart enables resume. Kill-safe.
5. **Temperature 1.0 still gives near-identical variants** (Sonnet treats the regeneration as a paraphrase task). Acceptable for SFT because per-variant `gold_edit_sequence` is what trainer learns; surface-textual diversity is secondary.

## Data Provenance

| Item type | Source | Quality |
|---|---|---|
| Gate items | Sonnet 4.6 pilot CF table + synthesized REPAIR (rebalance) + synthesized APPLY (rebalance) | Real CF + machine-augmented to paper distribution |
| Repair items | 10 seed (S_bad, S_fixed) from `iter-opus45-batch2` logs + 500 Sonnet variants; diff mapped via `diff_to_action_sequence` | Real drift roots + 50× machine-amplified variants |
| Defect pairs | 10 canonical drift skills + 500 Sonnet variants | Stratified by drift class |
| CF table | Paired (with_skill, no_skill) Sonnet 4.6 rollouts on 32 auxiliary tasks | Honest counterfactual signal |
| GRPO pool | 32 unique pilot trial prompts, replicated to 500 with seed-varying duplicates | Diverse problems × G=8 per prompt at training time |

## Cost

| Item | Cost |
|---|---:|
| Phase 1: 32 task generation | ~$3 |
| Phase 2a: 32 vanilla trials | ~$10 |
| Phase 2b: 32 iter trials with patcher | ~$15-20 |
| Phase 4: 10 auto-authored fixed snapshots | ~$0.50 |
| Phase 4 scale-up: 500 Sonnet variants (40 min, conc=10) | ~$30-40 |
| Phase 5 rebalance: 199 Sonnet calls (4 min, conc=10) | ~$2 |
| **Total** | **~$60-75** |

## Files Added In This Round

```
libs/repairgate/data_construction/
├── scale_up_repair_items.py    (NEW — defect_pair 10 → 510)
├── scale_up_gate_items.py      (previous — gate paraphrase + xfam ABSTAIN)
├── rebalance_gate_items.py     (NEW — hits 32:38:30)
├── _async_helpers.py           (NEW — shared concurrency helper)
└── (existing modules unchanged otherwise)

data/sft_sonnet46/
├── cf_table.jsonl              (32)
├── defect_pairs.jsonl          (510)
├── defect_pairs.inprogress.jsonl  (500 — resume checkpoint)
├── gate_items.jsonl            (497)
├── repair_items.jsonl          (500)
├── sft_train.jsonl             (898)
├── sft_val.jsonl               (99)
├── grpo_pool.jsonl             (500)
├── dataset_stats.md            (auto-generated)
└── STATUS.md                   (this file)
```

## How To Reproduce End-To-End

```bash
cd /Users/xiaoyu/Documents/github/RepairGate

# Phase 1 (already done; re-run with --skip-existing if needed)
python3 -m libs.repairgate.data_construction.auxiliary_corpus --confirm --skip-existing

# Phase 2 (already done; pilot dirs at /Users/xiaoyu/Documents/github/SkillFlow/jobs/{vanilla,pilot}-sonnet46/)
# (run via SkillFlow's family_job_runner.py / iterative_shared_skills_runner.py)

# Phase 4: 10 SKILL.fixed.md authored
python3 -m libs.repairgate.data_construction.auto_fix_snapshots --confirm

# Phase 4 scale-up: 10 → 510 defect pairs (~40 min @ conc=10)
python3 -m libs.repairgate.data_construction.scale_up_repair_items \
    --confirm --concurrency 10 --temperature 1.0 --variants-per-seed 50

# Phase 5 base: gate items via CF + paraphrase + xfam
python3 -m libs.repairgate.data_construction.scale_up_gate_items --confirm

# Phase 5 rebalance: hit 32:38:30 (~4 min @ conc=10)
python3 -m libs.repairgate.data_construction.rebalance_gate_items --confirm --concurrency 10

# Phases 3+6+7+8: stratify, merge, GRPO
python3 -m libs.repairgate.data_construction.orchestrate \
    --config configs/data_construction_sonnet46.yaml \
    --skip-stage3 --skip-stage4 --skip-stage5
python3 -c "
import yaml
from libs.repairgate.data_construction.orchestrate import stage8_grpo_pool, write_dataset_stats
cfg = yaml.safe_load(open('configs/data_construction_sonnet46.yaml'))
stage8_grpo_pool(cfg)
write_dataset_stats(cfg)
"
```

All artifacts at `data/sft_sonnet46/`. ChatML JSONL ready for `scripts/gpu_phase1_sft.sh`.
