#!/usr/bin/env bash
# End-to-end dataset construction: extract RepairGate training data from teacher+weak runs.
#
# Usage:
#   bash scripts/build_repair_dataset.sh
#
# Input: jobs/iter-*-opus* (teacher runs) + jobs/iter-*-weak*/ (student runs)
# Output:
#   data/repair_dataset.jsonl       - Structured entries
#   data/cf_table.jsonl             - Counterfactual (skill, task) -> (with, without)
#   data/sft_train.jsonl            - SFT format for repair + gate heads
#   data/sft_val.jsonl              - 10% held out
#   data/dataset_stats.md           - Summary report

set -euo pipefail

cd "$(dirname "$0")/.."

mkdir -p data

# Auto-detect all teacher runs (unique absolute paths)
# Skip directories marked _FAILED_DO_NOT_USE.txt (auth/CLI failures)
TEACHER_RUNS=()
_seen=""
for d in jobs/iter-*opus* jobs/iter-opus45-*/ jobs/iter-weak-sonnet45/; do
    [ -d "$d" ] || continue
    [ -f "$d/_FAILED_DO_NOT_USE.txt" ] && continue
    abs="$(cd "$d" && pwd)"
    case "$_seen" in
        *"|$abs|"*) continue ;;
    esac
    _seen="${_seen}|$abs|"
    TEACHER_RUNS+=("$d")
done

if [ ${#TEACHER_RUNS[@]} -eq 0 ]; then
    echo "No teacher runs found in jobs/. Nothing to do."
    exit 1
fi

echo "=== Found ${#TEACHER_RUNS[@]} teacher run(s) ==="
for r in "${TEACHER_RUNS[@]}"; do echo "  $r"; done
echo ""

# Step 1: extract repair dataset
echo "=== Step 1: extracting repair dataset ==="
PYTHONPATH=. uv run python libs/repairgate/data.py \
    --teacher-runs "${TEACHER_RUNS[@]}" \
    --output data/repair_dataset.jsonl

# Step 2: build CF table
echo ""
echo "=== Step 2: building CF table ==="
PYTHONPATH=. uv run python libs/repairgate/rollout.py \
    --iter-runs "${TEACHER_RUNS[@]}" \
    --output data/cf_table.jsonl

# Step 3: format SFT
echo ""
echo "=== Step 3: formatting SFT data ==="
PYTHONPATH=. uv run python libs/repairgate/prompts.py \
    --dataset data/repair_dataset.jsonl \
    --output data/sft_all.jsonl \
    --heads repair gate

# 10/90 train/val split (use python-based shuffle for cross-platform)
uv run python -c "
import random, json
random.seed(42)
lines = open('data/sft_all.jsonl').readlines()
random.shuffle(lines)
n = len(lines)
val_n = max(1, n // 10)
train_lines = lines[:-val_n]
val_lines = lines[-val_n:]
with open('data/sft_train.jsonl','w') as f: f.writelines(train_lines)
with open('data/sft_val.jsonl','w') as f: f.writelines(val_lines)
print(f'  SFT train: {len(train_lines)} samples')
print(f'  SFT val:   {len(val_lines)} samples')
"

# Step 4: stats report
echo ""
echo "=== Step 4: generating stats ==="
uv run python -c "
import json
from pathlib import Path
from collections import Counter

entries = [json.loads(l) for l in open('data/repair_dataset.jsonl')]
cf = [json.loads(l) for l in open('data/cf_table.jsonl')]

report = []
report.append('# RepairGate Dataset Stats')
report.append('')
report.append(f'- Total repair entries: **{len(entries)}**')
report.append(f'- Total CF records:     **{len(cf)}**')
report.append(f'- SFT samples (2× heads): **{len(entries)*2}**')
report.append('')
report.append('## Family coverage')
fams = Counter(e['family'] for e in entries)
for f, n in sorted(fams.items()):
    report.append(f'- {f}: {n} trials')
report.append('')
report.append('## Gate label distribution')
gates = Counter(e['gate_label'] for e in entries)
for g, n in sorted(gates.items()):
    report.append(f'- {g}: {n} ({100*n/len(entries):.1f}%)')
report.append('')
report.append('## CF delta distribution')
pos = sum(1 for r in cf if r['delta'] > 0)
neg = sum(1 for r in cf if r['delta'] < 0)
zer = sum(1 for r in cf if r['delta'] == 0)
report.append(f'- delta > 0 (skill helped): {pos}')
report.append(f'- delta < 0 (skill hurt):   {neg}  [F2 drift instances]')
report.append(f'- delta = 0 (neutral):      {zer}')
report.append('')
report.append('## Pass rate per family')
from collections import defaultdict
fam_stats = defaultdict(lambda: [0, 0])
for e in entries:
    fam_stats[e['family']][1] += 1
    if e['verifier_passed']:
        fam_stats[e['family']][0] += 1
for f, (p, t) in sorted(fam_stats.items()):
    report.append(f'- {f}: {p}/{t} ({100*p/t:.1f}%)')
overall_p = sum(s[0] for s in fam_stats.values())
overall_t = sum(s[1] for s in fam_stats.values())
report.append('')
report.append(f'**Overall pass rate: {overall_p}/{overall_t} ({100*overall_p/overall_t:.1f}%)**')

with open('data/dataset_stats.md', 'w') as f:
    f.write('\n'.join(report))
print('\n'.join(report))
"

echo ""
echo "=== DONE ==="
echo "Outputs: data/repair_dataset.jsonl, data/cf_table.jsonl, data/sft_{train,val}.jsonl, data/dataset_stats.md"
