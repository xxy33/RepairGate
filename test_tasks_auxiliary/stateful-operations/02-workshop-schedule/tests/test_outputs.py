import pytest
import csv
import os
from collections import defaultdict

SCHEDULE_PATH = "/root/schedule.csv"
JOBS_PATH = "/root/jobs.csv"
MACHINES_PATH = "/root/machines.csv"


def load_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def load_jobs():
    return load_csv(JOBS_PATH)


def load_machines():
    return load_csv(MACHINES_PATH)


def compute_expected_schedule(jobs, machines):
    """Reference greedy first-fit implementation."""
    remaining = {m["machine_id"]: float(m["capacity_hours"]) for m in machines}
    # Group machines by type, preserving order
    machines_by_type = defaultdict(list)
    for m in machines:
        machines_by_type[m["machine_type"]].append(m["machine_id"])

    schedule = []
    for job in jobs:
        jtype = job["machine_type"]
        dur = float(job["duration_hours"])
        assigned = "UNASSIGNED"
        for mid in machines_by_type.get(jtype, []):
            if remaining[mid] >= dur - 1e-9:
                assigned = mid
                remaining[mid] -= dur
                break
        schedule.append({
            "job_id": job["job_id"],
            "machine_id": assigned,
            "machine_type": jtype,
            "duration_hours": job["duration_hours"],
        })
    return schedule


@pytest.fixture(scope="module")
def schedule():
    assert os.path.exists(SCHEDULE_PATH), f"Output file not found: {SCHEDULE_PATH}"
    return load_csv(SCHEDULE_PATH)


@pytest.fixture(scope="module")
def jobs():
    return load_jobs()


@pytest.fixture(scope="module")
def machines():
    return load_machines()


@pytest.fixture(scope="module")
def expected(jobs, machines):
    return compute_expected_schedule(jobs, machines)


def test_output_file_exists():
    assert os.path.exists(SCHEDULE_PATH)


def test_columns(schedule):
    expected_cols = {"job_id", "machine_id", "machine_type", "duration_hours"}
    assert set(schedule[0].keys()) == expected_cols


def test_column_order(schedule):
    cols = list(schedule[0].keys())
    assert cols == ["job_id", "machine_id", "machine_type", "duration_hours"]


def test_row_count(schedule, jobs):
    assert len(schedule) == len(jobs), "Number of rows must match number of jobs"


def test_job_order(schedule, jobs):
    for i, (s_row, j_row) in enumerate(zip(schedule, jobs)):
        assert s_row["job_id"] == j_row["job_id"], f"Row {i}: job_id mismatch"


def test_machine_type_matches_job(schedule, jobs):
    for s_row, j_row in zip(schedule, jobs):
        assert s_row["machine_type"] == j_row["machine_type"], (
            f"job {s_row['job_id']}: machine_type should be {j_row['machine_type']}"
        )


def test_duration_preserved(schedule, jobs):
    for s_row, j_row in zip(schedule, jobs):
        assert abs(float(s_row["duration_hours"]) - float(j_row["duration_hours"])) < 1e-6


def test_capacity_not_exceeded(schedule, machines):
    machine_caps = {m["machine_id"]: float(m["capacity_hours"]) for m in machines}
    totals = defaultdict(float)
    for row in schedule:
        mid = row["machine_id"]
        if mid != "UNASSIGNED":
            totals[mid] += float(row["duration_hours"])
    for mid, total in totals.items():
        assert total <= machine_caps[mid] + 1e-6, (
            f"Machine {mid} overloaded: {total} > {machine_caps[mid]}"
        )


def test_assigned_machine_type_is_valid(schedule, machines):
    machine_type_map = {m["machine_id"]: m["machine_type"] for m in machines}
    for row in schedule:
        mid = row["machine_id"]
        if mid != "UNASSIGNED":
            assert machine_type_map[mid] == row["machine_type"], (
                f"Machine {mid} type mismatch for job {row['job_id']}"
            )


def test_greedy_assignment_matches_reference(schedule, expected):
    for i, (s_row, e_row) in enumerate(zip(schedule, expected)):
        assert s_row["machine_id"] == e_row["machine_id"], (
            f"Row {i} job {s_row['job_id']}: expected machine {e_row['machine_id']}, "
            f"got {s_row['machine_id']}"
        )


def test_negative_wrong_machine_assignment(schedule, machines, jobs):
    """Reject a schedule where all jobs are assigned to the first machine regardless of type."""
    machine_type_map = {m["machine_id"]: m["machine_type"] for m in machines}
    bad_assignments = 0
    for row in schedule:
        mid = row["machine_id"]
        if mid != "UNASSIGNED" and machine_type_map.get(mid) != row["machine_type"]:
            bad_assignments += 1
    assert bad_assignments == 0, (
        f"Found {bad_assignments} jobs assigned to wrong machine type"
    )


def test_negative_not_all_unassigned(schedule, jobs):
    """Reject a trivially wrong output where every job is UNASSIGNED."""
    unassigned_count = sum(1 for r in schedule if r["machine_id"] == "UNASSIGNED")
    assert unassigned_count < len(jobs), "All jobs are UNASSIGNED — assignment was not attempted"
