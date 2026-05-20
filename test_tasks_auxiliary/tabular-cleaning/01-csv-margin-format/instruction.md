# Profit-Margin CSV Normalization

## Task

You are given a CSV file at `/root/sales_data.csv` containing sales records with mixed currency formats and raw profit margins. Your job is to clean and normalize this data and write the result to `/root/sales_cleaned.csv`.

## Input File

`/root/sales_data.csv` has the following columns:

| Column | Description | Example raw values |
|--------|-------------|-------------------|
| `product` | Product name (string) | `Widget A` |
| `revenue` | Revenue amount in mixed formats | `$1,200.50`, `USD 800`, `1500.00`, `$-300.25` |
| `cost` | Cost amount in mixed formats | `$900.00`, `USD 600`, `1100`, `350.75` |
| `margin_pct` | Raw margin percentage (may be missing, wrong, or mixed) | `25%`, `-12.5`, `0.30`, `` |

## Processing Rules

1. **Parse `revenue` and `cost`**: Strip currency symbols (`$`, `USD`, commas, spaces) and convert to `float`. Negative values indicated by a leading `-` must be preserved.
2. **Recalculate `margin_pct`**: Ignore the original `margin_pct` column entirely. Compute it fresh as:
   ```
   margin_pct = (revenue - cost) / revenue * 100
   ```
   If `revenue` is `0`, set `margin_pct` to `0.0`.
3. **Format output columns**:
   - `revenue`: formatted as currency string with 2 decimal places and `$` prefix and comma thousands separator, e.g. `$1,200.50`. Negative values: `$-300.25`.
   - `cost`: same currency formatting as `revenue`.
   - `margin_pct`: formatted as a percentage string rounded to **2 decimal places** with `%` suffix, e.g. `25.00%`. Negative margins must show the minus sign, e.g. `-12.50%`.
4. **Sort** the output rows by `margin_pct` descending (highest margin first) based on the numeric value before formatting.
5. Write the cleaned CSV to `/root/sales_cleaned.csv` with columns in this exact order: `product,revenue,cost,margin_pct`.

## Output Format

The output CSV must:
- Have a header row: `product,revenue,cost,margin_pct`
- Have no index column
- Use the formatted strings described above
- Rows sorted by numeric margin descending

## Example

Given input row: `Widget A,$1200.50,$900.00,25%`

Expected output row: `Widget A,$1,200.50,$900.00,25.00%`
