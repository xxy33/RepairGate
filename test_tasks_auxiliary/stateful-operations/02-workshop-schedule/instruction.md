# Workshop Schedule: Capacity-Constrained Job Assignment

You are given two CSV files describing jobs and machines in a workshop. Your task is to assign each job to a machine, respecting each machine's capacity, and write the resulting schedule to a CSV file.

## Input Files

### `/root/jobs.csv`
Columns:
- `job_id` (string): unique job identifier
- `machine_type` (string): the type of machine required for this job
- `duration_hours` (float): how long the job takes

### `/root/machines.csv`
Columns:
- `machine_id` (string): unique machine identifier
- `machine_type` (string): the type of machine
- `capacity_hours` (float): total hours this machine can handle

## Assignment Rules

1. Each job must be assigned to a machine whose `machine_type` matches the job's `machine_type`.
2. The **total `duration_hours`** of all jobs assigned to a single machine must **not exceed** that machine's `capacity_hours`.
3. Use a **greedy first-fit** strategy: iterate over jobs in the order they appear in `jobs.csv`. For each job, assign it to the **first machine** (in the order they appear in `machines.csv`) of the matching type that still has enough remaining capacity.
4. If no machine can accommodate a job, assign `machine_id` as `"UNASSIGNED"`.
5. Track remaining capacity per machine as jobs are assigned (stateful).

## Output File

Write results to `/root/schedule.csv` with columns (in this order):
- `job_id`
- `machine_id` (the assigned machine, or `"UNASSIGNED"`)
- `machine_type`
- `duration_hours`

Rows must appear in the **same order** as jobs in `jobs.csv`.

## Acceptance Criteria

- All jobs appear in output, in original order.
- Column names are exactly as specified.
- `machine_type` in output matches the job's required `machine_type`.
- No machine's assigned jobs exceed its `capacity_hours` (within floating-point tolerance of 1e-6).
- Greedy first-fit assignment is used correctly.
- `UNASSIGNED` is used when no machine can fit the job.
