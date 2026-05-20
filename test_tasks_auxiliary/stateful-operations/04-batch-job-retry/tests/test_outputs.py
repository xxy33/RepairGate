import json
import os
import pytest
from datetime import datetime, timedelta

OUTPUT_PATH = "/root/retry_schedule.json"
INPUT_PATH = "/root/job_log.jsonl"


def load_output():
    assert os.path.exists(OUTPUT_PATH), f"Output file not found: {OUTPUT_PATH}"
    with open(OUTPUT_PATH) as f:
        data = json.load(f)
    return data


def parse_log():
    jobs = {}
    with open(INPUT_PATH) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            jid = rec["job_id"]
            if jid not in jobs:
                jobs[jid] = []
            jobs[jid].append(rec)
    return jobs


def compute_expected():
    jobs = parse_log()
    retries = []
    for job_id, attempts in jobs.items():
        statuses = [a["status"] for a in attempts]
        if "success" in statuses:
            continue  # resolved
        # all failed
        attempt_count = len(attempts)
        latest = max(attempts, key=lambda a: a["timestamp"])
        last_ts_str = latest["timestamp"]
        last_ts = datetime.fromisoformat(last_ts_str)
        backoff = (2 ** attempt_count) * 10
        next_retry = last_ts + timedelta(seconds=backoff)
        next_retry_str = next_retry.isoformat()
        retries.append({
            "job_id": job_id,
            "attempts_so_far": attempt_count,
            "last_attempt_time": last_ts_str,
            "next_retry_time": next_retry_str,
            "backoff_seconds": backoff,
        })
    retries.sort(key=lambda x: (x["next_retry_time"], x["job_id"]))
    return retries


def test_output_file_exists():
    assert os.path.exists(OUTPUT_PATH), "retry_schedule.json does not exist"


def test_output_is_valid_json():
    data = load_output()
    assert isinstance(data, dict), "Output must be a JSON object"
    assert "retries" in data, "Output must have 'retries' key"
    assert isinstance(data["retries"], list), "'retries' must be a list"


def test_resolved_jobs_absent():
    """Jobs with at least one success must NOT appear in retries."""
    data = load_output()
    retries = data["retries"]
    jobs = parse_log()
    resolved = {jid for jid, attempts in jobs.items() if any(a["status"] == "success" for a in attempts)}
    retry_ids = {r["job_id"] for r in retries}
    overlap = resolved & retry_ids
    assert not overlap, f"Resolved jobs found in retry schedule: {overlap}"


def test_all_failed_jobs_present():
    """All permanently failed jobs must appear in retries."""
    data = load_output()
    retries = data["retries"]
    jobs = parse_log()
    perm_failed = {jid for jid, attempts in jobs.items() if all(a["status"] == "failed" for a in attempts)}
    retry_ids = {r["job_id"] for r in retries}
    missing = perm_failed - retry_ids
    assert not missing, f"Permanently failed jobs missing from retry schedule: {missing}"


def test_backoff_formula():
    """Verify backoff_seconds = 2**attempts_so_far * 10 for each entry."""
    data = load_output()
    for entry in data["retries"]:
        expected_backoff = (2 ** entry["attempts_so_far"]) * 10
        assert entry["backoff_seconds"] == expected_backoff, (
            f"job_id={entry['job_id']}: expected backoff {expected_backoff}, got {entry['backoff_seconds']}"
        )


def test_next_retry_time_correct():
    """Verify next_retry_time = last_attempt_time + backoff_seconds."""
    data = load_output()
    for entry in data["retries"]:
        last_ts = datetime.fromisoformat(entry["last_attempt_time"])
        expected_next = last_ts + timedelta(seconds=entry["backoff_seconds"])
        actual_next = datetime.fromisoformat(entry["next_retry_time"])
        assert actual_next == expected_next, (
            f"job_id={entry['job_id']}: next_retry_time mismatch. "
            f"Expected {expected_next.isoformat()}, got {entry['next_retry_time']}"
        )


def test_sorted_by_next_retry_then_job_id():
    """Entries must be sorted by next_retry_time asc, then job_id asc."""
    data = load_output()
    retries = data["retries"]
    keys = [(r["next_retry_time"], r["job_id"]) for r in retries]
    assert keys == sorted(keys), f"Retries are not sorted correctly. Got keys: {keys}"


def test_required_fields_present():
    """Each entry must have all required fields with correct types."""
    data = load_output()
    required = {"job_id": str, "attempts_so_far": int, "last_attempt_time": str,
                "next_retry_time": str, "backoff_seconds": int}
    for entry in data["retries"]:
        for field, ftype in required.items():
            assert field in entry, f"Missing field '{field}' in entry: {entry}"
            assert isinstance(entry[field], ftype), (
                f"Field '{field}' should be {ftype.__name__}, got {type(entry[field]).__name__}"
            )


def test_negative_wrong_backoff():
    """Negative test: a wrong backoff formula (e.g. linear) should not match."""
    data = load_output()
    for entry in data["retries"]:
        wrong_backoff = entry["attempts_so_far"] * 10  # linear, not exponential
        # Only fail if attempts_so_far > 1 (where linear != exponential)
        if entry["attempts_so_far"] > 1:
            assert entry["backoff_seconds"] != wrong_backoff, (
                f"job_id={entry['job_id']}: backoff looks linear, not exponential"
            )


def test_exact_output_matches_expected():
    """Full integration: compare actual output to expected computed from input."""
    data = load_output()
    expected = compute_expected()
    actual = data["retries"]
    assert len(actual) == len(expected), (
        f"Expected {len(expected)} retries, got {len(actual)}"
    )
    for exp, act in zip(expected, actual):
        assert act["job_id"] == exp["job_id"], f"job_id mismatch: {act['job_id']} vs {exp['job_id']}"
        assert act["attempts_so_far"] == exp["attempts_so_far"]
        assert act["backoff_seconds"] == exp["backoff_seconds"]
        assert act["last_attempt_time"] == exp["last_attempt_time"]
        assert act["next_retry_time"] == exp["next_retry_time"]
