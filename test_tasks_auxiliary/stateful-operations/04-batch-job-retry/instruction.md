# Replay Failed Batch Jobs with Backoff and Idempotency

## Overview
You are given a batch job log file at `/root/job_log.jsonl`. Each line is a JSON object representing a job execution attempt. Your task is to process the log, identify failed jobs, and produce a retry schedule with exponential backoff — while ensuring idempotency (jobs that eventually succeeded should not be retried).

## Input File
`/root/job_log.jsonl` — a JSONL file where each line has the following fields:
- `job_id` (string): unique identifier for the job
- `attempt` (integer): attempt number, starting at 1
- `status` (string): `"success"` or `"failed"`
- `timestamp` (string): ISO 8601 timestamp of the attempt

## Rules
1. A job is considered **permanently failed** if ALL of its attempts have `status == "failed"` and it has **never succeeded**.
2. A job that has **at least one** `status == "success"` record should be considered **resolved** and must NOT appear in the retry schedule.
3. For each permanently failed job, compute the next retry time using **exponential backoff**:
   - Find the **latest** attempt timestamp for that job.
   - The backoff delay in seconds is: `2 ** attempt_count * 10` where `attempt_count` is the **total number of attempts** made so far for that job.
   - Next retry time = latest timestamp + backoff delay seconds.
4. Output a JSON file at `/root/retry_schedule.json` with a single key `"retries"` whose value is a **list of objects**, sorted by `next_retry_time` ascending.

## Output Format
Each object in the `"retries"` list must have:
- `job_id` (string)
- `attempts_so_far` (integer): total attempts recorded in the log
- `last_attempt_time` (string): ISO 8601 timestamp of the latest attempt (same format as input)
- `next_retry_time` (string): ISO 8601 timestamp of the computed next retry time (UTC, no timezone suffix if input has none)
- `backoff_seconds` (integer): the computed backoff delay

## Edge Cases to Handle
- A `job_id` may appear multiple times with different attempt numbers.
- If a job has a success record AND failure records, it is resolved — do not include it.
- Jobs with only a single failed attempt are also eligible for retry.
- The output list must be sorted by `next_retry_time` ascending; break ties by `job_id` lexicographically.

## Example
For a job `"job_A"` with 3 failed attempts, latest at `"2024-01-15T10:00:00"`, backoff = `2**3 * 10 = 80` seconds, so `next_retry_time = "2024-01-15T10:01:20"`.

## Acceptance Criteria
- Output file exists at `/root/retry_schedule.json`
- All resolved jobs (any success) are absent from output
- Backoff formula applied correctly: `2 ** attempt_count * 10`
- Sorted by `next_retry_time` then `job_id`
- All required fields present and correctly typed
