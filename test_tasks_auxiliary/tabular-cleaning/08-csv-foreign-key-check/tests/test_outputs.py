import pytest
import csv
import os

VIOLATIONS_PATH = "/root/fk_violations.csv"
ORDERS_PATH = "/root/orders.csv"
CUSTOMERS_PATH = "/root/customers.csv"


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader), reader.fieldnames


def test_output_file_exists():
    assert os.path.isfile(VIOLATIONS_PATH), "fk_violations.csv does not exist"


def test_header_matches_orders():
    with open(ORDERS_PATH, newline="", encoding="utf-8") as f:
        orders_header = f.readline().strip()
    with open(VIOLATIONS_PATH, newline="", encoding="utf-8") as f:
        violations_header = f.readline().strip()
    assert orders_header == violations_header, (
        f"Header mismatch: expected '{orders_header}', got '{violations_header}'"
    )


def test_correct_violations():
    orders_rows, _ = read_csv(ORDERS_PATH)
    customers_rows, _ = read_csv(CUSTOMERS_PATH)

    valid_customer_ids = {row["id"].strip() for row in customers_rows}
    expected_violations = [
        row for row in orders_rows
        if row["customer_id"].strip() not in valid_customer_ids
    ]
    expected_order_ids = sorted(
        {row["order_id"] for row in expected_violations},
        key=lambda x: int(x)
    )

    violations_rows, _ = read_csv(VIOLATIONS_PATH)
    actual_order_ids = [row["order_id"] for row in violations_rows]

    assert len(violations_rows) == len(expected_violations), (
        f"Expected {len(expected_violations)} violations, got {len(violations_rows)}"
    )

    for row in violations_rows:
        assert row["customer_id"].strip() not in valid_customer_ids, (
            f"False positive: order_id={row['order_id']} with customer_id={row['customer_id']} is actually valid"
        )


def test_sorted_by_order_id():
    violations_rows, _ = read_csv(VIOLATIONS_PATH)
    order_ids = [int(row["order_id"]) for row in violations_rows]
    assert order_ids == sorted(order_ids), (
        f"Violations are not sorted by order_id ascending: {order_ids}"
    )


def test_no_false_positives():
    orders_rows, _ = read_csv(ORDERS_PATH)
    customers_rows, _ = read_csv(CUSTOMERS_PATH)
    violations_rows, _ = read_csv(VIOLATIONS_PATH)

    valid_customer_ids = {row["id"].strip() for row in customers_rows}
    for row in violations_rows:
        cid = row["customer_id"].strip()
        assert cid not in valid_customer_ids, (
            f"False positive: customer_id={cid} is valid but appears in violations"
        )


def test_no_false_negatives():
    orders_rows, _ = read_csv(ORDERS_PATH)
    customers_rows, _ = read_csv(CUSTOMERS_PATH)
    violations_rows, _ = read_csv(VIOLATIONS_PATH)

    valid_customer_ids = {row["id"].strip() for row in customers_rows}
    expected_order_ids = sorted(
        [row["order_id"] for row in orders_rows if row["customer_id"].strip() not in valid_customer_ids],
        key=int
    )
    actual_order_ids = sorted(
        [row["order_id"] for row in violations_rows],
        key=int
    )
    assert expected_order_ids == actual_order_ids, (
        f"Missing violations. Expected order_ids={expected_order_ids}, got={actual_order_ids}"
    )


def test_negative_valid_orders_not_included():
    """Valid orders (whose customer_id exists) must NOT appear in violations."""
    customers_rows, _ = read_csv(CUSTOMERS_PATH)
    violations_rows, _ = read_csv(VIOLATIONS_PATH)

    valid_customer_ids = {row["id"].strip() for row in customers_rows}
    for row in violations_rows:
        cid = row["customer_id"].strip()
        assert cid not in valid_customer_ids, (
            f"Order {row['order_id']} with valid customer_id={cid} should not be in violations"
        )
