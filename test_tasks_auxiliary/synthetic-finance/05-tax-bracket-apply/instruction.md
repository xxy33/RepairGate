# Apply Tiered Tax Bracket Calculation to a Salary List

## Overview
You are given a CSV file of employee salaries and a JSON file defining tax brackets. Your task is to compute the tax owed and net salary for each employee using a **tiered (progressive)** tax bracket system, then write the results to a CSV file.

## Input Files

### `/root/salaries.csv`
A CSV file with two columns:
- `employee_id` — unique string identifier
- `salary` — gross annual salary (float)

### `/root/brackets.json`
A JSON array of bracket objects, each with:
- `min` — lower bound of the bracket (inclusive)
- `max` — upper bound of the bracket (exclusive); the last bracket uses `null` to mean no upper limit
- `rate` — tax rate as a decimal (e.g., `0.10` for 10%)

Brackets are contiguous and non-overlapping. They cover all salaries from 0 upward.

## Task

For each employee, apply the **tiered/progressive** tax calculation:
- Tax is calculated in layers — only the portion of salary that falls within each bracket is taxed at that bracket's rate.
- Example: If brackets are 0–10000 @ 10%, 10000–40000 @ 20%, 40000+ @ 30%, then a salary of 50000 is taxed as:
  - 10000 × 0.10 = 1000
  - 30000 × 0.20 = 6000
  - 10000 × 0.30 = 3000
  - Total tax = 10000, Net = 40000

Round tax to **2 decimal places**.

## Output File

Write results to `/root/tax_output.csv` with columns (in this order):
```
employee_id,salary,tax,net_salary
```
- `salary` — original value, formatted to 2 decimal places
- `tax` — total tax owed, rounded to 2 decimal places
- `net_salary` — salary minus tax, rounded to 2 decimal places

Rows must appear in the **same order** as in `salaries.csv`.

## Acceptance Criteria
- Output file exists at `/root/tax_output.csv`
- All numeric values are correctly computed using progressive tax logic
- Values are rounded to exactly 2 decimal places
- Header row is present and correct
- Rows are in original input order
