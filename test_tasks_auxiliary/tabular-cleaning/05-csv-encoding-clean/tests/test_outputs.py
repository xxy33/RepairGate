import pytest
import csv
import os

OUTPUT_PATH = "/root/cleaned_data.csv"


def read_output():
    assert os.path.exists(OUTPUT_PATH), f"Output file not found: {OUTPUT_PATH}"
    with open(OUTPUT_PATH, "rb") as f:
        raw = f.read()
    # No BOM
    assert not raw.startswith(b"\xef\xbb\xbf"), "Output file must not start with UTF-8 BOM"
    with open(OUTPUT_PATH, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames
    return fieldnames, rows


def test_output_file_exists():
    assert os.path.exists(OUTPUT_PATH), "Output file does not exist"


def test_no_bom_in_output():
    with open(OUTPUT_PATH, "rb") as f:
        raw = f.read(3)
    assert raw != b"\xef\xbb\xbf", "Output must not start with BOM bytes"


def test_column_names_normalized():
    fieldnames, rows = read_output()
    assert fieldnames is not None
    expected_cols = {"first_name", "last_name", "email_address", "age", "city"}
    actual_cols = set(fieldnames)
    assert expected_cols == actual_cols, (
        f"Expected columns {expected_cols}, got {actual_cols}"
    )


def test_no_empty_or_underscore_only_columns():
    fieldnames, rows = read_output()
    for col in fieldnames:
        assert col.strip("_") != "", (
            f"Column '{col}' is empty or underscore-only and should be dropped"
        )
        assert col != "", "Empty column name found"


def test_column_names_lowercase():
    fieldnames, rows = read_output()
    for col in fieldnames:
        assert col == col.lower(), f"Column '{col}' is not lowercase"


def test_column_names_no_spaces():
    fieldnames, rows = read_output()
    for col in fieldnames:
        assert " " not in col, f"Column '{col}' contains spaces"
        assert "\t" not in col, f"Column '{col}' contains tabs"


def test_data_values_preserved():
    fieldnames, rows = read_output()
    assert len(rows) == 3, f"Expected 3 data rows, got {len(rows)}"
    # Check first row
    assert rows[0]["first_name"] == "Alice"
    assert rows[0]["last_name"] == "Smith"
    assert rows[0]["email_address"] == "alice@example.com"
    assert rows[0]["age"] == "30"
    assert rows[0]["city"] == "New York"
    # Check second row
    assert rows[1]["first_name"] == "Bob"
    assert rows[1]["last_name"] == "Jones"
    assert rows[1]["email_address"] == "bob@example.com"
    assert rows[1]["age"] == "25"
    assert rows[1]["city"] == "Los Angeles"
    # Check third row
    assert rows[2]["first_name"] == "Carol"
    assert rows[2]["last_name"] == "White"
    assert rows[2]["email_address"] == "carol@example.com"
    assert rows[2]["age"] == "35"
    assert rows[2]["city"] == "Chicago"


def test_correct_number_of_columns():
    fieldnames, rows = read_output()
    assert len(fieldnames) == 5, f"Expected 5 columns, got {len(fieldnames)}: {fieldnames}"


def test_negative_original_messy_names_not_present():
    """Reject output that still has messy original column names."""
    fieldnames, rows = read_output()
    messy_names = [" First Name ", "Last Name ", " Email Address", " AGE ", "City ", ""]
    for messy in messy_names:
        assert messy not in fieldnames, (
            f"Messy column name '{messy}' should not appear in output"
        )


def test_negative_bom_character_not_in_column_names():
    """Column names must not contain BOM character."""
    fieldnames, rows = read_output()
    for col in fieldnames:
        assert "\ufeff" not in col, f"Column '{col}' contains BOM character"


def test_output_is_valid_csv():
    """Output must be parseable as valid CSV."""
    with open(OUTPUT_PATH, "r", encoding="utf-8") as f:
        content = f.read()
    assert len(content) > 0, "Output file is empty"
    # Must have at least header + 3 data rows = 4 lines
    lines = content.strip().split("\n")
    assert len(lines) >= 4, f"Expected at least 4 lines, got {len(lines)}"
