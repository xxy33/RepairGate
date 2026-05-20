# Merge Mail-Merge Fields from CSV into a DOCX Template

## Task

Write a Python script at `/root/merge_fields.py` that reads a DOCX template file and a CSV file, then produces one merged DOCX file per CSV row.

## Input Files

- **Template**: `/root/template.docx`  
  A DOCX file containing mail-merge placeholders in the format `{{FIELD_NAME}}` (double curly braces). The template may contain multiple paragraphs and tables.

- **CSV**: `/root/names.csv`  
  A CSV file whose header row defines the field names that match placeholders in the template.

## Behavior Requirements

1. For each row in `names.csv` (excluding the header), produce a merged DOCX file named `merged_<N>.docx` (where `<N>` is the 1-based row index) in the directory `/root/output/`.
2. Replace every occurrence of `{{FIELD_NAME}}` in the document text with the corresponding CSV column value for that row.
3. **Edge case – missing CSV value**: If a CSV cell is empty or missing for a placeholder, replace the placeholder with an empty string `""`.
4. **Edge case – unknown placeholder**: If the template contains a placeholder `{{XYZ}}` but `XYZ` is not a column in the CSV, leave the placeholder **unchanged** (do not replace it).
5. **Edge case – special characters**: Values may contain characters like `&`, `<`, `>`, `"`, `'`. These must appear correctly in the output DOCX text (not HTML-escaped).
6. Preserve all formatting (bold, italic, font size, etc.) that exists in the template as much as possible. Simple text substitution within runs is acceptable.
7. Create the `/root/output/` directory if it does not exist.

## Output

After running `python /root/merge_fields.py`, the following files must exist:

- `/root/output/merged_1.docx`
- `/root/output/merged_2.docx`
- `/root/output/merged_3.docx`

Each file must be a valid DOCX file with all resolvable placeholders replaced by the corresponding CSV values.

## Acceptance Criteria

- All three output files exist and are valid DOCX documents.
- `merged_1.docx` contains "Alice Smith" and "alice@example.com" in its text.
- `merged_2.docx` contains "Bob & Carol" (with literal ampersand) and "bob@test.org".
- `merged_3.docx` contains "Dave \"The Man\" Jones" (with literal quotes) and "dave@sample.net".
- The placeholder `{{UNKNOWN}}` (present in the template but absent from the CSV) remains unchanged in all output files.
- Empty fields are replaced with empty strings (no placeholder visible).

## Dependencies

Install with: `pip install python-docx`
