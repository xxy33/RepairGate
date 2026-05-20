import pytest
import csv
import os

OUTPUT_FILE = '/root/replenishment.csv'


def load_replenishment():
    assert os.path.exists(OUTPUT_FILE), f"{OUTPUT_FILE} does not exist"
    rows = []
    with open(OUTPUT_FILE, newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def test_output_file_exists():
    assert os.path.exists(OUTPUT_FILE)


def test_header_columns():
    with open(OUTPUT_FILE, newline='') as f:
        reader = csv.reader(f)
        header = next(reader)
    assert header == ['sku', 'avg_weekly_sales', 'on_hand', 'projected', 'replenish_qty'], \
        f"Unexpected header: {header}"


def test_row_count():
    rows = load_replenishment()
    # There are 4 SKUs in the sample data
    assert len(rows) == 4, f"Expected 4 rows, got {len(rows)}"


def test_sorted_by_sku():
    rows = load_replenishment()
    skus = [r['sku'] for r in rows]
    assert skus == sorted(skus), f"Rows not sorted by SKU: {skus}"


def test_sku_A001_replenishment():
    """A001: avg=(120+95+110)/3=108.33, on_hand=200, reorder=150, max=500
       projected=200-108.33=91.67 < 150 => replenish=500-200=300"""
    rows = load_replenishment()
    row = next(r for r in rows if r['sku'] == 'A001')
    assert float(row['avg_weekly_sales']) == pytest.approx(108.33, abs=0.01)
    assert int(row['on_hand']) == 200
    assert float(row['projected']) == pytest.approx(91.67, abs=0.01)
    assert int(row['replenish_qty']) == 300


def test_sku_B002_no_replenishment():
    """B002: avg=(30+25+28)/3=27.67, on_hand=400, reorder=100, max=600
       projected=400-27.67=372.33 >= 100 => replenish=0"""
    rows = load_replenishment()
    row = next(r for r in rows if r['sku'] == 'B002')
    assert float(row['avg_weekly_sales']) == pytest.approx(27.67, abs=0.01)
    assert int(row['on_hand']) == 400
    assert float(row['projected']) == pytest.approx(372.33, abs=0.01)
    assert int(row['replenish_qty']) == 0


def test_sku_C003_replenishment():
    """C003: avg=(200+180+220+190)/4=197.50, on_hand=250, reorder=200, max=800
       projected=250-197.50=52.50 < 200 => replenish=800-250=550"""
    rows = load_replenishment()
    row = next(r for r in rows if r['sku'] == 'C003')
    assert float(row['avg_weekly_sales']) == pytest.approx(197.50, abs=0.01)
    assert int(row['on_hand']) == 250
    assert float(row['projected']) == pytest.approx(52.50, abs=0.01)
    assert int(row['replenish_qty']) == 550


def test_sku_D004_no_replenishment():
    """D004: avg=(50+60)/2=55.00, on_hand=500, reorder=100, max=700
       projected=500-55.00=445.00 >= 100 => replenish=0"""
    rows = load_replenishment()
    row = next(r for r in rows if r['sku'] == 'D004')
    assert float(row['avg_weekly_sales']) == pytest.approx(55.00, abs=0.01)
    assert int(row['on_hand']) == 500
    assert float(row['projected']) == pytest.approx(445.00, abs=0.01)
    assert int(row['replenish_qty']) == 0


def test_replenish_qty_is_integer():
    rows = load_replenishment()
    for row in rows:
        val = row['replenish_qty']
        assert val == str(int(val)), f"replenish_qty '{val}' is not an integer string"


def test_no_negative_replenishment():
    rows = load_replenishment()
    for row in rows:
        assert int(row['replenish_qty']) >= 0, \
            f"Negative replenish_qty for SKU {row['sku']}"


def test_wrong_answer_rejected():
    """Negative test: verify we are not just outputting zeros for replenish_qty"""
    rows = load_replenishment()
    all_zero = all(int(r['replenish_qty']) == 0 for r in rows)
    assert not all_zero, "All replenish_qty are zero — output is trivially wrong"


def test_projected_two_decimal_places():
    rows = load_replenishment()
    for row in rows:
        projected_str = row['projected']
        # Must have at most 2 decimal places
        if '.' in projected_str:
            decimals = projected_str.split('.')[1]
            assert len(decimals) <= 2, \
                f"projected '{projected_str}' has more than 2 decimal places"
