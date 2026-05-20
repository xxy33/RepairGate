# Extract a Structured Table from a PDF Snapshot

## Task

You are given a single-page PDF file at `/root/input_table.pdf`. The PDF contains one table with headers and data rows. Your job is to extract the table data and write it as a CSV file to `/root/output_table.csv`.

## Requirements

1. Parse the PDF at `/root/input_table.pdf`.
2. Extract the table (headers + all data rows) from the PDF.
3. Write the result as a well-formed CSV to `/root/output_table.csv`.
4. The CSV must:
   - Have a header row matching the column names in the PDF table.
   - Contain all data rows found in the table.
   - Use standard comma (`,`) as the delimiter.
   - Be UTF-8 encoded.

## Expected Table Structure

The PDF table has the following columns (in order):
- `ID`
- `Name`
- `Department`
- `Salary`

There are 5 data rows in the table.

## Acceptance Criteria

- `/root/output_table.csv` exists.
- The CSV has exactly 6 lines (1 header + 5 data rows), ignoring trailing newlines.
- The header row is exactly: `ID,Name,Department,Salary`
- All 5 employees appear in the CSV with correct values.
- Numeric values in `ID` and `Salary` columns must match exactly (no extra spaces or formatting).

## Tools Hint

You may use any PDF-parsing library available in Python, such as `pdfplumber`, `PyMuPDF` (fitz), `camelot`, `tabula-py`, or `pypdf`. Install as needed with `pip`.