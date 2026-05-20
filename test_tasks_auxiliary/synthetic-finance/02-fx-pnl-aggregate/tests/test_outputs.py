import pytest
import csv
import os
import math

OUTPUT_PATH = "/root/output.csv"


def read_output():
    assert os.path.exists(OUTPUT_PATH), f"Output file not found: {OUTPUT_PATH}"
    rows = []
    with open(OUTPUT_PATH, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def test_output_file_exists():
    assert os.path.exists(OUTPUT_PATH)


def test_output_columns():
    rows = read_output()
    assert len(rows) > 0, "Output file is empty"
    expected_cols = {"currency_pair", "total_pnl", "pnl_currency"}
    assert expected_cols == set(rows[0].keys()), f"Columns mismatch: {set(rows[0].keys())}"


def test_sorted_ascending_by_currency_pair():
    rows = read_output()
    pairs = [r["currency_pair"] for r in rows]
    assert pairs == sorted(pairs), f"Rows not sorted: {pairs}"


def test_expected_currency_pairs():
    rows = read_output()
    pairs = {r["currency_pair"] for r in rows}
    assert pairs == {"EUR/USD", "GBP/USD", "USD/JPY"}, f"Unexpected pairs: {pairs}"


def test_pnl_currency_per_pair():
    rows = read_output()
    expected = {
        "EUR/USD": "USD",
        "GBP/USD": "USD",
        "USD/JPY": "JPY",
    }
    for row in rows:
        pair = row["currency_pair"]
        assert row["pnl_currency"] == expected[pair], (
            f"Wrong pnl_currency for {pair}: got {row['pnl_currency']}"
        )


def test_eur_usd_pnl():
    """EUR/USD trades:
    T001: BUY 1000000 @ 1.1000 exit 1.1050 => pnl = 1000000*(1.1050-1.1000)=500.00
    T002: SELL 500000 @ 1.1100 exit 1.1060 => pnl = 500000*(1.1100-1.1060)=200.00
    T003: BUY 2,000,000 @ 1.1020 exit 1.1010 => pnl = 2000000*(1.1010-1.1020)=-200.00
    Total: 500.00 + 200.00 + (-200.00) = 500.00
    """
    rows = read_output()
    row = next(r for r in rows if r["currency_pair"] == "EUR/USD")
    val = float(row["total_pnl"])
    assert math.isclose(val, 500.00, abs_tol=0.01), f"EUR/USD pnl wrong: {val}"


def test_gbp_usd_pnl():
    """GBP/USD trades:
    T004: SELL 750000 @ 1.2500 exit 1.2550 => pnl = 750000*(1.2500-1.2550)=-375.00
    T005: BUY 1,500,000 @ 1.2480 exit 1.2490 => pnl = 1500000*(1.2490-1.2480)=150.00
    Total: -375.00 + 150.00 = -225.00
    """
    rows = read_output()
    row = next(r for r in rows if r["currency_pair"] == "GBP/USD")
    val = float(row["total_pnl"])
    assert math.isclose(val, -225.00, abs_tol=0.01), f"GBP/USD pnl wrong: {val}"


def test_usd_jpy_pnl():
    """USD/JPY trades:
    T006: BUY 500000 @ 110.00 exit 110.50 => pnl = 500000*(110.50-110.00)=250000.00
    T007: SELL 1,000,000 @ 111.00 exit 110.80 => pnl = 1000000*(111.00-110.80)=200000.00
    T008: BUY 200000 @ 110.20 exit 109.90 => pnl = 200000*(109.90-110.20)=-60000.00
    Total: 250000.00 + 200000.00 + (-60000.00) = 390000.00
    """
    rows = read_output()
    row = next(r for r in rows if r["currency_pair"] == "USD/JPY")
    val = float(row["total_pnl"])
    assert math.isclose(val, 390000.00, abs_tol=0.01), f"USD/JPY pnl wrong: {val}"


def test_total_pnl_rounded_to_2dp():
    rows = read_output()
    for row in rows:
        val_str = row["total_pnl"]
        # Must be representable as a float with at most 2 decimal places
        val = float(val_str)
        rounded = round(val, 2)
        assert math.isclose(val, rounded, abs_tol=1e-9), (
            f"total_pnl not rounded to 2dp: {val_str}"
        )


def test_negative_wrong_pnl_rejected():
    """If someone just outputs zeros, tests must fail."""
    rows = read_output()
    pnls = [float(r["total_pnl"]) for r in rows]
    assert not all(p == 0.0 for p in pnls), "All P&Ls are zero — likely wrong output"
    assert not all(p > 0 for p in pnls), "All P&Ls positive — likely formula error (SELL direction ignored)"
