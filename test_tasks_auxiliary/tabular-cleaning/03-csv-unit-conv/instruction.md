# Lab-Result Unit Conversion (mg/dL ↔ mmol/L)

## Background
A laboratory exports patient blood-glucose results in a CSV file where the `unit` column is inconsistent: some rows use `mg/dL` and others use `mmol/L`. Your job is to normalise every row to **mmol/L**, recompute whether each result is `in_range` relative to the standardised reference range (3.9 – 7.8 mmol/L inclusive), and write a cleaned CSV.

## Conversion factor
```
1 mmol/L = 18.0182 mg/dL
```
So: `mmol/L = mg/dL / 18.0182`

## Input file
`/root/lab_results.csv`

Columns present:
| Column | Description |
|---|---|
| `patient_id` | String identifier |
| `value` | Numeric measurement |
| `unit` | Either `mg/dL` or `mmol/L` |
| `in_range` | Boolean (`True`/`False`) – may be wrong |

## Task
1. Read `/root/lab_results.csv`.
2. Convert every row so that `value` is expressed in **mmol/L** (rows already in mmol/L are left unchanged; rows in mg/dL are divided by 18.0182).
3. Round the converted `value` to **4 decimal places**.
4. Recompute `in_range` as `True` if `3.9 <= value <= 7.8`, else `False`.
5. Drop the `unit` column (all rows are now mmol/L).
6. Write the result to **`/root/lab_results_clean.csv`** with columns in this order: `patient_id`, `value`, `in_range`.
   - Use default `pandas` CSV output (index=False).
   - Boolean values must be written as `True` or `False` (not 0/1).

## Acceptance criteria
- Output file exists at `/root/lab_results_clean.csv`.
- Exactly the same number of rows as the input (no rows added or dropped).
- `value` column contains correctly converted, rounded floats.
- `in_range` column contains correct boolean strings `True` / `False`.
