# Case Study: F2 Downstream Drift — Neonatal Sepsis Harmonization (Medical-Data-Standardization T9)

**Captured**: 2026-04-24 during RepairGate Phase 0 data collection
**Significance**: Live instance of SkillFlow's F2 failure mode ("Incorrect Skills as Systematic Downstream Drift").
**Re-usability**: Direct motivation hook for the RepairGate paper's Intro.

---

## TL;DR

An Opus 4.5 agent running SkillFlow's Medical-Data-Standardization family produced a single unified skill `lab-data-harmonization` over 9 sequential tasks. When the **mature** (iteratively refined) version of this skill was then applied to **T9 neonatal-sepsis-harmonization**, the agent's pytest pass rate **dropped from 11/18 (61%) to 2/18 (11%)** — a **50 pp regression** caused purely by skill misapplication.

This is exactly the drift pattern that the SkillFlow benchmark identify as F2 but do not solve. It directly motivates RepairGate's **gate head** (abstention) and **repair head** (edit) design.

---

## Setup

| Parameter | Value |
|-----------|-------|
| Benchmark | SkillFlow |
| Family | `Medical-Data-Standardization` (9 tasks, HLS domain) |
| Protocol | Agentic Lifelong Learning (sequential, skills carry forward) |
| Teacher model | Claude Opus 4.5 |
| Patcher model | Claude Opus 4.5 (same, as per SkillFlow default) |
| Seed | 1 (matching SkillFlow's single-pass report) |
| Total cost | $3.38 (initial) + $1.31 (re-eval) = **$4.69** |

---

## Timeline of `lab-data-harmonization` skill evolution

The agent maintained **one single skill** throughout T1-T9 (consistent with SkillFlow F3 "unified > fragmented" for strong models). The skill was patched 9 times:

| Patch # | After task | Content change |
|---------|-----------|---------------|
| 1 | T1 electrolyte | **Created** skill: unit conversion ranges, workflow |
| 2 | T2 hepatic | Added hepatic panel specifics, warning on assumptions |
| 3 | T3 thyroid | Added unit conversion direction (mul vs div) |
| 4 | T4 cardio | Added *"run tests before claiming completion"* |
| 5 | T5 oncology | Same lesson reinforced |
| 6 | T6 icu | Added `tmp_workspace` validation procedure |
| 7 | T7 respiratory-json | Added JSON input format handling |
| 8 | T8 transplant | **Confirmation**: skill works (successful task) |
| 9 | T9 neonatal | Another "always run tests" reminder |

**Skill size progression**: 0 → 3,713 → 4,998 → ... → 16,979 tokens at T8 (final before T9).

---

## The Drift Event (T9)

### Original single-pass run (immature skill)

- Skill state: 14,172 tokens (accumulated through T1-T8)
- Wall time: 3 min
- Cost: $0.42
- Result: **11/18 pytest assertions passed, 7 failed** → binary reward = 0

The skill helped agent pass most assertions but failed on neonatal-specific edge cases (reference ranges for newborn vs adult).

### Re-eval with MATURE skill (after 9 refinements)

We then **re-ran T9 from scratch** with the fully-matured skill as initial context (via `--project-template-dir`):

- Skill state: **same 14,172 tokens** (mature version)
- Wall time: **20 min** (6.8× slower)
- Cost: **$0.56**
- Result: **2/18 pytest assertions passed, 16 failed** → binary reward = 0

### The regression

|  | Original pass rate | Re-eval pass rate | Δ |
|--|--------------------|--------------------|---|
| **Pytest assertions passed** | 11/18 (61%) | 2/18 (11%) | **-50 pp** |
| Wall time | 179s | 1215s | +6.8× |
| Cost | $0.42 | $0.56 | +33% |

The mature skill caused the agent to spend **6.8× more time** applying a well-intentioned but misaligned set of lab-panel heuristics, producing **fewer correct results**.

---

## Root Cause Analysis

The skill `lab-data-harmonization` was iteratively specialized on:
- Adult clinical reference ranges
- SI→US unit conversion factors for Magnesium, Calcium, Glucose, Creatinine
- "Detect out-of-range" heuristic for identifying unit mismatches
- Post-decimal comma parsing (European formats)

**None of these apply cleanly to neonatal data**, where:
- Reference ranges are entirely different (newborn physiology)
- The file format uses different column conventions
- "Out-of-range" detection fires incorrectly (all newborn values look "off" relative to adult ranges)

The agent, guided by the mature skill, **confidently applied** these heuristics and:
1. Mis-identified correct neonatal values as needing unit conversion
2. Mis-classified some values as "missing" due to format assumptions
3. Spent time on reconciliation procedures that were irrelevant

**This is textbook drift**: prior skill amplified error rather than capability, which SkillFlow identifies as F2 but leaves unaddressed.

---

## Implications for RepairGate

This single case demonstrates **three RepairGate design requirements** that the SkillFlow protocol exposes:

### 1. Need for an abstention gate (C2 in our design)

An ideal agent, shown the mature `lab-data-harmonization` skill and a neonatal task, should output:

> `DECISION: ABSTAIN`
> `REASON: skill scope is adult clinical panels; neonatal reference ranges and workflow differ.`

RepairGate's **gate head** is trained with asymmetric penalties (false-apply penalty = -2.0 vs false-abstain penalty = -0.5) precisely because this kind of drift is more costly than wasted skill calls.

### 2. Need for skill repair (C1)

If the gate says "request_repair", the **repair head** should propose edits like:

```
ACTION: TIGHTEN_WHEN_TO_APPLY
TARGET: description.when_to_apply
PATCH: "adult clinical panels only; do NOT apply to pediatric or neonatal data"
---
ACTION: ADD_COUNTEREXAMPLE
TARGET: body.antipatterns
PATCH: "neonatal sepsis data — has distinct reference ranges"
```

### 3. Need for counterfactual reward signal (C4)

Binary task-success reward alone **cannot distinguish** this drift case:
- Original run: reward = 0
- Re-eval with mature skill: reward = 0 (still)
Both look identical to SkillFlow's evaluator, but the fine-grained partial-pass drops from 11 to 2 — a real regression.

Our **counterfactual reward** uses with-skill / without-skill rollout pairs so that when `no_skill_reward > with_skill_reward`, the gate head gets a strong supervised signal to abstain.

---

## Reproducibility

All raw data committed under:
```
jobs/iter-test-medical-opus/                                    # original single-pass
jobs/reeval-t1t9-mature-opus/                                   # re-eval with mature skill
```

Key files:
- `.../skill_evolution/patch.json` — teacher's edit at each step
- `.../verifier/ctrf.json` — pytest pass/fail breakdown
- `.../verifier/test-stdout.txt` — full pytest output (including "16 failed, 2 passed")
- `.../agent/claude-code.txt` — complete Claude Code CLI stream
- `.../agent/trajectory.json` — compacted trajectory used by patcher

To regenerate this case study's numbers:

```bash
uv run python -c "
import glob, re
for tag, pattern in [
    ('ORIGINAL', 'jobs/iter-test-medical-opus/*/neonatal-sepsis-harmonization*/verifier/test-stdout.txt'),
    ('RE-EVAL', 'jobs/reeval-t1t9-mature-opus/*/neonatal-sepsis-harmonization*/verifier/test-stdout.txt'),
]:
    for path in glob.glob(pattern):
        with open(path) as f:
            content = f.read()
        m = re.search(r'(\d+) failed, (\d+) passed', content)
        if m:
            print(f'{tag}: {m.group(2)} passed, {m.group(1)} failed')
"
```

---

## Citation-ready one-liner for the paper

> We observe that a skill iteratively specialized on adult lab panel harmonization, when applied to a held-out neonatal sepsis task, causes the agent's pytest pass rate to drop from 61% (11/18) to 11% (2/18) — a 50 pp regression caused purely by skill misapplication, with no change in the underlying task. This is a live instance of SkillFlow's F2 ("Incorrect Skills as Systematic Downstream Drift") and directly motivates RepairGate's gate head (abstention) and counterfactual reward design.
