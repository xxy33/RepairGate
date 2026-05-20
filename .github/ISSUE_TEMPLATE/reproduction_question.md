---
name: Reproduction question
about: You are trying to replicate a specific number from the paper and the results differ
labels: reproduction
---

## Paper reference

**Table / Figure / Section:**
<!-- e.g. "Table 2, row Sonnet-4.5 iter, SkillFlow-Medical column" -->

**Metric and value in the paper:**
<!-- e.g. "pass@1 = 0.74" -->

## Base agent and config

**Base agent (model name):**
<!-- e.g. claude-sonnet-4-5, qwen3-coder-32b, etc. -->

**Config file used:**
<!-- e.g. configs/iter_sonnet45_full.yaml — if you modified it, paste the diff -->

**RepairGate policy version:**
<!-- "teacher (Opus 4.5 prompted)" | "trained checkpoint (which one?)" -->

## What you observe

<!-- Paste aggregate numbers from your run — pass rates, costs, etc. -->

```

```

## What you expected

<!-- The paper number you are trying to match. -->

## Reproduction context

| Field | Value |
|-------|-------|
| RepairGate commit / tag | |
| Python version | |
| OS / GPU (if training) | |
| SkillFlow task suite version | |

## Additional context

<!-- Have you checked data/paper_stats.json for the aggregated numbers we report? -->
<!-- Does jobs/iter-opus45-batch1 or batch2 already contain the run you need? -->
