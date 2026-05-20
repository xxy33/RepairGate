import openpyxl
from openpyxl.utils import get_column_letter

wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Sheet1"

# Row 1: top-level headers (merged cells simulated by leaving blanks)
# Col:  1     2        3           4           5        6
#      None  Region  None         None       Info    None
row1 = [None, "Region", None, None, "Info", None]

# Row 2: sub-headers
row2 = ["Name", "North_Sales", "South_Sales", "East_Sales", "Product", "Category"]

# Data rows
data = [
    ["Alice", 100, 200, 150, "Widget", "A"],
    ["Bob", 210, 180, 270, "Gadget", "B"],
    ["Carol", 150, 300, 220, "Widget", "A"],
    ["Dave", 320, 250, 410, "Gadget", "B"],
]

ws.append(row1)
ws.append(row2)
for row in data:
    ws.append(row)

wb.save("/root/sales_data.xlsx")
print("Saved /root/sales_data.xlsx")
