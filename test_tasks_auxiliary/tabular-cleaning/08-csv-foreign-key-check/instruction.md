# Cross-file Foreign Key Validation

You are given two CSV files:

- **`/root/orders.csv`** – contains order records with a `customer_id` column
- **`/root/customers.csv`** – contains customer records with an `id` column

Your task is to validate the foreign key relationship: every `customer_id` in `orders.csv` must exist as an `id` in `customers.csv`.

## Steps

1. Read both CSV files.
2. Find all `customer_id` values in `orders.csv` that do **not** appear in the `id` column of `customers.csv`. These are **orphan** order rows.
3. Write the results to **`/root/fk_violations.csv`**.

## Output Format

The output file `/root/fk_violations.csv` must:
- Contain **all columns** from `orders.csv` (unchanged) for the violating rows.
- Be sorted ascending by `order_id` (integer sort).
- Include the header row.
- If there are **no violations**, write only the header row (empty file with header).

## Example

If `orders.csv` has a row with `customer_id=99` but `customers.csv` has no row with `id=99`, that order row must appear in `fk_violations.csv`.

## Acceptance Criteria

- Output file exists at `/root/fk_violations.csv`.
- Contains exactly the violating rows (no false positives, no false negatives).
- Sorted by `order_id` ascending (integer sort).
- Header row matches the header of `orders.csv` exactly.
