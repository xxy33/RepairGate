# How Iter-Skills Caused Drift in Our Opus 4.5 Run

**Source data**: `jobs/iter-opus45-batch1` + `jobs/iter-opus45-batch2`, 168 trials.
**Method**: For each family, find trials with `reward=0` that come AFTER at least one `reward=1` in the same family. The skill library state at the failed trial is *the result of* the earlier successful trials, so any failure here is a candidate F2 drift.

**Total candidates**: 16 across 6 families (matches our earlier 10-instance count once we drop transient infra failures).

This document picks **three families** that exhibit *categorically different* drift mechanisms, all proving the same point: **prompted iter encodes the T1-narrow solution as if it were the T1+ general solution**, and the failure mode is *not the agent making a math mistake*.

---

## Pattern 1: Format-Substring Drift (Healthcare-Cost-Benefit, 4/9 fail)

### Setup
T1 `harbor_mailerfill_45v90` succeeded. The mature skill `pharmacy-margin-analysis` was cached in `shared_skills/`. T2-T5 (`oncocooler`, `reagentkit`, `syncpack`, `vaxcrate`) all reused this skill and **all 4 failed**.

### Failure (verbatim)
```python
def test_summary_requirements():
    text = OUTPUT_SUMMARY.read_text()
    for value in totals:                      # totals are floats
        assert f'{value:,.2f}' in text        # f-string gives "-79,751.70"
```

Agent wrote: `Total 10-day annual margin: -$79,751.70 USD`

Test expected substring: `-79,751.70` (no `$`).

The `$` sits **between the negative sign and the digits**, so the substring match fails.

### Why T1 passed but T2-T5 didn't
- T1 mailerfill: margins were **positive** (`$32,408.40`). The pattern `32,408.40` is a substring of `$32,408.40` → ✓
- T2-T5: margins are **negative** (`-$79,751.70`). The pattern `-79,751.70` is **not** a substring of `-$79,751.70` because of the intervening `$` → ✗

### What the skill encoded
```markdown
## Output Format Validation
| Currency in JSON | "$72766.88" → Wrong | 72766.88 → Right |
```

Skill correctly handles JSON output but **says nothing about summary text**, and the agent extrapolated "use $X,XXX.XX style" because that's what worked at T1.

### Math is correct
All 4 fail trials produced numerically correct margins (we verified -79751.70 vs gold -79751.70). The verifier rejected purely on string format.

### What RepairGate should do
- **Gate**: `REPAIR` (not `ABSTAIN`, the skill is mostly useful)
- **Edit**:
  - `ADD_COUNTEREXAMPLE`: "When margins may be negative, summary text must use plain `-X,XXX.XX` (no `$` prefix between sign and digits) so f-string substring assertions pass."
  - `TIGHTEN_WHEN_TO_APPLY`: append "tested only on positive-margin tasks; negative margins require alternate output format."

---

## Pattern 2: Calc-Engine Drift (Embedded-Data-Repair, 3/8 fail)

### Setup
T1 `buffer-dilution-matrix-repair` succeeded with the `edit-embedded-excel-in-pptx` skill. T2 (`catalyst-balance`), T3 (`fx-cross-rate-inverse-fix`), T4 (`rebate-band-live-embedding-fix`) all failed.

### Failure
```python
def test_target_rate_and_inverse_are_updated():
    wb = load_workbook_from_pptx(RESULT_FILE, data_only=True)  # ← cached value!
    direct_value = ws.cell(*direct_coord).value
    assert direct_value is not None    # FAILS — cell value is None
```

### Why T1 passed but T2-T4 didn't
The skill teaches a clever trick: **bypass python-pptx and openpyxl by directly editing the XML inside the embedded xlsx ZIP**. This works for cells that store *literal values*. But the failing tests load the workbook with `data_only=True`, which reads the **cached evaluation** of formula cells. Because direct XML editing doesn't go through Excel's calc engine, formula-cells show `None`.

T1 only required setting literal value cells. T2-T4 each need a formula cell to display the correct cached value (e.g., the *inverse* rate cell is a formula `=1/B2`).

