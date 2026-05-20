#!/usr/bin/env bash
# Phase 3: Multi-task GRPO training for RepairGate.
#
# Prereq on GPU server:
#   - SFT ckpt at $REPAIRGATE_WORKSPACE/output/sft_qwen35_9b/ (from Phase 1)
#   - veRL installed: pip install verl[vllm,flashattn]
#   - data/repair_dataset.jsonl + data/cf_table.jsonl present
#
# Usage:
#   export REPAIRGATE_WORKSPACE=/path/to/your/gpu/workspace
#   export REPAIRGATE_REPO=/path/to/this/repo
#   bash scripts/gpu_phase3_grpo.sh

set -euo pipefail

WORKSPACE="${REPAIRGATE_WORKSPACE:-/workspace}"
REPO_DIR="${REPAIRGATE_REPO:-$(cd "$(dirname "$0")/.."; pwd)}"

cd "$REPO_DIR"

# 1. Build GRPO-format prompts from repair dataset
echo "=== Building GRPO prompts ==="
PYTHONPATH=. uv run python libs/repairgate/grpo_reward.py \
    --dataset data/repair_dataset.jsonl \
    --train-out data/grpo_prompts_train.jsonl \
    --val-out data/grpo_prompts_val.jsonl

echo ""
echo "=== Dataset sizes ==="
echo "  train: $(wc -l < data/grpo_prompts_train.jsonl) prompts"
echo "  val:   $(wc -l < data/grpo_prompts_val.jsonl) prompts"

# 2. Sanity check CF table
CF_COUNT=$(wc -l < data/cf_table.jsonl 2>/dev/null || echo 0)
echo "  CF table: $CF_COUNT records"
if [ "$CF_COUNT" -lt 10 ]; then
    echo "WARN: CF table has < 10 records. GRPO reward will be mostly 0."
fi

# 3. Launch veRL GRPO
echo ""
echo "=== Launching veRL GRPO training ==="
echo "  Config: configs/grpo_qwen35_9b.yaml"
echo "  Output: $WORKSPACE/output/grpo_qwen35_9b/"
echo ""

cd "$WORKSPACE/verl"
uv run python3 -m verl.trainer.main_ppo \
    --config-path="$REPO_DIR/configs" \
    --config-name=grpo_qwen35_9b

# 4. After training
echo ""
echo "=== GRPO DONE ==="
ls -la "$WORKSPACE/output/grpo_qwen35_9b/" | tail -10
echo ""
echo "Next: drop in RepairGate for SkillFlow evaluation"
echo "  modify iterative_shared_skills_runner to use RLSkillPatchEvolver"
echo "  bash scripts/gpu_phase4_eval.sh"
