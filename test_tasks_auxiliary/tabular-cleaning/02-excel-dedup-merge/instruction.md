# Excel Deduplication Across Two Snapshots

You are given an Excel file at `/root/snapshots.xlsx` containing **two sheets**:
- `snapshot_A` — an earlier data snapshot
- `snapshot_B` — a later data snapshot

Both sheets have the same columns: `id`, `name`, `email`, `score`.

Some rows appear in both sheets (duplicates identified by the `id` column). Some rows exist only in one sheet.

## Your Task

Write a Python script that:

1. Reads both sheets from `/root/snapshots.xlsx`.
2. Merges them into a single deduplicated DataFrame.
   - When a row with the same `id` appears in **both** sheets, keep the row from `snapshot_B` (the later snapshot takes precedence).
   - Include all rows that appear in only one sheet.
3. Sort the result by `id` ascending.
4. Write the output to `/root/merged_output.csv` (comma-separated, no index column).

## Output Format

The output CSV must:
- Have a header row: `id,name,email,score`
- Be sorted by `id` ascending (numeric sort)
- Contain exactly one row per unique `id`
- Use `snapshot_B` values for any `id` that exists in both sheets

## Example

If `snapshot_A` has `id=1, name=Alice, email=alice@example.com, score=80` and `snapshot_B` has `id=1, name=Alice, email=alice@new.com, score=95`, the output should use the `snapshot_B` values: `1,Alice,alice@new.com,95`.

## Acceptance Criteria

- Output file exists at `/root/merged_output.csv`
- Correct number of unique rows
- Correct precedence (snapshot_B wins on conflict)
- Correct sort order
