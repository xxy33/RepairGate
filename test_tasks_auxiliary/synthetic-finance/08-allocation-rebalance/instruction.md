# Portfolio Rebalance Task

You are given a current portfolio and target allocation weights. Your job is to compute the trades needed to rebalance the portfolio to the target weights.

## Input Files

- `/root/holdings.csv` — Current holdings with columns: `ticker`, `shares`, `price`
- `/root/target_weights.yaml` — Target portfolio weights (fractions that sum to 1.0)

## Task

Write a Python script `/root/rebalance.py` that:

1. Reads the current holdings from `/root/holdings.csv`
2. Reads the target weights from `/root/target_weights.yaml`
3. Computes the **total portfolio value** as `sum(shares * price)` for all holdings
4. For each ticker, computes:
   - `target_value = total_value * target_weight`
   - `current_value = shares * price`
   - `trade_value = target_value - current_value` (positive = buy, negative = sell)
   - `trade_shares = trade_value / price` (round to **2 decimal places**)
5. Writes `/root/trades.csv` with columns: `ticker`, `trade_shares`, `trade_value`
   - `trade_value` rounded to **2 decimal places**
   - Rows sorted **alphabetically by ticker**
   - Include ALL tickers from the target weights (even if current holding is 0)
   - If a ticker appears in holdings but NOT in target_weights, treat its target weight as 0

## Output Format

`/root/trades.csv`:
```
ticker,trade_shares,trade_value
AAPL,12.34,1234.56
...
```

## Acceptance Criteria

- Output file exists at `/root/trades.csv`
- All values are rounded to exactly 2 decimal places
- Rows are sorted alphabetically by ticker
- `trade_shares` and `trade_value` are numerically correct within ±0.01 tolerance
- The sum of all `trade_value` entries equals 0 (within ±0.10) only when all tickers are covered (buys offset sells)
