import pytest
import csv
import math
import os

OUTPUT_PATH = "/root/summary.csv"

def load_summary():
    assert os.path.exists(OUTPUT_PATH), f"Output file not found: {OUTPUT_PATH}"
    rows = []
    with open(OUTPUT_PATH, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows

def test_output_file_exists():
    assert os.path.exists(OUTPUT_PATH)

def test_header_columns():
    with open(OUTPUT_PATH, newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
    assert header == ["column", "count", "mean", "min", "max"], f"Header mismatch: {header}"

def test_correct_number_of_rows():
    rows = load_summary()
    # Input has 4 columns: price, quantity, score, label
    assert len(rows) == 4, f"Expected 4 rows, got {len(rows)}"

def test_column_order():
    rows = load_summary()
    expected_order = ["price", "quantity", "score", "label"]
    actual_order = [r["column"] for r in rows]
    assert actual_order == expected_order, f"Column order mismatch: {actual_order}"

def test_price_column():
    rows = load_summary()
    price = next(r for r in rows if r["column"] == "price")
    assert int(price["count"]) == 5, f"price count wrong: {price['count']}"
    assert math.isclose(float(price["mean"]), 22.0, rel_tol=1e-3), f"price mean wrong: {price['mean']}"
    assert math.isclose(float(price["min"]), 5.5, rel_tol=1e-3), f"price min wrong: {price['min']}"
    assert math.isclose(float(price["max"]), 45.0, rel_tol=1e-3), f"price max wrong: {price['max']}"

def test_quantity_column():
    rows = load_summary()
    qty = next(r for r in rows if r["column"] == "quantity")
    assert int(qty["count"]) == 4, f"quantity count wrong: {qty['count']}"
    assert math.isclose(float(qty["mean"]), 17.5, rel_tol=1e-3), f"quantity mean wrong: {qty['mean']}"
    assert math.isclose(float(qty["min"]), 3.0, rel_tol=1e-3), f"quantity min wrong: {qty['min']}"
    assert math.isclose(float(qty["max"]), 42.0, rel_tol=1e-3), f"quantity max wrong: {qty['max']}"

def test_score_column():
    rows = load_summary()
    score = next(r for r in rows if r["column"] == "score")
    assert int(score["count"]) == 3, f"score count wrong: {score['count']}"
    assert math.isclose(float(score["mean"]), 7.8333, rel_tol=1e-3), f"score mean wrong: {score['mean']}"
    assert math.isclose(float(score["min"]), 6.5, rel_tol=1e-3), f"score min wrong: {score['min']}"
    assert math.isclose(float(score["max"]), 9.0, rel_tol=1e-3), f"score max wrong: {score['max']}"

def test_label_column_all_nan():
    rows = load_summary()
    label = next(r for r in rows if r["column"] == "label")
    assert int(label["count"]) == 0, f"label count should be 0 (all non-numeric), got {label['count']}"

def test_negative_wrong_count():
    """Negative test: count should not be the total row count (7) when NaNs exist."""
    rows = load_summary()
    price = next(r for r in rows if r["column"] == "price")
    # price has 2 NaN values, so count must NOT be 7
    assert int(price["count"]) != 7, "price count should not be total row count (noise values must be NaN)"

def test_negative_wrong_mean():
    """Negative test: mean should not include noise values as zero."""
    rows = load_summary()
    score = next(r for r in rows if r["column"] == "score")
    # If noise treated as 0: mean would be very different
    assert not math.isclose(float(score["mean"]), 0.0, abs_tol=0.1), "mean should not be near zero"
    # Also ensure it's not some wrong large value
    assert float(score["mean"]) < 10.0, "score mean should be less than 10"

def test_rounding():
    """Ensure mean is rounded to at most 4 decimal places."""
    rows = load_summary()
    for row in rows:
        if int(row["count"]) > 0:
            mean_str = row["mean"]
            if "." in mean_str:
                decimals = len(mean_str.split(".")[1])
                assert decimals <= 4, f"Mean {mean_str} has more than 4 decimal places"
