import pytest
import csv
import json
import os

OUTPUT_PATH = "/root/tax_output.csv"
SALARIES_PATH = "/root/salaries.csv"
BRACKETS_PATH = "/root/brackets.json"


def compute_tax(salary, brackets):
    tax = 0.0
    for bracket in brackets:
        low = bracket["min"]
        high = bracket["max"]
        rate = bracket["rate"]
        if salary <= low:
            break
        taxable = (min(salary, high) if high is not None else salary) - low
        tax += taxable * rate
    return round(tax, 2)


@pytest.fixture(scope="module")
def brackets():
    with open(BRACKETS_PATH, "r") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def salaries():
    rows = []
    with open(SALARIES_PATH, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append({"employee_id": row["employee_id"], "salary": float(row["salary"])})
    return rows


@pytest.fixture(scope="module")
def output_rows():
    rows = []
    with open(OUTPUT_PATH, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def test_output_file_exists():
    assert os.path.exists(OUTPUT_PATH), "Output file /root/tax_output.csv does not exist"


def test_header_correct(output_rows):
    # DictReader will have fieldnames from the header
    with open(OUTPUT_PATH, "r") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == ["employee_id", "salary", "tax", "net_salary"], \
            f"Header mismatch: {reader.fieldnames}"


def test_row_count(salaries, output_rows):
    assert len(output_rows) == len(salaries), \
        f"Expected {len(salaries)} data rows, got {len(output_rows)}"


def test_row_order(salaries, output_rows):
    for i, (s, o) in enumerate(zip(salaries, output_rows)):
        assert o["employee_id"] == s["employee_id"], \
            f"Row {i}: employee_id mismatch, expected {s['employee_id']}, got {o['employee_id']}"


def test_salary_values(salaries, output_rows):
    for i, (s, o) in enumerate(zip(salaries, output_rows)):
        expected_salary = f"{s['salary']:.2f}"
        assert o["salary"] == expected_salary, \
            f"Row {i}: salary mismatch, expected {expected_salary}, got {o['salary']}"


def test_tax_calculation_progressive(salaries, output_rows, brackets):
    for i, (s, o) in enumerate(zip(salaries, output_rows)):
        expected_tax = compute_tax(s["salary"], brackets)
        actual_tax = round(float(o["tax"]), 2)
        assert actual_tax == expected_tax, \
            f"Row {i} ({s['employee_id']}): tax mismatch, expected {expected_tax}, got {actual_tax}"


def test_net_salary_calculation(output_rows):
    for i, row in enumerate(output_rows):
        salary = round(float(row["salary"]), 2)
        tax = round(float(row["tax"]), 2)
        net = round(float(row["net_salary"]), 2)
        expected_net = round(salary - tax, 2)
        assert net == expected_net, \
            f"Row {i}: net_salary mismatch, expected {expected_net}, got {net}"


def test_values_rounded_to_two_decimal_places(output_rows):
    import re
    pattern = re.compile(r'^-?\d+\.\d{2}$')
    for i, row in enumerate(output_rows):
        for col in ["salary", "tax", "net_salary"]:
            assert pattern.match(row[col]), \
                f"Row {i}, column '{col}': value '{row[col]}' not formatted to 2 decimal places"


def test_not_flat_tax(salaries, output_rows, brackets):
    """Negative test: ensure agent did NOT use a flat (highest bracket) rate."""
    # Find an employee with salary that spans multiple brackets
    multi_bracket = [(s, o) for s, o in zip(salaries, output_rows) if s["salary"] > brackets[1]["min"]]
    if not multi_bracket:
        pytest.skip("No salary spans multiple brackets")
    s, o = multi_bracket[0]
    salary = s["salary"]
    # Flat tax would use a single rate for the entire salary
    # Find the applicable top bracket
    top_rate = None
    for bracket in brackets:
        if bracket["max"] is None or salary < bracket["max"]:
            top_rate = bracket["rate"]
            break
        top_rate = bracket["rate"]
    flat_tax = round(salary * top_rate, 2)
    correct_tax = compute_tax(salary, brackets)
    actual_tax = round(float(o["tax"]), 2)
    if flat_tax != correct_tax:
        assert actual_tax != flat_tax, \
            f"Agent appears to have used flat tax ({flat_tax}) instead of progressive tax ({correct_tax})"


def test_specific_known_value(output_rows):
    """Check a known employee's tax value by employee_id."""
    # E001 salary=50000.00 with given brackets should yield specific tax
    row = next((r for r in output_rows if r["employee_id"] == "E001"), None)
    if row is None:
        pytest.skip("E001 not found")
    # brackets: 0-10000 @ 10%, 10000-40000 @ 20%, 40000+ @ 30%
    # 10000*0.10 + 30000*0.20 + 10000*0.30 = 1000+6000+3000 = 10000
    expected_tax = 10000.00
    actual_tax = round(float(row["tax"]), 2)
    assert actual_tax == expected_tax, \
        f"E001: expected tax 10000.00, got {actual_tax}"
