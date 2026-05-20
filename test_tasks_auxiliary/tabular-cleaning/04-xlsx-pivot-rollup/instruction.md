# Quarterly Pivot Rollup with Subtotal Rows

## Overview
You are given an Excel workbook at `/root/sales_data.xlsx` that contains a sheet named **`Sales`** with raw transaction records. Some rows in the sheet are **hidden subtotal rows** (they have row height = 0 in the original sheet, but you should read ALL rows). Your job is to:

1. Read the `Sales` sheet from `/root/sales_data.xlsx`, ignoring any pre-existing subtotal rows (rows where the `Region` column value starts with `"SUBTOTAL"` or is empty/NaN).
2. Parse the `Date` column as dates and derive a **`Quarter`** column in the format `YYYY-QN` (e.g., `2023-Q1`).
3. Pivot/group the data by **`Region`** and **`Quarter`**, summing the **`Revenue`** column.
4. For each Region group, append a **subtotal row** where `Quarter = "SUBTOTAL"` and `Revenue` is the sum of all quarters for that region.
5. After all region groups (each followed by their subtotal row), append a **grand total row** where `Region = "GRAND TOTAL"`, `Quarter = "GRAND TOTAL"`, and `Revenue` is the sum of all revenue.
6. Write the result as a CSV to `/root/quarterly_pivot.csv` with columns: `Region`, `Quarter`, `Revenue` (Revenue rounded to 2 decimal places).

## Input File
- `/root/sales_data.xlsx` — Excel workbook, sheet `Sales`, columns: `Date`, `Region`, `Revenue`

## Output File
- `/root/quarterly_pivot.csv`

## Output Format
```
Region,Quarter,Revenue
East,2023-Q1,15000.00
East,2023-Q2,22000.50
East,SUBTOTAL,37000.50
West,2023-Q1,8000.00
West,SUBTOTAL,8000.00
GRAND TOTAL,GRAND TOTAL,45000.50
```

## Acceptance Criteria
- Regions must appear in **alphabetical order**.
- Within each region, quarters must appear in **chronological order** (Q1 before Q2, earlier years before later).
- Subtotal row for each region immediately follows the last quarter row for that region.
- Grand total row is the very last row.
- Revenue values are rounded to exactly 2 decimal places.
- Rows where `Region` starts with `"SUBTOTAL"` or is blank/NaN in the source file must be **excluded** from calculations.
