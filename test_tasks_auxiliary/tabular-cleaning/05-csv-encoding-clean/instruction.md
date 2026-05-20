# UTF-8 BOM Handling and Column-Name Normalization

## Task

Write a Python script that reads a CSV file which may have a UTF-8 BOM (byte-order mark) and messy column names, then produces a cleaned CSV.

## Input

`/root/messy_data.csv` — A CSV file that:
- May start with a UTF-8 BOM (`\ufeff`)
- Has column names with leading/trailing whitespace
- Has column names with internal spaces and mixed case
- May have extra blank columns

## Processing Rules

1. **BOM handling**: Strip the UTF-8 BOM if present (use `utf-8-sig` encoding when reading).
2. **Column name normalization** — apply ALL of the following transformations to each column name:
   - Strip leading and trailing whitespace
   - Convert to lowercase
   - Replace all internal whitespace sequences (spaces, tabs) with a single underscore `_`
   - Remove any characters that are not alphanumeric or underscore
3. **Drop empty columns**: After normalization, drop any columns whose name is empty string `""` or consists only of underscores.
4. **Data rows**: Do NOT modify any data cell values — preserve them exactly as-is.
5. **Output**: Write the cleaned CSV to `/root/cleaned_data.csv` using UTF-8 encoding (no BOM), with a Unix newline (`\n`), using the default `csv` module quoting.

## Output Format

- File: `/root/cleaned_data.csv`
- UTF-8 encoded, no BOM
- Comma-separated
- First row: normalized column names
- Subsequent rows: original data values

## Acceptance Criteria

- The BOM is not present in the output file
- All column names are properly normalized
- Empty/underscore-only columns are dropped
- Data values are unchanged
- The output is valid CSV readable by `csv.DictReader`
