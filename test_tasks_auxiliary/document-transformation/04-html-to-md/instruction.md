# Convert HTML Report to Clean Markdown

You are given an HTML report file at `/root/report.html`. Your task is to convert it to a clean Markdown file at `/root/report.md`.

## Requirements

1. **Headings**: Convert `<h1>`, `<h2>`, `<h3>` tags to the appropriate Markdown heading levels (`#`, `##`, `###`).
2. **Paragraphs**: Convert `<p>` tags to plain text paragraphs separated by blank lines.
3. **Tables**: Convert `<table>` tags to GitHub-Flavored Markdown (GFM) tables:
   - The first `<tr>` row becomes the header row.
   - A separator row of `|---|---|...` is inserted after the header.
   - Subsequent `<tr>` rows become data rows.
   - Cell content from `<th>` and `<td>` should be trimmed of whitespace.
4. **Nested tables**: If a table appears inside a `<td>`, render it inline as a flattened pipe-separated string (e.g., `col1:val1 | col2:val2`) rather than a full nested Markdown table.
5. **Bold/Italic**: Convert `<strong>` / `<b>` to `**text**` and `<em>` / `<i>` to `*text*`.
6. **Lists**: Convert `<ul>/<li>` to `- item` and `<ol>/<li>` to `1. item`, `2. item`, etc.
7. **Ignore** `<html>`, `<head>`, `<body>`, `<style>`, `<script>` wrapper tags.
8. The output file must be saved to `/root/report.md`.

## Input

File: `/root/report.html`

## Output

File: `/root/report.md`

## Acceptance Criteria

- The output file exists at `/root/report.md`.
- All headings are correctly converted.
- All top-level tables are rendered as GFM tables with a header separator line.
- Nested tables inside cells are rendered as flattened inline strings.
- Bold and italic formatting is preserved.
- Lists are correctly converted.
