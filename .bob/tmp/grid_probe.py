import numpy as np
from PIL import Image, ImageFilter
bg = Image.open(".bob/tmp/bg_clean.png").convert("RGB")
a = np.asarray(bg).astype(np.float32)
low = np.asarray(bg.filter(ImageFilter.GaussianBlur(24))).astype(np.float32)
hp = (a - low).mean(2)               # high-pass luminance
# column / row profiles in a mostly-empty strip
col = hp[860:1020, :].mean(0); row = hp[:, 1830:1900].mean(1)
def period(p):
    p = p - p.mean(); ac = np.correlate(p, p, "full")[len(p)-1:]
    ac[:20] = -1e9
    k = np.argmax(ac[20:200]) + 20
    return k
print("col period", period(col), "row period", period(row))
for name, p, k in (("col", col, period(col)), ("row", row, period(row))):
    ph = np.array([p[i::k].mean() for i in range(k)])
    print(name, "phase of max", int(np.argmax(ph)), "amp", round(float(ph.max() - np.median(ph)), 2))
