import pytest
import csv
import math
from pathlib import Path

OUTPUT_FILE = Path("/root/bond_yields.csv")
INPUT_FILE = Path("/root/bonds.csv")


def compute_ytm_reference(face_value, coupon_rate, years_to_maturity, price, frequency):
    """Reference YTM computation using bisection."""
    C = face_value * coupon_rate / frequency
    n = int(years_to_maturity * frequency)
    F = face_value

    def pv(y):
        r = y / frequency
        if abs(r) < 1e-12:
            return C * n + F - price
        pv_coupons = C * (1 - (1 + r) ** (-n)) / r
        pv_face = F / (1 + r) ** n
        return pv_coupons + pv_face - price

    # Bisection between -0.5 and 5.0
    lo, hi = -0.4999, 5.0
    if pv(lo) * pv(hi) > 0:
        # Try wider range
        lo, hi = -0.9, 10.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if pv(mid) * pv(lo) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def load_input_bonds():
    bonds = []
    with open(INPUT_FILE, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            bonds.append({
                "bond_id": row["bond_id"],
                "face_value": float(row["face_value"]),
                "coupon_rate": float(row["coupon_rate"]),
                "years_to_maturity": int(row["years_to_maturity"]),
                "price": float(row["price"]),
                "frequency": int(row["frequency"]),
            })
    return bonds


def load_output():
    rows = []
    with open(OUTPUT_FILE, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def test_output_file_exists():
    assert OUTPUT_FILE.exists(), f"Output file not found: {OUTPUT_FILE}"


def test_output_columns():
    rows = load_output()
    assert len(rows) > 0, "Output file is empty"
    expected_cols = {"bond_id", "ytm"}
    actual_cols = set(rows[0].keys())
    assert actual_cols == expected_cols, (
        f"Expected columns {expected_cols}, got {actual_cols}"
    )


def test_row_count():
    input_bonds = load_input_bonds()
    output_rows = load_output()
    assert len(output_rows) == len(input_bonds), (
        f"Expected {len(input_bonds)} rows, got {len(output_rows)}"
    )


def test_bond_id_order_and_values():
    input_bonds = load_input_bonds()
    output_rows = load_output()
    for i, (bond, row) in enumerate(zip(input_bonds, output_rows)):
        assert row["bond_id"] == bond["bond_id"], (
            f"Row {i}: expected bond_id '{bond['bond_id']}', got '{row['bond_id']}'"
        )


def test_ytm_accuracy():
    input_bonds = load_input_bonds()
    output_rows = load_output()
    tolerance = 0.0001  # 1 basis point
    for bond, row in zip(input_bonds, output_rows):
        ref_ytm = compute_ytm_reference(
            bond["face_value"],
            bond["coupon_rate"],
            bond["years_to_maturity"],
            bond["price"],
            bond["frequency"],
        )
        computed_ytm = float(row["ytm"])
        assert abs(computed_ytm - ref_ytm) <= tolerance, (
            f"Bond {bond['bond_id']}: expected YTM ~{ref_ytm:.6f}, "
            f"got {computed_ytm:.6f} (diff={abs(computed_ytm - ref_ytm):.6f})"
        )


def test_ytm_rounded_to_6_decimal_places():
    """Each ytm value should have at most 6 decimal places."""
    output_rows = load_output()
    for row in output_rows:
        val_str = row["ytm"].strip()
        # Parse and re-round to check
        val = float(val_str)
        rounded = round(val, 6)
        assert abs(val - rounded) < 1e-9, (
            f"YTM value '{val_str}' does not appear to be rounded to 6 decimal places"
        )


def test_negative_wrong_ytm():
    """Reject if all YTMs are set to an obviously wrong constant like 0.0."""
    output_rows = load_output()
    ytm_values = [float(r["ytm"]) for r in output_rows]
    all_zero = all(abs(v) < 1e-9 for v in ytm_values)
    assert not all_zero, "All YTM values are zero, which is clearly wrong"
    all_same = len(set(round(v, 4) for v in ytm_values)) == 1
    # It's suspicious if all bonds in our diverse portfolio have identical YTM
    # (unless the portfolio truly has identical bonds, which our sample data does not)
    assert not all_same, (
        "All YTM values are identical, which is suspicious for a diverse portfolio"
    )


def test_negative_ytm_not_just_coupon_rate():
    """Reject naive solution of returning coupon rate as YTM."""
    input_bonds = load_input_bonds()
    output_rows = load_output()
    mistakes = 0
    for bond, row in zip(input_bonds, output_rows):
        computed = float(row["ytm"])
        if abs(computed - bond["coupon_rate"]) < 1e-4:
            ref = compute_ytm_reference(
                bond["face_value"],
                bond["coupon_rate"],
                bond["years_to_maturity"],
                bond["price"],
                bond["frequency"],
            )
            # Only flag if coupon rate is truly wrong (price != face)
            if abs(bond["price"] - bond["face_value"]) > 5:
                mistakes += 1
    assert mistakes == 0, (
        f"{mistakes} bond(s) have YTM equal to coupon_rate despite non-par pricing"
    )
