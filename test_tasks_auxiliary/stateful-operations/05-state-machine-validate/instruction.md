# Validate a State-Machine Transition Log

You are given two input files:

- **`/root/states.yaml`** — defines the valid states and allowed transitions for a state machine.
- **`/root/transitions.csv`** — a log of observed transitions (one per row) that must be validated against the state machine definition.

## Input Format

### `/root/states.yaml`

```yaml
initial_state: <state_name>
states:
  <state_name>:
    allowed_transitions:
      - <target_state_1>
      - <target_state_2>
  ...
```

### `/root/transitions.csv`

Columns (with header row):
```
step,from_state,to_state
```

Each row represents one transition in the log, in chronological order.

## Task

Write a Python script **`/root/validate_transitions.py`** that:

1. Loads `/root/states.yaml` and `/root/transitions.csv`.
2. Validates the transition log against the state machine rules:
   - The **first** `from_state` in the log must equal the `initial_state` defined in the YAML.
   - Each transition's `from_state` must be a defined state.
   - Each transition's `to_state` must be a defined state.
   - Each transition `from_state → to_state` must be in the `allowed_transitions` list for `from_state`.
   - Consecutive transitions must be **contiguous**: the `to_state` of row N must equal the `from_state` of row N+1.
3. Produces a JSON report saved to **`/root/validation_report.json`** with the following structure:

```json
{
  "total_transitions": <int>,
  "valid": <bool>,
  "errors": [
    {
      "step": <int>,
      "from_state": "<str>",
      "to_state": "<str>",
      "error": "<description>"
    },
    ...
  ]
}
```

- `"valid"` is `true` only when `"errors"` is an empty list.
- `"errors"` lists **all** violations found (do not stop at the first error).
- The `"error"` field must be one of the following exact strings (choose the most specific one):
  - `"invalid initial state"` — first from_state doesn't match initial_state
  - `"unknown from_state"` — from_state not defined in states
  - `"unknown to_state"` — to_state not defined in states
  - `"disallowed transition"` — transition exists in states but is not in allowed_transitions
  - `"non-contiguous transition"` — to_state of previous step ≠ from_state of current step

**Note:** If a state is unknown, still check for other errors in the same row where possible. Contiguity errors are reported on the row where the break occurs.

## Acceptance Criteria

- Script runs without crashing: `python /root/validate_transitions.py`
- `/root/validation_report.json` is valid JSON matching the schema above.
- All errors are correctly identified for the provided sample data.
