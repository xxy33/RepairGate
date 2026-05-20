# Detect Access-Permission Drift Between Two Snapshots

## Background
You are given two JSON snapshots of a file-system permission registry taken at different times. Each snapshot maps resource paths to their access-control entries. Your task is to compare the two snapshots and produce a structured **permission drift report**.

## Input Files
- `/root/perms_before.json` — the earlier snapshot
- `/root/perms_after.json` — the later snapshot

### File Format
Each JSON file is a dictionary where:
- **keys** are resource paths (strings, e.g. `"/data/reports"`)
- **values** are permission objects with these fields:
  - `owner` (string): owning user
  - `group` (string): owning group
  - `mode` (string): Unix-style mode string, e.g. `"rwxr-xr--"`
  - `acl` (list of strings): extra ACL entries, e.g. `["alice:r", "bob:rw"]`

Example entry:
```json
{
  "/data/reports": {
    "owner": "root",
    "group": "staff",
    "mode": "rwxr-xr--",
    "acl": ["alice:r"]
  }
}
```

## Task
Write a Python script that reads both files and writes a drift report to `/root/perm_drift_report.json`.

## Output Format
The output file `/root/perm_drift_report.json` must be a JSON object with **four top-level keys**:

```json
{
  "added": { ... },
  "removed": { ... },
  "modified": { ... },
  "unchanged": [ ... ]
}
```

### Field Definitions

- **`added`**: A dict of resources that appear in `perms_after.json` but NOT in `perms_before.json`.  
  Value for each key is the full permission object from the after snapshot.

- **`removed`**: A dict of resources that appear in `perms_before.json` but NOT in `perms_after.json`.  
  Value for each key is the full permission object from the before snapshot.

- **`modified`**: A dict of resources that appear in **both** snapshots but have at least one differing field (`owner`, `group`, `mode`, or `acl`).  
  Each value is an object with sub-keys `"before"` and `"after"` containing only the **changed fields** (not unchanged ones).

  Example:
  ```json
  "/data/logs": {
    "before": {"mode": "rwxr-xr--"},
    "after":  {"mode": "rwxrwxr--"}
  }
  ```
  For `acl` comparisons, treat the list as a **set** (order doesn't matter).

- **`unchanged`**: A **sorted list** of resource paths that appear in both snapshots with identical permissions.

## Acceptance Criteria
1. The output file must be valid JSON.
2. All four top-level keys (`added`, `removed`, `modified`, `unchanged`) must be present.
3. `added`, `removed`, `modified` must be dicts; `unchanged` must be a list.
4. `modified` entries must include only the fields that actually changed.
5. `unchanged` must be sorted lexicographically.
6. `acl` field comparison must be set-based (ignore ordering).
