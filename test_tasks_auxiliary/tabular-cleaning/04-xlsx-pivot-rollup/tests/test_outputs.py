import pytest
import pandas as pd
import os

OUTPUT_PATH = "/root/quarterly_pivot.csv"

@pytest.fixture(scope="module")
def df():
    assert os.path.exists(OUTPUT_PATH), f"Output file not found: {OUTPUT_PATH}"
    return pd.read_csv(OUTPUT_PATH, dtype={"Region": str, "Quarter": str, "Revenue": float})

def test_output_file_exists():
    assert os.path.exists(OUTPUT_PATH)

def test_columns(df):
    assert list(df.columns) == ["Region", "Quarter", "Revenue"], f"Columns mismatch: {list(df.columns)}"

def test_grand_total_row_last(df):
    last = df.iloc[-1]
    assert last["Region"] == "GRAND TOTAL"
    assert last["Quarter"] == "GRAND TOTAL"

def test_grand_total_value(df):
    last = df.iloc[-1]
    # Sum of all non-subtotal, non-grand-total Revenue rows
    data_rows = df[~df["Quarter"].isin(["SUBTOTAL", "GRAND TOTAL"])]
    expected = round(data_rows["Revenue"].sum(), 2)
    assert abs(last["Revenue"] - expected) < 0.01, f"Grand total {last['Revenue']} != {expected}"

def test_subtotal_rows_present(df):
    subtotals = df[df["Quarter"] == "SUBTOTAL"]
    assert len(subtotals) > 0, "No subtotal rows found"

def test_subtotal_values_correct(df):
    data_rows = df[~df["Quarter"].isin(["SUBTOTAL", "GRAND TOTAL"])]
    subtotal_rows = df[df["Quarter"] == "SUBTOTAL"]
    for _, sub_row in subtotal_rows.iterrows():
        region = sub_row["Region"]
        region_data = data_rows[data_rows["Region"] == region]
        expected = round(region_data["Revenue"].sum(), 2)
        actual = round(sub_row["Revenue"], 2)
        assert abs(actual - expected) < 0.01, f"Subtotal for {region}: {actual} != {expected}"

def test_regions_alphabetical(df):
    # Extract the order of regions (excluding GRAND TOTAL)
    data_rows = df[df["Region"] != "GRAND TOTAL"]
    regions_in_order = list(dict.fromkeys(data_rows["Region"].tolist()))  # preserve first occurrence order, dedup
    regions_only = [r for r in regions_in_order if r != "GRAND TOTAL"]
    # Remove SUBTOTAL label rows - they share region name with data
    unique_regions = list(dict.fromkeys(regions_only))
    assert unique_regions == sorted(unique_regions), f"Regions not in alphabetical order: {unique_regions}"

def test_quarters_chronological(df):
    data_rows = df[~df["Quarter"].isin(["SUBTOTAL", "GRAND TOTAL"])]
    for region, group in data_rows.groupby("Region", sort=False):
        quarters = list(group["Quarter"])
        assert quarters == sorted(quarters), f"Quarters for {region} not in order: {quarters}"

def test_subtotal_immediately_follows_last_quarter(df):
    rows = df.reset_index(drop=True)
    for i, row in rows.iterrows():
        if row["Quarter"] == "SUBTOTAL":
            # Previous row should be a quarter row for the same region
            assert i > 0, "SUBTOTAL cannot be first row"
            prev = rows.iloc[i - 1]
            assert prev["Region"] == row["Region"], \
                f"SUBTOTAL for {row['Region']} does not immediately follow its data rows"
            assert prev["Quarter"] not in ["SUBTOTAL", "GRAND TOTAL"]

def test_revenue_rounded_to_2dp(df):
    for _, row in df.iterrows():
        val = row["Revenue"]
        assert round(val, 2) == val or abs(round(val, 2) - val) < 1e-9, \
            f"Revenue {val} not rounded to 2 decimal places"

def test_no_hidden_subtotal_rows_in_data(df):
    # Ensure no row has Region starting with 'SUBTOTAL' (other than the Quarter=SUBTOTAL rows)
    problem = df[(df["Region"].str.startswith("SUBTOTAL", na=False)) & (df["Quarter"] != "SUBTOTAL")]
    assert len(problem) == 0, f"Found raw SUBTOTAL region rows in output: {problem}"

def test_negative_wrong_column_order():
    """Reject a file with wrong column order."""
    df = pd.read_csv(OUTPUT_PATH)
    # Columns must be exactly Region, Quarter, Revenue
    assert df.columns[0] == "Region"
    assert df.columns[1] == "Quarter"
    assert df.columns[2] == "Revenue"
    assert len(df.columns) == 3

def test_negative_grand_total_not_first(df):
    """Grand total must not appear as the first row."""
    first = df.iloc[0]
    assert not (first["Region"] == "GRAND TOTAL"), "Grand total should not be the first row"

def test_expected_regions_present(df):
    """Check the specific regions from sample data appear."""
    data_rows = df[~df["Region"].isin(["GRAND TOTAL"])]
    subtotals = df[df["Quarter"] == "SUBTOTAL"]
    regions_with_subtotals = set(subtotals["Region"].tolist())
    # All regions in data rows should have subtotals
    data_only = df[~df["Quarter"].isin(["SUBTOTAL", "GRAND TOTAL"]) & (df["Region"] != "GRAND TOTAL")]
    all_regions = set(data_only["Region"].tolist())
    assert all_regions == regions_with_subtotals, \
        f"Regions missing subtotals: {all_regions - regions_with_subtotals}"

def test_specific_values(df):
    """Spot-check specific expected values from the sample data."""
    # East Q1 2023
    east_q1 = df[(df["Region"] == "East") & (df["Quarter"] == "2023-Q1")]
    assert len(east_q1) == 1, "Expected one row for East 2023-Q1"
    assert abs(east_q1.iloc[0]["Revenue"] - 15000.00) < 0.01

    # West subtotal
    west_sub = df[(df["Region"] == "West") & (df["Quarter"] == "SUBTOTAL")]
    assert len(west_sub) == 1
    assert abs(west_sub.iloc[0]["Revenue"] - 18500.75) < 0.01
