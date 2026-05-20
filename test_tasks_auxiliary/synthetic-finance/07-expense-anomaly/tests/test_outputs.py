import pytest
import csv
import math
import yaml
from pathlib import Path
from statistics import median
from collections import defaultdict

EXPENSES_PATH = Path('/root/expenses.csv')
POLICY_PATH = Path('/root/policy.yaml')
OUTPUT_PATH = Path('/root/anomalies.csv')

def load_expenses():
    rows = []
    with open(EXPENSES_PATH) as f:
        reader = csv.DictReader(f)
        for row in reader:
            row['amount'] = float(row['amount'])
            row['id'] = int(row['id'])
            rows.append(row)
    return rows

def load_policy():
    with open(POLICY_PATH) as f:
        return yaml.safe_load(f)

def compute_expected_anomalies(expenses, policy):
    categories_policy = policy.get('categories', {})
    HARD_CAP = 10000.0

    # daily totals per employee
    daily_totals = defaultdict(float)
    for e in expenses:
        daily_totals[(e['employee'], e['date'])] += e['amount']

    # daily amounts for median
    daily_amounts = defaultdict(list)
    for e in expenses:
        daily_amounts[e['date']].append(e['amount'])

    anomalies = []
    for e in expenses:
        cat = e['category']
        amount = e['amount']
        date = e['date']
        employee = e['employee']
        reasons = []

        if cat in categories_policy:
            cat_policy = categories_policy[cat]
            max_amount = cat_policy.get('max_amount')
            daily_limit = cat_policy.get('daily_limit')
            ratio_threshold = cat_policy.get('ratio_threshold')

            if max_amount is not None and amount > max_amount:
                reasons.append('max_amount')

            if daily_limit is not None:
                total = daily_totals[(employee, date)]
                if total > daily_limit:
                    reasons.append('daily_limit')

            if ratio_threshold is not None:
                day_amounts = daily_amounts[date]
                if len(day_amounts) > 0:
                    med = median(day_amounts)
                    if med > 0 and amount > ratio_threshold * med:
                        reasons.append('ratio_threshold')
        else:
            if amount > HARD_CAP:
                reasons.append('max_amount')

        if reasons:
            anomalies.append({
                'id': e['id'],
                'employee': employee,
                'category': cat,
                'amount': amount,
                'date': date,
                'reason': ';'.join(reasons)
            })

    anomalies.sort(key=lambda x: x['id'])
    return anomalies

def load_output():
    rows = []
    with open(OUTPUT_PATH) as f:
        reader = csv.DictReader(f)
        for row in reader:
            row['id'] = int(row['id'])
            row['amount'] = float(row['amount'])
            rows.append(row)
    return rows

def test_output_file_exists():
    assert OUTPUT_PATH.exists(), 'anomalies.csv not found'

def test_output_has_correct_columns():
    with open(OUTPUT_PATH) as f:
        reader = csv.DictReader(f)
        assert set(reader.fieldnames) == {'id', 'employee', 'category', 'amount', 'date', 'reason'}

def test_anomalies_correct():
    expenses = load_expenses()
    policy = load_policy()
    expected = compute_expected_anomalies(expenses, policy)
    actual = load_output()

    assert len(actual) == len(expected), f'Expected {len(expected)} anomalies, got {len(actual)}'

    for exp, act in zip(expected, actual):
        assert act['id'] == exp['id'], f'ID mismatch: expected {exp["id"]}, got {act["id"]}'
        assert act['employee'] == exp['employee']
        assert act['category'] == exp['category']
        assert math.isclose(act['amount'], exp['amount'], rel_tol=1e-4)
        assert act['date'] == exp['date']
        assert act['reason'] == exp['reason'], f'Row {act["id"]}: expected reason "{exp["reason"]}", got "{act["reason"]}"'

def test_sorted_by_id():
    actual = load_output()
    ids = [row['id'] for row in actual]
    assert ids == sorted(ids), 'Output not sorted by id'

def test_no_false_positives():
    expenses = load_expenses()
    policy = load_policy()
    expected = compute_expected_anomalies(expenses, policy)
    actual = load_output()
    expected_ids = {e['id'] for e in expected}
    actual_ids = {a['id'] for a in actual}
    false_positives = actual_ids - expected_ids
    assert not false_positives, f'False positive IDs: {false_positives}'

def test_no_false_negatives():
    expenses = load_expenses()
    policy = load_policy()
    expected = compute_expected_anomalies(expenses, policy)
    actual = load_output()
    expected_ids = {e['id'] for e in expected}
    actual_ids = {a['id'] for a in actual}
    missed = expected_ids - actual_ids
    assert not missed, f'Missed anomaly IDs: {missed}'

def test_multi_reason_edge_case():
    """At least one row should have multiple reasons (tests edge case handling)"""
    actual = load_output()
    multi = [r for r in actual if ';' in r['reason']]
    assert len(multi) >= 1, 'Expected at least one row with multiple reasons'

def test_negative_non_anomalous_absent():
    """Expense id=1 (small normal amount) should NOT appear in anomalies"""
    actual = load_output()
    ids = [r['id'] for r in actual]
    assert 1 not in ids, 'Expense id=1 should not be flagged'
