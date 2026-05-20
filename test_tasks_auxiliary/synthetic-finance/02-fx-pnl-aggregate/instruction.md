# Aggregate FX P&L across Currency Pairs

You are given a CSV file at `/root/trades.csv` containing FX trade records with mixed currency formatting.

## Input Format

The file has these columns:
- `trade_id` – unique trade identifier
- `currency_pair` – e.g. `EUR/USD`, `GBP/USD`, `USD/JPY`
- `direction` – either `BUY` or `SELL`
- `notional` – base currency notional amount (may include commas as thousands separators, e.g. `1,000,000`)
- `entry_rate` – rate at which the trade was entered (may have trailing spaces or be formatted with extra decimals)
- `exit_rate` – rate at which the trade was exited (same formatting quirks)
- `pnl_currency` – the currency in which P&L is expressed (always the quote currency of the pair)

## Task

Write a Python script at `/root/solution.py` that:

1. Reads `/root/trades.csv`
2. Cleans the `notional`, `entry_rate`, and `exit_rate` columns (strip whitespace, remove commas before converting to float)
3. Computes per-trade P&L:
   - For a **BUY** trade: `pnl = notional * (exit_rate - entry_rate)`
   - For a **SELL** trade: `pnl = notional * (entry_rate - exit_rate)`
4. Aggregates total P&L **per currency pair**, rounded to **2 decimal places**
5. Writes the result to `/root/output.csv` with columns:
   - `currency_pair`
   - `total_pnl`
   - `pnl_currency`

   Rows must be sorted **ascending by `currency_pair`** (alphabetical).

## Output Example

```
currency_pair,total_pnl,pnl_currency
EUR/USD,1234.56,USD
GBP/USD,-500.00,USD
USD/JPY,30000.00,JPY
```

## Acceptance Criteria

- Output file exists at `/root/output.csv`
- All numeric cleaning is handled correctly (commas, spaces)
- P&L formula is correct for both BUY and SELL directions
- Results are aggregated per currency pair and sorted alphabetically
- `total_pnl` values are rounded to exactly 2 decimal places
- The `pnl_currency` for each pair is consistent (same quote currency for all trades in the pair)
