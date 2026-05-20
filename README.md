# RepairGate

> RL-trained skill repair and abstention for LLM agent skill libraries
> — companion code for the EMNLP 2026 submission.

RepairGate is a 9B open-source skill maintainer trained with GRPO that:

1. **Repairs** skills through a discrete 7-action edit space
   (`ADD_PRECONDITION`, `TIGHTEN_WHEN_TO_APPLY`, `ADD_COUNTEREXAMPLE`,
   `SPLIT`, `MERGE`, `DELETE_CLAUSE`, `NOOP`).
2. **Abstains** before applying a misfiring skill via a counterfactually-trained gate
   head with asymmetric penalties (false-apply $-2.0$, false-abstain $-0.5$).
3. **Controls library growth** via overlap-aware regularization.

It is a drop-in replacement for the prompted Opus-class teacher used by SkillFlow
and adds a flat \$0.033 per-trial overhead independent of the base agent.

The paper sources are maintained separately and are not included in this repository.

## Repository layout

```
RepairGate/
├── libs/repairgate/                  # Action space, reward, GRPO loss, evaluation
│   └── data_construction/            # SFT + GRPO data-construction pipeline
│                                     # (Sonnet 4.6 teacher; paper Appendix E.4)
├── libs/skill_evolution/             # Patcher base class our policy plugs into
├── libs/harbor_noinstall_agents/     # LiteLLM adapter for Harbor task harness
├── libs/harbor_patches.py            # Integration shims for Harbor
├── libs/terminus_agent/, terminus_env/  # SkillFlow runtime adapters
├── configs/                          # SFT + GRPO + iter / baseline / pilot configs
│   ├── data_construction_sonnet46.yaml
│   ├── sft_qwen35_9b.yaml
│   ├── grpo_qwen35_9b.yaml
│   └── secrets.env.example           # copy to secrets.env and fill in your keys
├── scripts/
│   ├── build_sft_corpus_sonnet46.sh  # end-to-end paper-scale corpus build
│   ├── gpu_phase1_sft.sh             # cold-start SFT
│   └── gpu_phase3_grpo.sh            # multi-task GRPO
├── test_tasks_auxiliary/             # 32-task SkillFlow-protocol auxiliary corpus
│                                     # (4 families x 8 tasks, used for pilot rollouts)
├── data/sft_sonnet46/                # paper-scale training corpus (Sonnet 4.6 teacher)
│   ├── defect_pairs.jsonl            # 510 (S_bad, S_fixed) pairs (D1/D2/D3/mixed/edge)
│   ├── gate_items.jsonl              # 500 gate items @ 32:38:30 apply:abstain:repair
│   ├── repair_items.jsonl            # 500 stratified 125/125/125/75/50
│   ├── sft_train.jsonl, sft_val.jsonl  # 900 + 100 ChatML SFT split
│   ├── grpo_pool.jsonl               # 500 GRPO prompts disjoint from SFT val
│   ├── cf_table.jsonl                # 32 counterfactual entries from pilot vs vanilla
│   └── STATUS.md, dataset_stats.md   # provenance + per-stage counts
├── data/paper_stats.json             # aggregate run statistics from earlier teacher runs
├── findings/                         # drift-mechanism notes
├── analysis/                         # plotting + summary scripts
├── docker/harbor-cli-base/           # CLI Docker base image used by trial environments
├── family_job_runner.py              # vanilla SkillFlow runner
└── iterative_shared_skills_runner.py # iter pilot runner
```

## Quick start

### 1. Prerequisites

- Python 3.10+
- `uv` (or `pip` with a virtualenv)
- An `ANTHROPIC_API_KEY` for any Claude-class base agent / Sonnet 4.6 teacher
- For training: 1× A100/A800 80G (SFT, ~1 h) and 2× A800/H100 80G (GRPO, ~44 h)

### 2. Install

```bash
git clone https://github.com/xxy33/RepairGate.git
cd RepairGate

cp configs/secrets.env.example configs/secrets.env
# edit configs/secrets.env to fill in your API keys

uv sync                                 # installs harbor + dependencies
uv tool install 'harbor @ git+https://github.com/laude-institute/harbor.git'
```

### 3. Get the SkillFlow task suite

This repo does **not** redistribute the SkillFlow benchmark task definitions
(166 tasks across 20 families). Follow the SkillFlow project's public data
release instructions and place the tasks under `test_tasks/`:

```bash
mkdir -p test_tasks
# Populate test_tasks/ with the SkillFlow benchmark families.
# The directory layout must match what configs/*.yaml expect.
```

