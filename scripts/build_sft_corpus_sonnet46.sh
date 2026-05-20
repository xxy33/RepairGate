#!/usr/bin/env bash
# End-to-end SFT corpus construction (Sonnet 4.6 teacher).
#
# Stages:
#   1. auxiliary_corpus    -> test_tasks_auxiliary/                (needs API key)
#   2. pilot_runner        -> jobs/pilot-sonnet46/                 (needs API key, SkillFlow)
#                          -> jobs/vanilla-sonnet46/
#   3. counterfactual_table -> data/sft_sonnet46/cf_table.jsonl
#   4. defect_injection     -> data/sft_sonnet46/defect_pairs.jsonl
#   5. gate_item_builder    -> data/sft_sonnet46/gate_items.jsonl
#   6. repair_item_builder  -> data/sft_sonnet46/repair_items.jsonl
#   7. merge + split        -> sft_train.jsonl / sft_val.jsonl
#
# Usage:
#   bash scripts/build_sft_corpus_sonnet46.sh             # dry run (lists what would be done)
#   bash scripts/build_sft_corpus_sonnet46.sh --confirm   # actually run; needs ANTHROPIC_API_KEY
#
# Individual stages are runnable via the module CLI:
#   python -m libs.repairgate.data_construction.auxiliary_corpus --confirm
#   python -m libs.repairgate.data_construction.orchestrate --config configs/data_construction_sonnet46.yaml

set -euo pipefail
cd "$(dirname "$0")/.."

CONFIRM=""
if [ "${1:-}" = "--confirm" ]; then
    CONFIRM="--confirm"
fi

mkdir -p data/sft_sonnet46

echo "============================================================"
echo "Stage 1: auxiliary corpus (Sonnet 4.6 task generator)"
echo "============================================================"
python -m libs.repairgate.data_construction.auxiliary_corpus \
    --out test_tasks_auxiliary \
    --model claude-sonnet-4-6 \
    ${CONFIRM:+--confirm}

if [ -z "$CONFIRM" ]; then
    echo ""
    echo "Dry run only. Re-run with --confirm to issue API calls."
    echo ""
    echo "After Stage 1 completes, run Stage 2 (pilot rollouts) separately:"
    echo "  cd ../SkillFlow"
    echo "  uv run python iterative_shared_skills_runner.py --config ../RepairGate/configs/pilot_sonnet46.yaml"
    echo "  uv run python family_job_runner.py --config ../RepairGate/configs/vanilla_sonnet46.yaml"
    echo ""
    echo "Then Stages 3-7 via:"
    echo "  python -m libs.repairgate.data_construction.orchestrate \\"
    echo "    --config configs/data_construction_sonnet46.yaml"
    exit 0
fi

echo ""
echo "============================================================"
echo "Stage 2 NOTE: run SkillFlow pilot manually before Stages 3-7"
echo "============================================================"
echo "  cd ../SkillFlow"
echo "  uv run python iterative_shared_skills_runner.py --config ../RepairGate/configs/pilot_sonnet46.yaml"
echo "  uv run python family_job_runner.py --config ../RepairGate/configs/vanilla_sonnet46.yaml"
echo "  cd ../RepairGate"
echo ""

if [ ! -d "jobs/pilot-sonnet46" ]; then
    echo "jobs/pilot-sonnet46 not found; skipping Stages 3-7."
    exit 0
fi

echo "============================================================"
echo "Stages 3-7: cf_table / defect_pairs / gate_items / repair_items / sft_split"
echo "============================================================"
python -m libs.repairgate.data_construction.orchestrate \
    --config configs/data_construction_sonnet46.yaml
