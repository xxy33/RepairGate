# Multi-level Header Flattening

You are given an Excel file at `/root/sales_data.xlsx` that has a **2-row header** structure (rows 1 and 2 form a merged/hierarchical header). Your task is to flatten it into a tidy CSV table.

## File Structure

The Excel file looks like this:

| (row 1) | Region      | Region      | Region      | Region      |
|---------|-------------|-------------|-------------|-------------|
| (row 2) | Name        | North_Sales | South_Sales | East_Sales  |
| (data)  | Alice        | 100         | 200         | 150         |
| ...     | ...         | ...         | ...         | ...         |

Row 1 contains top-level group headers (some cells may be empty due to merging).
Row 2 contains sub-column names.

## Task

Write a Python script that:
1. Reads `/root/sales_data.xlsx` (the first sheet).
2. Flattens the 2-row header by forward-filling empty cells in row 1, then combining row 1 and row 2 values with an underscore separator.
   - If row 1 value equals row 2 value (case-insensitive), use only row 2 value (no duplication).
   - If row 1 is empty/NaN even after forward-fill (i.e., the very first group has no label), use only the row 2 value.
   - Otherwise, combine as `<row1>_<row2>`.
3. Outputs the result as a CSV to `/root/output.csv` with the flattened column names as headers.

## Output Format

- File: `/root/output.csv`
- UTF-8 encoded CSV with a header row of flattened column names.
- Data rows follow immediately after the header.
- No index column.

## Acceptance Criteria

- The output CSV must have exactly the correct flattened column names.
- All data rows must be preserved correctly.
- The file must be valid UTF-8 CSV readable by `pandas.read_csv`.
