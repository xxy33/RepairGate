# Margin Call Flag

You are given two CSV files:

- `/root/positions.csv` – each row describes a trading account's position
- `/root/market_data.csv` – current market prices for each ticker

## File Schemas

**positions.csv**
```
account_id, ticker, quantity, purchase_price, margin_ratio
```
- `account_id`: unique account identifier (string)
- `ticker`: stock ticker symbol (string)
- `quantity`: number of shares held (integer)
- `purchase_price`: price per share at time of purchase (float)
- `margin_ratio`: fraction of position value that is borrowed (float, 0–1)

**market_data.csv**
```
ticker, current_price
```
- `ticker`: stock ticker symbol (string)
- `current_price`: today's market price per share (float)

## Task

For each account, compute the following:

1. **position_value** = `quantity × current_price` (use market_data for current_price)
2. **loan_amount** = `quantity × purchase_price × margin_ratio`
3. **equity** = `position_value - loan_amount`
4. **margin_call** = `True` if `equity / position_value < 0.25`, else `False`
   - If `position_value == 0`, treat margin_call as `False`

An account may appear multiple times (holding several tickers). Aggregate per account:
- Sum `position_value`, `loan_amount`, and `equity` across all tickers for that account
- Then apply the margin_call threshold on the aggregated figures

## Output

Write the results to `/root/margin_flags.csv` with the following columns **in this exact order**:

```
account_id, position_value, loan_amount, equity, margin_call
```

Requirements:
- Rows sorted ascending by `account_id`
- Numeric columns rounded to **2 decimal places**
- `margin_call` column values must be the strings `True` or `False` (not 0/1)
- Include a header row
- No extra columns or rows

## Example

If account `A001` holds 100 shares of `AAPL` (purchase_price=150, margin_ratio=0.5) and AAPL current_price=120:
- position_value = 100 × 120 = 12000
- loan_amount = 100 × 150 × 0.5 = 7500
- equity = 12000 − 7500 = 4500
- equity/position_value = 4500/12000 = 0.375 → margin_call = False
