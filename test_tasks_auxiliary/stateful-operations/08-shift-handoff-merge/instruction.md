# Merge Shift-Handoff Notes from Multiple Operators

You are given a directory `/root/shift_notes/` containing several JSON files, each representing one operator's shift-handoff notes. Each file has this structure:

```json
{
  "operator": "<name>",
  "shift": "<morning|afternoon|night>",
  "date": "<YYYY-MM-DD>",
  "notes": [
    {"priority": "<high|medium|low>", "message": "<text>"},
    ...
  ]
}
```

## Task

Write a Python script that:

1. Reads **all** `.json` files from `/root/shift_notes/`.
2. Merges all notes across all operators and dates into a single unified report.
3. The report must be sorted **first by date (ascending)**, then by **shift order** (`morning` < `afternoon` < `night`), then by **priority order** (`high` < `medium` < `low`) within each shift group.
4. Writes the merged report to `/root/merged_handoff.json` with this structure:

```json
{
  "merged_notes": [
    {
      "date": "YYYY-MM-DD",
      "shift": "<morning|afternoon|night>",
      "operator": "<name>",
      "priority": "<high|medium|low>",
      "message": "<text>"
    },
    ...
  ],
  "summary": {
    "total_notes": <int>,
    "by_priority": {
      "high": <int>,
      "medium": <int>,
      "low": <int>
    },
    "by_shift": {
      "morning": <int>,
      "afternoon": <int>,
      "night": <int>
    },
    "operators": [<sorted list of unique operator names>]
  }
}
```

## Acceptance Criteria

- Output file must be valid JSON at `/root/merged_handoff.json`.
- `merged_notes` must be sorted as described (date asc, shift order, then priority order).
- All counts in `summary` must be accurate.
- `operators` must be a **sorted** (alphabetical) list of unique operator names.
- Notes with the same date+shift+priority should be sub-sorted alphabetically by `message`.
