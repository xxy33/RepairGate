import pytest
import csv
import os

OUTPUT_PATH = "/root/sales_cleaned.csv"


def parse_currency(s):
    """Parse a formatted currency string like $1,200.50 back to float."""
    s = s.strip()
    negative = False
    if s.startswith('$-') or s.startswith('-$'):
        negative = True
        s = s.replace('$', '').replace('-', '')
    else:
        s = s.replace('$', '')
    s = s.replace(',', '')
    val = float(s)
    return -val if negative else val


def parse_margin(s):
    """Parse a formatted margin string like 25.00% back to float."""
    return float(s.strip().replace('%', ''))


@pytest.fixture(scope="module")
def rows():
    assert os.path.exists(OUTPUT_PATH), f"Output file not found: {OUTPUT_PATH}"
    with open(OUTPUT_PATH, newline='') as f:
        reader = csv.DictReader(f)
        data = list(reader)
    return data


def test_output_file_exists():
    assert os.path.exists(OUTPUT_PATH)


def test_header_columns(rows):
    expected_cols = ['product', 'revenue', 'cost', 'margin_pct']
    with open(OUTPUT_PATH, newline='') as f:
        reader = csv.reader(f)
        header = next(reader)
    assert header == expected_cols, f"Header mismatch: {header}"


def test_row_count(rows):
    # The sample CSV has 6 data rows
    assert len(rows) == 6, f"Expected 6 rows, got {len(rows)}"


def test_revenue_currency_format(rows):
    for row in rows:
        rev = row['revenue']
        assert rev.startswith('$') or rev.startswith('$-'), \
            f"Revenue should start with '$': {rev}"
        # Should have no 'USD' text
        assert 'USD' not in rev, f"Revenue should not contain 'USD': {rev}"
        # Should have 2 decimal places
        assert '.' in rev
        decimal_part = rev.split('.')[-1]
        assert len(decimal_part) == 2, f"Revenue should have 2 decimal places: {rev}"


def test_cost_currency_format(rows):
    for row in rows:
        cost = row['cost']
        assert cost.startswith('$') or cost.startswith('$-'), \
            f"Cost should start with '$': {cost}"
        assert 'USD' not in cost
        assert '.' in cost
        decimal_part = cost.split('.')[-1]
        assert len(decimal_part) == 2, f"Cost should have 2 decimal places: {cost}"


def test_margin_pct_format(rows):
    for row in rows:
        mp = row['margin_pct']
        assert mp.endswith('%'), f"margin_pct should end with '%': {mp}"
        # Should have exactly 2 decimal places
        num_part = mp.replace('%', '')
        assert '.' in num_part
        decimal_part = num_part.split('.')[-1]
        assert len(decimal_part) == 2, f"margin_pct should have 2 decimal places: {mp}"


def test_margin_calculation_correct(rows):
    for row in rows:
        rev = parse_currency(row['revenue'])
        cost = parse_currency(row['cost'])
        mp = parse_margin(row['margin_pct'])
        if rev == 0.0:
            expected = 0.0
        else:
            expected = (rev - cost) / rev * 100
        assert abs(mp - round(expected, 2)) < 0.01, \
            f"Margin incorrect for {row['product']}: got {mp}, expected {round(expected,2)}"


def test_sorted_by_margin_descending(rows):
    margins = [parse_margin(row['margin_pct']) for row in rows]
    assert margins == sorted(margins, reverse=True), \
        f"Rows not sorted by margin descending: {margins}"


def test_negative_margin_present(rows):
    """At least one row must have a negative margin."""
    margins = [parse_margin(row['margin_pct']) for row in rows]
    assert any(m < 0 for m in margins), "Expected at least one negative margin row"


def test_thousands_separator_for_large_values(rows):
    """Values >= 1000 should use comma thousands separator."""
    for row in rows:
        rev_float = parse_currency(row['revenue'])
        if abs(rev_float) >= 1000:
            assert ',' in row['revenue'], \
                f"Expected comma in large revenue value: {row['revenue']}"


def test_negative_not_wrong_format():
    """Reject a file where margin_pct is stored without '%' suffix (wrong format)."""
    with open(OUTPUT_PATH, newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            mp = row['margin_pct']
            assert mp.endswith('%'), \
                f"Wrong format - margin_pct must end with '%', got: {mp}"


def test_product_names_preserved(rows):
    products = {row['product'] for row in rows}
    expected_products = {
        'Widget A', 'Widget B', 'Gadget X', 'Gadget Y', 'SuperTool', 'MiniPart'
    }
    assert products == expected_products, \
        f"Product names mismatch. Got: {products}"
