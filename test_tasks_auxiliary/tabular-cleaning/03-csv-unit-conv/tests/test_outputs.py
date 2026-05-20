import pytest
import pandas as pd
import os

OUTPUT_PATH = "/root/lab_results_clean.csv"
INPUT_PATH = "/root/lab_results.csv"
CONVERSION = 18.0182
LO, HI = 3.9, 7.8


@pytest.fixture(scope="module")
def output_df():
    assert os.path.exists(OUTPUT_PATH), f"{OUTPUT_PATH} does not exist"
    df = pd.read_csv(OUTPUT_PATH)
    return df


@pytest.fixture(scope="module")
def input_df():
    return pd.read_csv(INPUT_PATH)


def test_output_file_exists():
    assert os.path.exists(OUTPUT_PATH)


def test_columns(output_df):
    assert list(output_df.columns) == ["patient_id", "value", "in_range"], \
        f"Unexpected columns: {list(output_df.columns)}"


def test_row_count(input_df, output_df):
    assert len(output_df) == len(input_df), \
        f"Row count mismatch: expected {len(input_df)}, got {len(output_df)}"


def test_values_converted_correctly(input_df, output_df):
    for idx, row in input_df.iterrows():
        expected_val = row["value"] if row["unit"] == "mmol/L" else round(row["value"] / CONVERSION, 4)
        actual_val = output_df.loc[idx, "value"]
        assert abs(actual_val - expected_val) < 1e-3, \
            f"Row {idx}: expected value {expected_val}, got {actual_val}"


def test_in_range_correct(output_df):
    for idx, row in output_df.iterrows():
        val = row["value"]
        expected_in_range = (LO <= val <= HI)
        actual = row["in_range"]
        # Accept both bool and string representations
        if isinstance(actual, str):
            actual_bool = actual.strip().lower() == "true"
        else:
            actual_bool = bool(actual)
        assert actual_bool == expected_in_range, \
            f"Row {idx}: value={val}, expected in_range={expected_in_range}, got {actual}"


def test_in_range_written_as_bool_string(output_df):
    """Values must be True/False strings, not 0/1."""
    raw = pd.read_csv(OUTPUT_PATH, dtype=str)
    for val in raw["in_range"]:
        assert val.strip() in ("True", "False"), \
            f"in_range must be 'True' or 'False', got '{val}'"


def test_value_rounded_to_4_decimal_places(output_df):
    for idx, val in output_df["value"].items():
        rounded = round(val, 4)
        assert abs(rounded - val) < 1e-9, \
            f"Row {idx}: value {val} is not rounded to 4 decimal places"


def test_no_unit_column(output_df):
    assert "unit" not in output_df.columns, "'unit' column should have been dropped"


# --- Negative tests ---

def test_reject_unconverted_mgdl_values(input_df, output_df):
    """Any mg/dL row with value > 20 would be nonsense in mmol/L if not converted."""
    mgdl_rows = input_df[input_df["unit"] == "mg/dL"]
    for idx in mgdl_rows.index:
        out_val = output_df.loc[idx, "value"]
        assert out_val < 20, \
            f"Row {idx}: value {out_val} looks unconverted (still in mg/dL range)"


def test_reject_wrong_in_range_for_boundary_values(output_df):
    """Spot-check: any value outside [3.9, 7.8] must NOT be in_range=True."""
    for idx, row in output_df.iterrows():
        val = row["value"]
        actual = row["in_range"]
        if isinstance(actual, str):
            actual_bool = actual.strip().lower() == "true"
        else:
            actual_bool = bool(actual)
        if val < LO or val > HI:
            assert not actual_bool, \
                f"Row {idx}: value={val} is out of range but in_range=True"
