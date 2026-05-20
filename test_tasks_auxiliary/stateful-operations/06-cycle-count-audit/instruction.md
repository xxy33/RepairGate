# Cycle-Count Variance Audit with Threshold Flagging

## Overview
You are given two CSV files representing a warehouse cycle-count audit:

- `/root/counted.csv` — physical counts performed by warehouse staff
- `/root/book.csv` — book (system) quantities on record

Your task is to join the two files on `sku`, compute the variance for each SKU, flag items that exceed a threshold, and write a summary report.

## Input Files

### `/root/counted.csv`
Columns: `sku`, `location`, `counted_qty`

### `/root/book.csv`
Columns: `sku`, `description`, `book_qty`, `unit_cost`

## Processing Rules

1. **Join** the two files on `sku` (inner join — only SKUs present in both files).
2. **Compute** the following derived columns:
   - `variance` = `counted_qty` - `book_qty`
   - `variance_pct` = `variance / book_qty * 100`, rounded to **2 decimal places**. If `book_qty` is 0, set `variance_pct` to `null`.
   - `variance_value` = `variance * unit_cost`, rounded to **2 decimal places**.
   - `flagged` = `True` if `abs(variance_pct) > 5.0` OR `abs(variance_value) > 50.0`, otherwise `False`. If `variance_pct` is `null`, use only the `variance_value` condition.
3. **Sort** the output by `abs(variance_value)` descending, then by `sku` ascending as a tiebreaker.
4. **Write** the result to `/root/audit_report.csv` with columns in exactly this order:
   `sku`, `description`, `location`, `book_qty`, `counted_qty`, `variance`, `variance_pct`, `variance_value`, `flagged`

## Output Format
- CSV file at `/root/audit_report.csv`
- Header row with column names as listed above
- `flagged` column must be written as `True` or `False` (Python boolean string)
- `variance_pct` must be written as a number (2 decimal places) or empty string for null
- `variance_value` must be a number rounded to 2 decimal places
- All numeric columns must contain numbers (no extra quotes)

## Acceptance Criteria
- Correct join (only matched SKUs)
- Correct variance calculations
- Correct flagging logic
- Correct sort order
- Output file exists at the specified path with exact column names
