# Bond Yield-to-Maturity Calculator

You are given a CSV file at `/root/bonds.csv` containing a small portfolio of bonds. Each row describes one bond with the following columns:

| Column | Description |
|---|---|
| `bond_id` | Unique identifier string |
| `face_value` | Face (par) value in dollars |
| `coupon_rate` | Annual coupon rate as a decimal (e.g. 0.05 = 5%) |
| `years_to_maturity` | Integer number of years remaining |
| `price` | Current market price in dollars |
| `frequency` | Number of coupon payments per year (1 = annual, 2 = semi-annual) |

## Your Task

For each bond, compute the **yield to maturity (YTM)** using numerical root-finding (e.g. `scipy.optimize.brentq` or Newton's method). The YTM is the discount rate `y` that satisfies:

```
price = sum_{t=1}^{n} [ C / (1 + y/f)^t ] + F / (1 + y/f)^n
```

Where:
- `C` = `face_value * coupon_rate / frequency` (periodic coupon payment)
- `F` = `face_value`
- `n` = `years_to_maturity * frequency` (total number of periods)
- `f` = `frequency`
- `y` = annual YTM (what you solve for)

## Output

Write a CSV file to `/root/bond_yields.csv` with columns:
- `bond_id` — same as input
- `ytm` — annual yield to maturity, **rounded to 6 decimal places**

The output rows must appear in the **same order** as the input rows.

## Example

For a bond with `face_value=1000`, `coupon_rate=0.05`, `years_to_maturity=10`, `price=950`, `frequency=2`:
- Periodic coupon C = 1000 * 0.05 / 2 = 25
- n = 20 periods
- Solve for y such that 950 = sum_{t=1}^{20} 25/(1+y/2)^t + 1000/(1+y/2)^20
- Expected YTM ≈ 0.055404 (annual)

## Acceptance Criteria

- Output file exists at `/root/bond_yields.csv`
- Has exactly the right number of rows (one per input bond, plus header)
- `bond_id` column matches input exactly and in order
- `ytm` values are within **0.0001** (1 basis point) of the reference values
- No extra columns beyond `bond_id` and `ytm`
