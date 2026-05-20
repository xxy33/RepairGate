import pytest
import csv
import os
import math

HISTORICAL_PATH = '/root/historical_cashflow.csv'
OUTPUT_PATH = '/root/cashflow_projection.csv'


def load_historical():
    rows = []
    with open(HISTORICAL_PATH, newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append({'year': int(row['year']), 'month': int(row['month']), 'cashflow': float(row['cashflow'])})
    return rows


def linear_regression(values):
    n = len(values)
    x_mean = (n - 1) / 2.0
    y_mean = sum(values) / n
    num = sum((i - x_mean) * (values[i] - y_mean) for i in range(n))
    den = sum((i - x_mean) ** 2 for i in range(n))
    m = num / den
    b = y_mean - m * x_mean
    return m, b


def compute_seasonal_index(rows):
    from collections import defaultdict
    monthly_vals = defaultdict(list)
    for row in rows:
        monthly_vals[row['month']].append(row['cashflow'])
    monthly_avg = {mo: sum(v) / len(v) for mo, v in monthly_vals.items()}
    grand_mean = sum(row['cashflow'] for row in rows) / len(rows)
    seasonal_index = {mo: avg / grand_mean for mo, avg in monthly_avg.items()}
    return seasonal_index


def next_year_month(year, month):
    if month == 12:
        return year + 1, 1
    return year, month + 1


def reference_projection():
    rows = load_historical()
    values = [row['cashflow'] for row in rows]
    n = len(values)
    m, b = linear_regression(values)
    seasonal_index = compute_seasonal_index(rows)
    last_year = rows[-1]['year']
    last_month = rows[-1]['month']
    projections = []
    cur_year, cur_month = next_year_month(last_year, last_month)
    for k in range(1, 13):
        idx = (n - 1 + k)
        base = m * idx + b
        proj = base * seasonal_index[cur_month]
        projections.append({'year': cur_year, 'month': cur_month, 'projected_cashflow': round(proj, 2)})
        cur_year, cur_month = next_year_month(cur_year, cur_month)
    return projections


def load_output():
    rows = []
    with open(OUTPUT_PATH, newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append({'year': int(row['year']), 'month': int(row['month']), 'projected_cashflow': float(row['projected_cashflow'])})
    return rows


def test_output_file_exists():
    assert os.path.exists(OUTPUT_PATH), f'Output file not found at {OUTPUT_PATH}'


def test_output_has_12_rows():
    rows = load_output()
    assert len(rows) == 12, f'Expected 12 rows, got {len(rows)}'


def test_output_columns():
    with open(OUTPUT_PATH, newline='') as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames
    assert 'year' in headers, 'Missing column: year'
    assert 'month' in headers, 'Missing column: month'
    assert 'projected_cashflow' in headers, 'Missing column: projected_cashflow'


def test_year_month_sequence():
    rows = load_output()
    ref = reference_projection()
    for i, (row, ref_row) in enumerate(zip(rows, ref)):
        assert row['year'] == ref_row['year'], f'Row {i}: year mismatch {row["year"]} != {ref_row["year"]}'
        assert row['month'] == ref_row['month'], f'Row {i}: month mismatch {row["month"]} != {ref_row["month"]}'


def test_projected_cashflow_values():
    rows = load_output()
    ref = reference_projection()
    assert len(rows) == len(ref), f'Row count mismatch'
    for i, (row, ref_row) in enumerate(zip(rows, ref)):
        diff = abs(row['projected_cashflow'] - ref_row['projected_cashflow'])
        assert diff <= 0.05, (
            f'Row {i} (year={row["year"]}, month={row["month"]}): '
            f'projected_cashflow {row["projected_cashflow"]} differs from expected '
            f'{ref_row["projected_cashflow"]} by {diff:.4f}'
        )


def test_negative_wrong_row_count():
    """Negative test: ensure we reject a file with wrong number of rows."""
    rows = load_output()
    # This should NOT equal 6 (an obviously wrong count)
    assert len(rows) != 6, 'Output should have 12 rows, not 6'


def test_negative_values_not_all_zero():
    """Negative test: projected values should not all be zero."""
    rows = load_output()
    all_zero = all(row['projected_cashflow'] == 0.0 for row in rows)
    assert not all_zero, 'All projected_cashflow values are zero — this is clearly wrong'


def test_negative_values_not_all_same():
    """Negative test: seasonal adjustment should produce variation."""
    rows = load_output()
    unique_vals = set(row['projected_cashflow'] for row in rows)
    assert len(unique_vals) > 1, 'All projected_cashflow values are identical — seasonal adjustment likely missing'
