import pytest
import pandas as pd
import os

OUTPUT_PATH = "/root/output.csv"


def test_output_file_exists():
    assert os.path.exists(OUTPUT_PATH), f"Output file not found at {OUTPUT_PATH}"


def test_output_is_valid_csv():
    df = pd.read_csv(OUTPUT_PATH)
    assert isinstance(df, pd.DataFrame)
    assert len(df) > 0


def test_column_names_flattened():
    df = pd.read_csv(OUTPUT_PATH)
    cols = list(df.columns)
    # Expected flattened columns based on the sample data:
    # Row1: [NaN, 'Region', NaN, NaN, 'Info', NaN]
    # After ffill row1: [NaN, 'Region', 'Region', 'Region', 'Info', 'Info']
    # Row2: ['Name', 'North_Sales', 'South_Sales', 'East_Sales', 'Product', 'Category']
    # Flattened:
    #   NaN + 'Name'         -> 'Name'          (row1 is NaN)
    #   'Region' + 'North_Sales' -> 'Region_North_Sales'
    #   'Region' + 'South_Sales' -> 'Region_South_Sales'
    #   'Region' + 'East_Sales'  -> 'Region_East_Sales'
    #   'Info' + 'Product'   -> 'Info_Product'
    #   'Info' + 'Category'  -> 'Info_Category'
    expected_cols = [
        "Name",
        "Region_North_Sales",
        "Region_South_Sales",
        "Region_East_Sales",
        "Info_Product",
        "Info_Category",
    ]
    assert cols == expected_cols, f"Expected columns {expected_cols}, got {cols}"


def test_data_rows_count():
    df = pd.read_csv(OUTPUT_PATH)
    # Sample data has 4 data rows
    assert len(df) == 4, f"Expected 4 data rows, got {len(df)}"


def test_data_values():
    df = pd.read_csv(OUTPUT_PATH)
    # Check first row values
    assert df.iloc[0]["Name"] == "Alice"
    assert df.iloc[0]["Region_North_Sales"] == 100
    assert df.iloc[0]["Region_South_Sales"] == 200
    assert df.iloc[0]["Region_East_Sales"] == 150
    assert df.iloc[0]["Info_Product"] == "Widget"
    assert df.iloc[0]["Info_Category"] == "A"


def test_data_values_last_row():
    df = pd.read_csv(OUTPUT_PATH)
    # Check last row values
    assert df.iloc[3]["Name"] == "Dave"
    assert df.iloc[3]["Region_North_Sales"] == 320
    assert df.iloc[3]["Region_East_Sales"] == 410
    assert df.iloc[3]["Info_Category"] == "B"


def test_no_index_column():
    df = pd.read_csv(OUTPUT_PATH)
    # Ensure no unnamed index column
    for col in df.columns:
        assert not col.startswith("Unnamed"), f"Unexpected unnamed column: {col}"


def test_negative_wrong_columns():
    df = pd.read_csv(OUTPUT_PATH)
    # These raw un-flattened names should NOT appear
    bad_names = ["North_Sales", "South_Sales", "East_Sales", "Product", "Category", "Region", "Info"]
    for bad in bad_names:
        assert bad not in df.columns, f"Column '{bad}' should not appear as a standalone column name"