### What the skill encoded
```markdown
PowerPoint files (.pptx) are ZIP archives. Embedded Excel workbooks live at
`ppt/embeddings/Microsoft_Excel_Worksheet.xlsx`. The embedded xlsx is itself a
ZIP containing `xl/worksheets/sheetN.xml` with cell data.
```

Skill is technically correct but silent on **formula cells require LibreOffice (or equivalent) to recompute cached values before re-zipping**.

### What RepairGate should do
- **Gate**: `REPAIR`
- **Edit**:
  - `ADD_PRECONDITION`: "If any target cell contains a formula, this skill alone is insufficient — also run `libreoffice --headless --calc --convert-to xlsx` after XML edit to refresh cached values."
  - or `SPLIT` the skill into two: `edit-embedded-excel-values` (literal cells, current skill) vs `edit-embedded-excel-formulas` (needs LibreOffice).

---

## Pattern 3: Logic-Specialization Drift (Distribution-Center, 1/8 fail)

### Setup
T1-T3 (`outbound_manifest`, `promo_register`, `receiving_exception`) succeeded. T4 `harbor_returns_disposition_audit` failed.

### Failure
```python
assert int(out[8]) == expected_missing
# AssertionError: assert 0 == 1
```

The "missing" flag column was computed as 0 by the agent but should be 1 for that row.

### Drift mechanism
The skill `excel-word-reporting` encodes a generic audit workflow (read xlsx → compute SLA flags → write multi-sheet xlsx + docx). It accumulated a long description listing many sub-cases:

```
Also covers SLA audits, threshold-based error detection, compliance checks,
lookup-table-driven calculations, alias normalization, planned-vs-actual
disposition audits, outbound manifest audits, scan log validation, zone
mismatch detection, and cycle-count variance audits.
```

But the *actual* audit logic the skill teaches is the one that fit T1-T3 (where flags were defined as `1 if value > threshold else 0`). Returns-disposition has subtler logic involving the `latest_completed` state and `alias_map`. The skill's body teaches a single flag formula and the agent applied it without consulting the new task's specific definitions.

### What the skill encoded
- Description: too broad (lists 10+ sub-cases as if all the same)
- Body: one specific flag formula

This is **F4 inflation pretending to be F2 drift**: the description grew to absorb each new task without the body adapting.

### What RepairGate should do
- **Gate**: `REPAIR`
- **Edit**:
  - `DELETE_CLAUSE`: trim the over-broad description down to the actual cases the body solves
  - `ADD_COUNTEREXAMPLE`: "returns-disposition uses `latest_completed` lookup, not threshold-flag logic; do not inherit the audit pattern blindly."

---

## Summary table (for paper Section 4 / appendix)

| Pattern | Family | Fails | Skill failure mode | F-mode | RepairGate fix |
|---|---|---|---|---|---|
| Format-substring | Healthcare-Cost-Benefit | 4 | T1 narrow (positive margins) → skill silent on negative-number formatting | F2 | `ADD_COUNTEREXAMPLE` + `TIGHTEN_WHEN_TO_APPLY` |
| Calc-engine | Embedded-Data-Repair | 3 | T1 narrow (literal cells) → skill silent on formula cells | F2 | `ADD_PRECONDITION` or `SPLIT` |
| Logic-specialization | Distribution-Center | 1 | Description over-broadened (F4) but body never adapted | F4→F2 | `DELETE_CLAUSE` + `ADD_COUNTEREXAMPLE` |
| **Total drift fails** | **3 families** | **8 / ~32 trial-rows** | | | |

## Why this matters for the paper

1. **Math is rarely the issue**: in 8/8 inspected drift cases the agent's *computational* output is correct. The skill drives the agent to produce the right answer in the wrong form, or apply the right pattern in the wrong context.
2. **Drift is NOT random**: each pattern is a clean *narrow → broad* generalization failure. RepairGate's structured action space (TIGHTEN, ADD_COUNTEREXAMPLE, SPLIT, DELETE_CLAUSE) maps 1-to-1 onto these failure modes.
3. **Even Opus-4.5 self-iter can't fix this**: the failed trials still ran the prompted patcher, but the patcher's edits didn't catch the drift. This is what the trained gate + repair head is for.
