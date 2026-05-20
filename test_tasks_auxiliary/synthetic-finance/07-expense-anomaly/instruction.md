# Expense Report Anomaly Detection

You are given two input files:

- `/root/expenses.csv` — a CSV file with columns: `id`, `employee`, `category`, `amount`, `date`
- `/root/policy.yaml` — a YAML file defining anomaly rules per category

## Policy Rules

The policy YAML has this structure:

```yaml
categories:
  <category_name>:
    max_amount: <float>          # flag if amount > max_amount
    daily_limit: <float>         # flag if total spending by one employee on one day > daily_limit
    ratio_threshold: <float>     # flag if this category's amount > ratio_threshold * median of ALL amounts on that day
```

An expense is anomalous if it violates **any** of the three rules for its category. If a category is not listed in the policy, only check: is the amount > 10000 (universal hard cap).

## Output

Write a CSV file to `/root/anomalies.csv` with columns:

```
id,employee,category,amount,date,reason
```

- `reason` must be a semicolon-separated list (no spaces around semicolons) of violated rules, in this order: `max_amount`, `daily_limit`, `ratio_threshold` (only include rules that are actually violated).
- Sort the output rows by `id` ascending (numeric sort).
- Include a header row.
- Do **not** include non-anomalous expenses.

## Edge Cases

- If an expense triggers multiple rules, list all violated rules in the `reason` field (semicolon-separated, order: max_amount, daily_limit, ratio_threshold).
- If the median of all amounts on a day is 0 (or there are no other amounts), treat ratio_threshold as not violated.
- Amounts are always positive floats.
- The `daily_limit` check is per employee per day across ALL categories (not just the flagged category's category), compared against the policy for the category of that specific expense.

**Wait** — correction: `daily_limit` is the total spending by one employee on one day across all their expenses on that day (regardless of category). The rule is triggered if that total > `daily_limit` for the category of the expense being evaluated.

## Example

If employee Alice spends $300 on Travel and $200 on Meals on 2024-01-10, her daily total is $500. If the Travel category has `daily_limit: 400`, then the Travel expense is flagged for `daily_limit`.

## Acceptance Criteria

- Output file exists at `/root/anomalies.csv`
- All anomalous expenses are captured with correct reasons
- No false positives
- Correct sort order
