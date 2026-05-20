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
and adds a flat \$0.012 per-trial overhead independent of the base agent.

The accompanying paper sources live in [`paper/`](paper/main.tex). Compile with
`pdflatex` after installing the ACL style files in `paper/`.

## Repository layout

```
RepairGate/
├── libs/repairgate/         # Action space, reward, GRPO loss, evaluation
├── libs/skill_evolution/    # Patcher base class our policy plugs into
├── libs/harbor_patches.py   # Integration shims for the Harbor task harness
├── configs/                 # SFT + GRPO + iter/baseline run configs
│   ├── sft_qwen35_9b.yaml
│   ├── grpo_qwen35_9b.yaml
│   └── secrets.env.example  # copy to secrets.env and fill in your keys
├── scripts/
│   ├── gpu_phase1_sft.sh    # cold-start SFT
│   ├── gpu_phase3_grpo.sh   # multi-task GRPO
│   └── build_repair_dataset.sh
├── jobs/                    # curated artifacts from the Opus 4.5 teacher run
│   └── iter-opus45-batch1, iter-opus45-batch2/
│       └── per-trial result.json + skill_patch_history.jsonl + SKILL.md
├── data/paper_stats.json    # aggregate run statistics referenced by the paper
├── findings/                # drift-mechanism notes used in the paper appendices
├── analysis/                # scripts that produced the numbers in the paper
├── docker/harbor-cli-base/  # CLI Docker base image used by trial environments
└── paper/                   # camera-ready paper sources
```

## Quick start

### 1. Prerequisites

- Python 3.10+
- `uv` (or `pip` with a virtualenv)
- An `ANTHROPIC_API_KEY` for any Claude-class base agent
- For training: 1× A100/A800 80G (SFT, ~1 h) and 2× A800/H100 80G (GRPO, ~44 h)

### 2. Install

```bash
git clone <this-repo-url> RepairGate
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

The pre-curated repair dataset built from the 166-trial Opus 4.5 teacher run is
included under `data/`. Two-phase training is then:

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

## Curated experimental records

The `jobs/iter-opus45-batch1` and `jobs/iter-opus45-batch2` directories contain
**curated artifacts** from our 166-trial Opus 4.5 teacher run that produced the
SFT supervision and the gate's counterfactual labels. We retain the
small-and-meaningful files per trial:

- `result.json` — pass/fail + cost
- `skill_patch_history.jsonl` — patcher decisions
- `config.json` — exact replay configuration
- `SKILL.md` snapshots per trial and `final_skills/`

Raw `job.log` and `trial.log` files are excluded for size and privacy reasons.
They can be regenerated by re-running with the same configs.

`data/paper_stats.json` aggregates these records into the per-domain and
per-family numbers cited in the paper.

## Reproduction status

| Component | Status |
|---|---|
| 166-trial Opus 4.5 teacher run | included (curated) |
| Sonnet 4.5 / Sonnet 4.6 / Opus 4.6 vanilla + iter | summary in `data/paper_stats.json` |
| SWE-Skills-Bench transfer runs | summary statistics only |
| SFT corpus build | scripted (`scripts/build_repair_dataset.sh`) |
| Phase 1 SFT | reproducible from `configs/sft_qwen35_9b.yaml` |
| Phase 2 GRPO | reproducible from `configs/grpo_qwen35_9b.yaml` |

## License

Apache 2.0. See [`LICENSE`](LICENSE).

## Citation

```bibtex
@inproceedings{repairgate2026,
  title     = {RepairGate: RL-Trained Skill Repair and Abstention for Lifelong Agent Libraries},
  author    = {Anonymous},
  booktitle = {EMNLP},
  year      = {2026}
}
```

The benchmark this work builds on is cited in `paper/references.bib` (key
`zhang2026skillflow`).
