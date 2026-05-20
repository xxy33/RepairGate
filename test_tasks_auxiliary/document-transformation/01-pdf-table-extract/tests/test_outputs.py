import pytest
import csv
import os

OUTPUT_PATH = "/root/output_table.csv"

EXPECTED_HEADERS = ["ID", "Name", "Department", "Salary"]

EXPECTED_ROWS = [
    {"ID": "1", "Name": "Alice Johnson", "Department": "Engineering", "Salary": "95000"},
    {"ID": "2", "Name": "Bob Smith", "Department": "Marketing", "Salary": "72000"},
    {"ID": "3", "Name": "Carol White", "Department": "Finance", "Salary": "88000"},
    {"ID": "4", "Name": "David Brown", "Department": "Engineering", "Salary": "102000"},
    {"ID": "5", "Name": "Eva Green", "Department": "HR", "Salary": "65000"},
]


def read_output_csv():
    with open(OUTPUT_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames
    return fieldnames, rows


def test_output_file_exists():
    assert os.path.isfile(OUTPUT_PATH), f"Output file not found: {OUTPUT_PATH}"


def test_header_row():
    fieldnames, _ = read_output_csv()
    assert list(fieldnames) == EXPECTED_HEADERS, (
        f"Headers mismatch. Expected {EXPECTED_HEADERS}, got {list(fieldnames)}"
    )


def test_row_count():
    _, rows = read_output_csv()
    assert len(rows) == 5, f"Expected 5 data rows, got {len(rows)}"


def test_all_employees_present():
    _, rows = read_output_csv()
    # Normalize rows: strip whitespace from values
    normalized = [
        {k: v.strip() for k, v in row.items()} for row in rows
    ]
    for expected in EXPECTED_ROWS:
        assert expected in normalized, (
            f"Expected row not found in CSV: {expected}\nActual rows: {normalized}"
        )


def test_id_column_numeric():
    _, rows = read_output_csv()
    for row in rows:
        id_val = row["ID"].strip()
        assert id_val.isdigit(), f"ID value is not numeric: '{id_val}'"


def test_salary_column_numeric():
    _, rows = read_output_csv()
    for row in rows:
        salary_val = row["Salary"].strip()
        assert salary_val.isdigit(), f"Salary value is not numeric: '{salary_val}'"


def test_negative_wrong_delimiter():
    """Reject output that uses semicolons as delimiter instead of commas."""
    with open(OUTPUT_PATH, encoding="utf-8") as f:
        content = f.read()
    # If someone used semicolons, the first line would not parse correctly as CSV
    first_line = content.splitlines()[0]
    parts = first_line.split(",")
    assert len(parts) >= 4, (
        f"First line does not appear to be comma-delimited with 4+ columns: '{first_line}'"
    )


def test_negative_empty_file():
    """Reject an empty output file."""
    size = os.path.getsize(OUTPUT_PATH)
    assert size > 0, "Output file is empty."


def test_negative_missing_rows():
    """Reject output that has fewer than 5 data rows."""
    _, rows = read_output_csv()
    assert len(rows) >= 5, f"Too few rows: expected at least 5, got {len(rows)}"
