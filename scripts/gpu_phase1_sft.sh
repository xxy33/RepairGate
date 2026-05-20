#!/usr/bin/env bash
# Phase 1: Cold-start SFT on GPU server.
#
# Prereq:
#   - Repo synced to $REPAIRGATE_REPO (e.g. /workspace/RepairGate)
#   - data/sft_train.jsonl + data/sft_val.jsonl + data/dataset_info.json in place
#   - uv + torch + llamafactory installed
#
# Usage:
#   bash scripts/gpu_phase1_sft.sh

set -euo pipefail

cd "$(dirname "$0")/.."

# 1. Install deps if missing
uv tool install --quiet llamafactory 2>/dev/null || true
if ! uv tool list 2>/dev/null | grep -q llamafactory; then
    echo "Installing LLaMA-Factory via pip..."
    uv pip install "llamafactory[torch,bitsandbytes]" wandb
fi

# 2. Download base model (cached)
MODEL_CACHE="$HOME/.cache/huggingface"
if [ ! -d "$MODEL_CACHE/hub/models--Qwen--Qwen3.5-9B-Instruct" ]; then
    echo "Downloading Qwen3.5-9B-Instruct..."
    uv run hf download Qwen/Qwen3.5-9B-Instruct
fi

# 3. Validate dataset exists
if [ ! -f data/sft_train.jsonl ]; then
    echo "ERROR: data/sft_train.jsonl not found. Run scripts/build_repair_dataset.sh first."
    exit 1
fi

TRAIN_SIZE=$(wc -l < data/sft_train.jsonl)
VAL_SIZE=$(wc -l < data/sft_val.jsonl 2>/dev/null || echo 0)
echo "=== Dataset ==="
echo "  train: $TRAIN_SIZE samples"
echo "  val:   $VAL_SIZE samples"

# 4. Launch training
echo ""
echo "=== Starting SFT training ==="
echo "  Config: configs/sft_qwen35_9b.yaml"
echo "  Output: output/sft_qwen35_9b/"
echo ""
uv run llamafactory-cli train configs/sft_qwen35_9b.yaml

# 5. Summary
echo ""
echo "=== SFT DONE ==="
echo "Checkpoint: output/sft_qwen35_9b/"
ls -la output/sft_qwen35_9b/*.safetensors 2>/dev/null | tail -3
echo ""
echo "Next: run quick eval on held-out samples:"
echo "  PYTHONPATH=. uv run python scripts/eval_sft_val.py --ckpt output/sft_qwen35_9b --val data/sft_val.jsonl"
