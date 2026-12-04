import collections
import numpy as np
import openpyxl
from PIL import Image

wb = openpyxl.load_workbook("output/HIERARCHICAL_reconciliation_20261126102947.xlsx")
ws = wb["Reconciliation_Results"]
rows = list(ws.iter_rows(min_row=2, values_only=True))
print("Match Status counts:", collections.Counter(r[4] for r in rows))
print("Match Flag counts:", collections.Counter(r[2] for r in rows))
miss = [(r[0], r[3], r[5]) for r in rows if r[4] == "Missing Record"]
print("Missing records:", miss)
print("Matched records:", [(r[0], r[3]) for r in rows if r[4] == "Matched"])
print("Record 6/7 details:", rows[5][-1], "|", rows[6][-1])

# closing-slide logo / badge bounds vs clean background
a = np.asarray(Image.open(".bob/tmp/v4/seg/full_578.5.png").convert("RGB")).astype(float)
b = np.asarray(Image.open(".bob/tmp/v4/bg.png").convert("RGB")).astype(float)
d = np.abs(a - b).mean(2)
for name, (y0, y1) in {"logo": (150, 290), "badge": (290, 360)}.items():
    sub = d[y0:y1, 100:700]
    ys, xs = np.where(sub > 12)
    print(name, "rows", y0 + ys.min(), y0 + ys.max(), "cols", 100 + xs.min(), 100 + xs.max())
ys, xs = np.where(d[0:150, :] > 12)
print("top area diffs rows", ys.min() if len(ys) else None, ys.max() if len(ys) else None, "cols", xs.min() if len(xs) else None, xs.max() if len(xs) else None)
