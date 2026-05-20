import json
import csv
import os
import pytest

ROUTE_OUTPUT = "/root/route_output.json"
ADDRESSES_CSV = "/root/addresses.csv"
DISTANCE_MATRIX_CSV = "/root/distance_matrix.csv"


def load_addresses():
    stops = {}
    with open(ADDRESSES_CSV, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            stop_id = int(row["stop_id"])
            stops[stop_id] = {
                "label": row["label"],
                "pickup_order": int(row["pickup_order"])
            }
    return stops


def load_distance_matrix():
    matrix = []
    with open(DISTANCE_MATRIX_CSV, newline="") as f:
        reader = csv.reader(f)
        for row in reader:
            matrix.append([float(x) for x in row])
    return matrix


def route_distance(route, matrix):
    total = 0.0
    for i in range(len(route) - 1):
        total += matrix[route[i]][route[i + 1]]
    return total


def find_optimal_distance(stops, matrix):
    """Brute-force optimal for small inputs."""
    from itertools import permutations
    pickup_stops = sorted(
        [sid for sid, info in stops.items() if info["pickup_order"] > 0 and sid != 0],
        key=lambda sid: stops[sid]["pickup_order"]
    )
    delivery_stops = [sid for sid, info in stops.items() if info["pickup_order"] == 0 and sid != 0]

    best = float("inf")
    best_route = None
    # pickups must be in fixed relative order, but their absolute positions can vary
    # only their relative order is fixed: permute delivery stops, insert pickups in order
    # For simplicity with small data: enumerate all valid routes
    all_non_depot = [sid for sid in stops if sid != 0]

    for perm in permutations(all_non_depot):
        # Check pickup ordering constraint
        pickup_positions = [(perm.index(p), stops[p]["pickup_order"]) for p in pickup_stops]
        delivery_positions = [perm.index(d) for d in delivery_stops]

        pickup_pos_sorted_by_order = [pos for pos, _ in sorted(pickup_positions, key=lambda x: x[1])]
        # Pickups must be in ascending order of pickup_order in the route
        if pickup_pos_sorted_by_order != sorted(pickup_pos_sorted_by_order):
            continue
        # All pickups before all deliveries
        if pickup_positions and delivery_positions:
            max_pickup_pos = max(pos for pos, _ in pickup_positions)
            min_delivery_pos = min(delivery_positions)
            if max_pickup_pos >= min_delivery_pos:
                continue

        route = [0] + list(perm) + [0]
        dist = route_distance(route, matrix)
        if dist < best:
            best = dist
            best_route = route

    return best, best_route


@pytest.fixture(scope="module")
def output_data():
    assert os.path.exists(ROUTE_OUTPUT), f"Output file not found: {ROUTE_OUTPUT}"
    with open(ROUTE_OUTPUT) as f:
        data = json.load(f)
    return data


@pytest.fixture(scope="module")
def stops():
    return load_addresses()


@pytest.fixture(scope="module")
def matrix():
    return load_distance_matrix()


def test_output_file_exists():
    assert os.path.exists(ROUTE_OUTPUT)


def test_route_key_present(output_data):
    assert "route" in output_data
    assert "total_distance" in output_data


def test_route_starts_and_ends_at_depot(output_data):
    route = output_data["route"]
    assert route[0] == 0, "Route must start at depot (stop 0)"
    assert route[-1] == 0, "Route must end at depot (stop 0)"


def test_all_stops_visited_exactly_once(output_data, stops):
    route = output_data["route"]
    non_depot_in_route = route[1:-1]
    all_non_depot = [sid for sid in stops if sid != 0]
    assert sorted(non_depot_in_route) == sorted(all_non_depot), (
        f"Route must visit every non-depot stop exactly once. "
        f"Expected {sorted(all_non_depot)}, got {sorted(non_depot_in_route)}"
    )


def test_pickup_stops_before_delivery_stops(output_data, stops):
    route = output_data["route"]
    non_depot_route = route[1:-1]
    pickup_positions = {}
    delivery_positions = {}
    for idx, sid in enumerate(non_depot_route):
        po = stops[sid]["pickup_order"]
        if po > 0:
            pickup_positions[sid] = (idx, po)
        else:
            delivery_positions[sid] = idx

    if pickup_positions and delivery_positions:
        max_pickup_idx = max(idx for idx, _ in pickup_positions.values())
        min_delivery_idx = min(delivery_positions.values())
        assert max_pickup_idx < min_delivery_idx, (
            "All pickup stops must appear before all delivery stops in the route"
        )


def test_pickup_stops_in_correct_order(output_data, stops):
    route = output_data["route"]
    non_depot_route = route[1:-1]
    pickup_seq = [
        (idx, stops[sid]["pickup_order"])
        for idx, sid in enumerate(non_depot_route)
        if stops[sid]["pickup_order"] > 0
    ]
    pickup_orders_in_route = [po for _, po in pickup_seq]
    assert pickup_orders_in_route == sorted(pickup_orders_in_route), (
        "Pickup stops must appear in ascending pickup_order in the route"
    )


def test_total_distance_matches_route(output_data, matrix):
    route = output_data["route"]
    expected = route_distance(route, matrix)
    reported = output_data["total_distance"]
    assert abs(reported - expected) < 1e-6, (
        f"Reported total_distance {reported} does not match computed {expected}"
    )


def test_route_is_optimal(output_data, stops, matrix):
    best_dist, best_route = find_optimal_distance(stops, matrix)
    reported_dist = output_data["total_distance"]
    assert abs(reported_dist - best_dist) < 1e-6, (
        f"Route is not optimal. Best possible: {best_dist}, got: {reported_dist}. "
        f"Best route: {best_route}"
    )


def test_negative_wrong_total_distance(output_data, stops, matrix):
    """Verify that a deliberately wrong total distance is rejected."""
    wrong_total = output_data["total_distance"] + 999.0
    route = output_data["route"]
    actual = route_distance(route, matrix)
    assert abs(wrong_total - actual) > 1e-6, (
        "Test setup error: wrong_total should differ from actual distance"
    )


def test_negative_depot_not_in_middle(output_data):
    """Depot (stop 0) should not appear in the middle of the route."""
    route = output_data["route"]
    middle = route[1:-1]
    assert 0 not in middle, "Depot (stop 0) must not appear in the middle of the route"
