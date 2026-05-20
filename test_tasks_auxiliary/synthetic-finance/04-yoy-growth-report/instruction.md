# Year-over-Year Growth Report with Quarterly Drill-Down

## Objective
Read quarterly revenue data from `/root/revenue.xlsx` and produce a year-over-year (YoY) growth report saved as `/root/yoy_growth_report.csv`.

## Input File
`/root/revenue.xlsx` contains a sheet named `Revenue` with the following columns:
- `Year` (integer, e.g. 2021, 2022, 2023)
- `Q1`, `Q2`, `Q3`, `Q4` (float, quarterly revenue values)

## Required Computation
For each year **after the first year** in the dataset, compute:
1. **Annual Total** for each year = Q1 + Q2 + Q3 + Q4
2. **YoY Growth (%)** for the annual total = `(current_year_total - prior_year_total) / prior_year_total * 100`, rounded to 2 decimal places
3. **Quarterly YoY Growth (%)** for each quarter Qn = `(current_Qn - prior_Qn) / prior_Qn * 100`, rounded to 2 decimal places

The **first year** in the dataset has no prior year, so it appears in the output with `YoY_Total_Growth`, `YoY_Q1_Growth`, `YoY_Q2_Growth`, `YoY_Q3_Growth`, `YoY_Q4_Growth` all set to `NaN`.

## Output File
Write `/root/yoy_growth_report.csv` with these **exact** columns in this order:
```
Year,Q1,Q2,Q3,Q4,Annual_Total,YoY_Total_Growth,YoY_Q1_Growth,YoY_Q2_Growth,YoY_Q3_Growth,YoY_Q4_Growth
```
- Rows ordered by `Year` ascending.
- `Annual_Total` should be rounded to 2 decimal places.
- Growth columns for the first year must be empty (NaN → written as empty string by pandas `to_csv`).
- Growth columns for subsequent years must be rounded to 2 decimal places.

## Example
If 2021 Q1=100, Q2=110, Q3=120, Q4=130 (total=460) and 2022 Q1=110, Q2=121, Q3=132, Q4=143 (total=506):
- 2021 row: YoY columns all NaN
- 2022 YoY_Total_Growth = (506-460)/460*100 = 10.0
- 2022 YoY_Q1_Growth = (110-100)/100*100 = 10.0

## Acceptance Criteria
- Output CSV exists at `/root/yoy_growth_report.csv`
- Correct columns in correct order
- Correct values (within 0.01 tolerance for floats)
- First year's growth columns are NaN/empty
