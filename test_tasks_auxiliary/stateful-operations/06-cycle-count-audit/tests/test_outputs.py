import pytest
import csv
import os
import math

REPORT_PATH = "/root/audit_report.csv"


def load_report():
    with open(REPORT_PATH, newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    return rows


def test_report_exists():
    assert os.path.exists(REPORT_PATH), "audit_report.csv not found"


def test_columns():
    rows = load_report()
    expected_cols = ["sku", "description", "location", "book_qty", "counted_qty",
                     "variance", "variance_pct", "variance_value", "flagged"]
    with open(REPORT_PATH, newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
    assert header == expected_cols, f"Columns mismatch: {header}"


def test_row_count():
    # Only SKUs present in both files: inner join
    # counted has: A001,A002,A003,A004,A005,A006
    # book has:    A001,A002,A003,A004,A005,A007
    # Inner join -> A001,A002,A003,A004,A005 (5 rows)
    rows = load_report()
    assert len(rows) == 5, f"Expected 5 rows, got {len(rows)}"


def test_no_unmatched_skus():
    rows = load_report()
    skus = {r["sku"] for r in rows}
    assert "A006" not in skus, "A006 should not appear (not in book.csv)"
    assert "A007" not in skus, "A007 should not appear (not in counted.csv)"


def test_variance_calculation():
    rows = load_report()
    row_map = {r["sku"]: r for r in rows}

    # A001: counted=100, book=95 -> variance=5
    r = row_map["A001"]
    assert int(r["variance"]) == 5
    assert int(r["book_qty"]) == 95
    assert int(r["counted_qty"]) == 100

    # A002: counted=50, book=55 -> variance=-5
    r = row_map["A002"]
    assert int(r["variance"]) == -5

    # A003: counted=200, book=200 -> variance=0
    r = row_map["A003"]
    assert int(r["variance"]) == 0


def test_variance_pct():
    rows = load_report()
    row_map = {r["sku"]: r for r in rows}

    # A001: variance=5, book=95 -> pct = 5/95*100 = 5.26
    r = row_map["A001"]
    assert r["variance_pct"] != "", "variance_pct should not be null for A001"
    pct = float(r["variance_pct"])
    assert abs(pct - round(5 / 95 * 100, 2)) < 0.01, f"variance_pct for A001 wrong: {pct}"

    # A003: variance=0, book=200 -> pct=0.00
    r = row_map["A003"]
    assert float(r["variance_pct"]) == 0.0

    # A005: book_qty=0 -> variance_pct should be null/empty
    r = row_map["A005"]
    assert r["variance_pct"] == "", f"variance_pct for A005 should be empty, got '{r['variance_pct']}'"


def test_variance_value():
    rows = load_report()
    row_map = {r["sku"]: r for r in rows}

    # A001: variance=5, unit_cost=10.00 -> variance_value=50.00
    r = row_map["A001"]
    assert abs(float(r["variance_value"]) - 50.0) < 0.01

    # A002: variance=-5, unit_cost=25.50 -> variance_value=-127.50
    r = row_map["A002"]
    assert abs(float(r["variance_value"]) - (-127.50)) < 0.01

    # A004: variance=10, unit_cost=3.00 -> variance_value=30.00
    r = row_map["A004"]
    assert abs(float(r["variance_value"]) - 30.0) < 0.01


def test_flagged_logic():
    rows = load_report()
    row_map = {r["sku"]: r for r in rows}

    # A001: variance_pct=5.26 > 5.0 -> flagged=True; variance_value=50.0 not > 50 -> flag due to pct
    r = row_map["A001"]
    assert r["flagged"] == "True", f"A001 should be flagged (pct > 5): {r}"

    # A002: variance_pct=-9.09 abs>5 AND variance_value=-127.50 abs>50 -> flagged
    r = row_map["A002"]
    assert r["flagged"] == "True", f"A002 should be flagged: {r}"

    # A003: variance=0 -> both zero -> not flagged
    r = row_map["A003"]
    assert r["flagged"] == "False", f"A003 should NOT be flagged: {r}"

    # A004: variance_pct=10/90*100=11.11>5 but variance_value=30.0 not>50; pct>5 -> flagged
    r = row_map["A004"]
    assert r["flagged"] == "True", f"A004 should be flagged (pct > 5): {r}"

    # A005: book_qty=0, variance_pct=null, variance_value=3*2.00=6.0 not>50 -> not flagged
    r = row_map["A005"]
    assert r["flagged"] == "False", f"A005 should NOT be flagged: {r}"


def test_sort_order():
    rows = load_report()
    # Sort by abs(variance_value) descending
    # A002: abs(-127.50)=127.50
    # A001: abs(50.00)=50.00
    # A004: abs(30.00)=30.00
    # A005: abs(6.00)=6.00
    # A003: abs(0.00)=0.00
    expected_order = ["A002", "A001", "A004", "A005", "A003"]
    actual_order = [r["sku"] for r in rows]
    assert actual_order == expected_order, f"Sort order wrong: {actual_order}"


def test_negative_wrong_columns():
    """Reject output with wrong/missing columns."""
    rows = load_report()
    for row in rows:
        assert "flagged" in row, "'flagged' column missing"
        assert "variance_value" in row, "'variance_value' column missing"
        assert "variance_pct" in row, "'variance_pct' column missing"
        # Ensure no extra unexpected column like 'abs_variance_value'
        assert "abs_variance_value" not in row, "Unexpected column 'abs_variance_value' found"


def test_negative_flagged_values():
    """Ensure flagged is exactly 'True' or 'False', not 1/0 or yes/no."""
    rows = load_report()
    for row in rows:
        assert row["flagged"] in ("True", "False"), \
            f"flagged must be 'True' or 'False', got '{row['flagged']}' for sku {row['sku']}"
