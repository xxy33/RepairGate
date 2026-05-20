# 12-Month Cashflow Projection with Seasonal Adjustment

## Overview
You are given a CSV file of historical monthly cashflow data. Your task is to produce a 12-month forward projection that applies a seasonal adjustment based on the historical monthly averages.

## Input
File: `/root/historical_cashflow.csv`

The CSV has the following columns:
- `year` (integer, e.g. 2021)
- `month` (integer, 1–12)
- `cashflow` (float, can be negative)

The file contains at least 2 full years of historical data (24+ rows).

## Task
1. Compute the **overall monthly trend**: fit a simple linear regression (least squares) on all historical cashflow values ordered chronologically (index 0, 1, 2, … N-1) to get a slope `m` and intercept `b`.
2. Compute the **seasonal index** for each calendar month (1–12):
   - For each calendar month, compute the average historical cashflow.
   - Divide each calendar month's average by the grand mean of all historical cashflow values.
   - This gives `seasonal_index[month]` for month 1..12.
3. For each of the 12 future months (starting from the month immediately after the last historical month):
   - The base projection at step `N + k` (k = 1..12, where N is the total number of historical rows) is: `projected = (m * (N - 1 + k) + b) * seasonal_index[calendar_month]`
4. Write the results to `/root/cashflow_projection.csv` with columns:
   - `year` (integer)
   - `month` (integer)
   - `projected_cashflow` (float, **rounded to 2 decimal places**)

Rows must be in chronological order (month 1 of projection first).

## Acceptance Criteria
- Output file exists at `/root/cashflow_projection.csv`
- Exactly 12 rows (plus header)
- `year` and `month` values are correct calendar months following the last historical entry
- `projected_cashflow` values match expected values within ±0.05 of the reference calculation
- The CSV must use a comma delimiter with no extra whitespace