The 32-task auxiliary corpus used by the data-construction pipeline ships
in this repo under `test_tasks_auxiliary/` and does not need to be downloaded.

### 4. Reproduce a single iter run

```bash
source configs/secrets.env
uv run python iterative_shared_skills_runner.py \
    --config configs/iter.yaml
```

Results land under `jobs/<job_name>/` with one directory per family containing:

- `result.json` — aggregate pass-rate + cost
- `skill_patch_history.jsonl` — per-trial patch diff and counterfactual reward
- `SKILL.md` and per-trial skill snapshots
- `config.json` — exact runner configuration

### 5. Train RepairGate from the curated dataset

The paper-scale SFT + GRPO corpus lives under `data/sft_sonnet46/` and is built by
the `libs/repairgate/data_construction/` pipeline. To rebuild from scratch:

```bash
bash scripts/build_sft_corpus_sonnet46.sh    # ~50 min end-to-end, ~$60 in API
```

Two-phase training:

```bash
# Phase 1 — cold-start SFT (~1 h on a single A800 80G)
export REPAIRGATE_REPO=$PWD
export REPAIRGATE_WORKSPACE=/path/to/your/gpu/workspace
bash scripts/gpu_phase1_sft.sh

# Phase 2 — multi-task GRPO (~44 h on 2× A800 80G with veRL + vLLM)
bash scripts/gpu_phase3_grpo.sh
```

Hyperparameter details live in `configs/sft_qwen35_9b.yaml` and
`configs/grpo_qwen35_9b.yaml`.

### 6. Deploy as drop-in maintainer

The trained policy implements the SkillFlow `SkillPatchEvolver` interface, so
plugging it into any iter pipeline is a one-line import change:

```python
# replace the prompted teacher patcher
# from libs.skill_evolution.patcher import SkillPatchEvolver
from libs.repairgate.rollout import RLSkillPatchEvolver as SkillPatchEvolver
```

## Data construction pipeline

The `libs/repairgate/data_construction/` package builds the paper-scale training
corpus from a small auxiliary task suite. End-to-end stages:

1. **Auxiliary corpus** (`auxiliary_corpus.py`) — Sonnet 4.6 generates 32 tasks
   across 4 families using SkillFlow's `task.toml` / `instruction.md` / `tests/`
   protocol.
2. **Pilot rollouts** — vanilla (no-skill) + iter (with-skill) rollouts on the
   auxiliary corpus produce the counterfactual pair (`R^{with}`, `R^{without}`).
3. **CF table** (`counterfactual_table.py`) — pair (with, without) rollouts and
   compute `delta_cf` + proxy gate labels.
4. **Defect mining + scale-up** (`defect_injection.py`, `scale_up_repair_items.py`)
   — extract 10 canonical drift skills from historical iter logs, then Sonnet 4.6
   generates 500 (S_bad, S_fixed) variants stratified across D1/D2/D3/mixed/edge.
5. **Gate items** (`gate_item_builder.py`, `scale_up_gate_items.py`,
   `rebalance_gate_items.py`) — assemble gate-training prompts and rebalance to
   the paper's 32:38:30 apply:abstain:repair distribution.
6. **Repair items + SFT split** (`repair_item_builder.py`, `orchestrate.py`) —
   materialize repair items, merge with gate items, split 90/10 train/val.
7. **GRPO pool** (`orchestrate.py:stage8_grpo_pool`) — assemble GRPO prompts
   disjoint from the SFT validation set.

The full pipeline is driven by `scripts/build_sft_corpus_sonnet46.sh` and
configured by `configs/data_construction_sonnet46.yaml`. Current produced sizes:
500 gate items / 500 repair items / 900+100 SFT / 500 GRPO prompts — matching
paper Appendix E.4 exactly.

## Reproduction status

| Component | Status |
|---|---|
| 32-task auxiliary corpus | included (`test_tasks_auxiliary/`) |
| Sonnet 4.6 SFT + GRPO corpus | included (`data/sft_sonnet46/`) |
| Sonnet 4.5 / Sonnet 4.6 / Opus 4.6 vanilla + iter runs | summary in `data/paper_stats.json` |
| SFT corpus build (full) | scripted (`scripts/build_sft_corpus_sonnet46.sh`) |
| Phase 1 SFT | reproducible from `configs/sft_qwen35_9b.yaml` |
| Phase 2 GRPO | reproducible from `configs/grpo_qwen35_9b.yaml` |

## License

Apache 2.0. See [`LICENSE`](LICENSE).
