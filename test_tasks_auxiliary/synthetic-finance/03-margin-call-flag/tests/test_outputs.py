import pytest
import csv
import os

OUTPUT_PATH = "/root/margin_flags.csv"


def load_output():
    assert os.path.exists(OUTPUT_PATH), f"Output file not found: {OUTPUT_PATH}"
    with open(OUTPUT_PATH, newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    return rows


def test_output_file_exists():
    assert os.path.exists(OUTPUT_PATH)


def test_header_columns():
    rows = load_output()
    # DictReader picks up fieldnames from header
    with open(OUTPUT_PATH, newline="") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
    expected = ["account_id", "position_value", "loan_amount", "equity", "margin_call"]
    assert fields == expected, f"Expected columns {expected}, got {fields}"


def test_row_count():
    rows = load_output()
    # 5 unique accounts in sample data
    assert len(rows) == 5, f"Expected 5 rows, got {len(rows)}"


def test_sorted_by_account_id():
    rows = load_output()
    ids = [r["account_id"] for r in rows]
    assert ids == sorted(ids), "Rows are not sorted by account_id"


def test_margin_call_values_are_strings():
    rows = load_output()
    for r in rows:
        assert r["margin_call"] in ("True", "False"), (
            f"margin_call must be 'True' or 'False', got '{r['margin_call']}'"
        )


def test_no_binary_margin_call():
    """Negative test: reject 0/1 encoding for margin_call."""
    rows = load_output()
    for r in rows:
        assert r["margin_call"] not in ("0", "1"), (
            "margin_call must not use 0/1 encoding"
        )


def test_account_A001_values():
    """A001: AAPL 200 shares, purchase=150, margin=0.5; current=120
       + GOOG 50 shares, purchase=2800, margin=0.6; current=2500
       AAPL: pv=24000, loan=15000, eq=9000
       GOOG: pv=125000, loan=84000, eq=41000
       Total: pv=149000, loan=99000, eq=50000
       eq/pv=50000/149000=0.3356 -> False
    """
    rows = load_output()
    row = next(r for r in rows if r["account_id"] == "A001")
    assert float(row["position_value"]) == pytest.approx(149000.0, abs=0.01)
    assert float(row["loan_amount"]) == pytest.approx(99000.0, abs=0.01)
    assert float(row["equity"]) == pytest.approx(50000.0, abs=0.01)
    assert row["margin_call"] == "False"


def test_account_A002_margin_call_true():
    """A002: TSLA 100 shares, purchase=900, margin=0.8; current=600
       pv=60000, loan=72000, eq=-12000
       eq/pv = -12000/60000 = -0.2 < 0.25 -> True
    """
    rows = load_output()
    row = next(r for r in rows if r["account_id"] == "A002")
    assert float(row["position_value"]) == pytest.approx(60000.0, abs=0.01)
    assert float(row["loan_amount"]) == pytest.approx(72000.0, abs=0.01)
    assert float(row["equity"]) == pytest.approx(-12000.0, abs=0.01)
    assert row["margin_call"] == "True"


def test_account_A003_values():
    """A003: MSFT 300 shares, purchase=250, margin=0.3; current=280
       pv=84000, loan=22500, eq=61500
       eq/pv=61500/84000=0.7321 -> False
    """
    rows = load_output()
    row = next(r for r in rows if r["account_id"] == "A003")
    assert float(row["position_value"]) == pytest.approx(84000.0, abs=0.01)
    assert float(row["loan_amount"]) == pytest.approx(22500.0, abs=0.01)
    assert float(row["equity"]) == pytest.approx(61500.0, abs=0.01)
    assert row["margin_call"] == "False"


def test_account_A004_margin_call_true():
    """A004: NFLX 50 shares, purchase=500, margin=0.9; current=350
       + AMZN 10 shares, purchase=3200, margin=0.85; current=2800
       NFLX: pv=17500, loan=22500, eq=-5000
       AMZN: pv=28000, loan=27200, eq=800
       Total: pv=45500, loan=49700, eq=-4200
       eq/pv=-4200/45500=-0.0923 < 0.25 -> True
    """
    rows = load_output()
    row = next(r for r in rows if r["account_id"] == "A004")
    assert float(row["position_value"]) == pytest.approx(45500.0, abs=0.01)
    assert float(row["loan_amount"]) == pytest.approx(49700.0, abs=0.01)
    assert float(row["equity"]) == pytest.approx(-4200.0, abs=0.01)
    assert row["margin_call"] == "True"


def test_account_A005_values():
    """A005: AAPL 150 shares, purchase=130, margin=0.2; current=120
       pv=18000, loan=3900, eq=14100
       eq/pv=14100/18000=0.7833 -> False
    """
    rows = load_output()
    row = next(r for r in rows if r["account_id"] == "A005")
    assert float(row["position_value"]) == pytest.approx(18000.0, abs=0.01)
    assert float(row["loan_amount"]) == pytest.approx(3900.0, abs=0.01)
    assert float(row["equity"]) == pytest.approx(14100.0, abs=0.01)
    assert row["margin_call"] == "False"


def test_numeric_columns_are_floats():
    rows = load_output()
    for r in rows:
        for col in ["position_value", "loan_amount", "equity"]:
            try:
                float(r[col])
            except ValueError:
                pytest.fail(f"Column {col} is not numeric for account {r['account_id']}")


def test_rounded_to_two_decimals():
    rows = load_output()
    for r in rows:
        for col in ["position_value", "loan_amount", "equity"]:
            val = r[col]
            # Check at most 2 decimal places
            if "." in val:
                decimals = len(val.split(".")[1])
                assert decimals <= 2, (
                    f"{col} for {r['account_id']} has more than 2 decimal places: {val}"
                )
