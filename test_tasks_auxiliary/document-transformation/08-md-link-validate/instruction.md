# Validate Internal Markdown Links Across Multiple Files

You are given a directory of Markdown files at `/root/md_docs/`. Your task is to write a Python script that validates all **internal** Markdown links (links that reference other `.md` files within the same directory) and produces a report.

## What counts as an internal link?

Any Markdown link whose target ends with `.md` (optionally with a `#anchor` fragment) and does **not** start with `http://` or `https://`. For example:
- `[text](other.md)` — internal
- `[text](sub/page.md#section)` — internal
- `[text](https://example.com/page.md)` — NOT internal (external URL)
- `[text](#anchor)` — NOT internal (same-page anchor only)

## Task

Write a script `/root/validate_links.py` that:

1. Scans every `.md` file in `/root/md_docs/` (non-recursively, only top-level files).
2. For each file, finds all internal Markdown links using the pattern `[...](target.md)` or `[...](target.md#anchor)`.
3. Checks whether the referenced file (ignoring the `#anchor` part) exists in `/root/md_docs/`.
4. Writes a JSON report to `/root/link_report.json` with the following structure:

```json
{
  "broken": [
    {"source": "filename.md", "target": "missing.md"},
    ...
  ],
  "valid": [
    {"source": "filename.md", "target": "existing.md"},
    ...
  ],
  "summary": {
    "total_links": <int>,
    "broken_count": <int>,
    "valid_count": <int>
  }
}
```

## Requirements

- Entries in `broken` and `valid` arrays must be **sorted** first by `source`, then by `target` (both ascending alphabetically).
- Each `{source, target}` pair should appear **at most once** (deduplicate).
- The `target` value stored must be the raw path as written in the link (e.g., `other.md` or `sub/page.md`), **without** any `#anchor` fragment.
- `summary.total_links` = `broken_count` + `valid_count`.
- The JSON file must use 2-space indentation.

## Input Files

The Markdown files are located at `/root/md_docs/`. See the provided sample files.

## Acceptance Criteria

- `/root/link_report.json` exists and is valid JSON.
- All broken links are correctly identified.
- All valid links are correctly identified.
- Sorting and deduplication are applied.
- Summary counts are correct.
