# Pick Shortest Delivery Route Given Pickup Ordering

## Overview
You are given a list of delivery stops and a distance matrix. Your task is to find the shortest route that visits all stops **starting from a fixed depot (stop 0)** and returning to the depot, respecting the constraint that pickups must be collected **in order** before deliveries can be made.

For this task, the pickup ordering constraint is encoded in `addresses.csv` via the `pickup_order` column: stops with `pickup_order > 0` must be visited in ascending order of their `pickup_order` value before any stop with `pickup_order == 0` (pure delivery stops, excluding the depot) is visited. The depot itself has `stop_id=0` and `pickup_order=0`.

## Input Files

### `/root/addresses.csv`
Columns: `stop_id`, `label`, `pickup_order`
- `stop_id`: integer identifier (0 = depot)
- `label`: human-readable name
- `pickup_order`: 0 means delivery-only stop (or depot); positive integer indicates pickup sequence

### `/root/distance_matrix.csv`
A square CSV (no header row, no index column) where `distance_matrix[i][j]` is the distance from stop `i` to stop `j`. Rows and columns correspond to `stop_id` order (0, 1, 2, ...).

## Task

Write a Python script at `/root/solve_route.py` that:

1. Reads `/root/addresses.csv` and `/root/distance_matrix.csv`.
2. Finds the **shortest total distance** route starting and ending at depot (stop 0) that:
   - Visits every stop exactly once (then returns to depot).
   - Visits all pickup stops (those with `pickup_order > 0`) **in ascending pickup_order** before visiting any delivery stop (those with `pickup_order == 0` and `stop_id != 0`).
3. Writes results to `/root/route_output.json` with this exact structure:

```json
{
  "route": [0, ..., 0],
  "total_distance": <number>
}
```

- `route`: list of stop_ids starting and ending with 0, visiting every other stop exactly once.
- `total_distance`: total distance of the route (float or int).

## Acceptance Criteria
- Output file exists at `/root/route_output.json`.
- `route` starts and ends with `0`.
- Every non-depot stop appears exactly once in `route`.
- All pickup stops appear before all delivery stops in `route` (depot visits excluded).
- Pickup stops appear in strictly ascending `pickup_order` within the route.
- `total_distance` matches the sum of distances along the reported route.
- The route is optimal (shortest total distance satisfying all constraints).
