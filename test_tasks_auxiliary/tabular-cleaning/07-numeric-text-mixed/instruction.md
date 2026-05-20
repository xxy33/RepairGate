# Numeric/Text Mixed-Column Type Coercion

## Task

You are given a CSV file at `/root/mixed_data.csv` that contains columns where numeric values are sometimes stored as text (quoted strings), sometimes as plain numbers, and sometimes contain non-numeric noise (e.g. `"N/A"`, `"--"`, `""`, `"none"`).

Write a Python script that:

1. Reads `/root/mixed_data.csv`.
2. For **every column**, attempt to coerce the column to a numeric type:
   - Values that can be converted to a number (int or float) should be stored as floats.
   - Values that cannot be converted (including empty strings, `"N/A"`, `"--"`, `"none"`, `"null"`, case-insensitive variants) should become `NaN`.
3. After coercion, compute the following **per-column statistics** (ignoring NaN values):
   - `count`: number of non-NaN values
   - `mean`: arithmetic mean, rounded to 4 decimal places
   - `min`: minimum value, rounded to 4 decimal places
   - `max`: maximum value, rounded to 4 decimal places
4. Write the results to `/root/summary.csv` with columns: `column`, `count`, `mean`, `min`, `max`.
   - One row per original column, in the same column order as the input.
   - `count` should be an integer.
   - `mean`, `min`, `max` should be floats rounded to 4 decimal places.

## Input File

`/root/mixed_data.csv` — see sample data.

## Output File

`/root/summary.csv` — CSV with header `column,count,mean,min,max`.

## Example

For a column `price` containing `["10", "20.5", "N/A", "30"]`, the stats would be:
- count: 3, mean: 20.1667, min: 10.0, max: 30.0

## Acceptance Criteria

- Output file exists at `/root/summary.csv`.
- All columns from the input appear as rows in the output, in order.
- Numeric coercion is correct (text-quoted numbers treated as numbers, noise as NaN).
- Statistics are computed only over non-NaN values.
- Values are rounded to 4 decimal places.
