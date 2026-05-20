# Weekly Inventory Replenishment

You are given two CSV files:

- `/root/sales.csv` — weekly sales data per SKU
- `/root/inventory.csv` — current on-hand inventory per SKU

## File Formats

### `/root/sales.csv`
```
sku,week,units_sold
A001,1,120
A001,2,95
...
```

### `/root/inventory.csv`
```
sku,on_hand,reorder_point,max_stock
A001,200,150,500
...
```

## Task

For each SKU, compute the **replenishment quantity** needed using the following stateful logic:

1. Calculate the **average weekly sales** for each SKU across all weeks in `sales.csv`.
2. Compute the **projected inventory** after one more week:
   ```
   projected = on_hand - avg_weekly_sales
   ```
3. If `projected < reorder_point`, the SKU needs replenishment:
   ```
   replenish_qty = max_stock - on_hand
   ```
   Otherwise `replenish_qty = 0`.
4. Round `avg_weekly_sales` to 2 decimal places in the output.

## Output

Write results to `/root/replenishment.csv` with **exactly** these columns in order:
```
sku,avg_weekly_sales,on_hand,projected,replenish_qty
```

- Rows must be sorted by `sku` ascending.
- `projected` should be rounded to 2 decimal places.
- `replenish_qty` must be an integer (whole number).
- No extra columns, no extra whitespace.

## Example

For SKU `A001` with avg_weekly_sales=107.50, on_hand=200, reorder_point=150:
- projected = 200 - 107.50 = 92.50
- 92.50 < 150 → replenish_qty = 500 - 200 = 300

Output row:
```
A001,107.50,200,92.50,300
```
