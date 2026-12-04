import subprocess, sys
import numpy as np
import imageio_ffmpeg
import openpyxl

ff = imageio_ffmpeg.get_ffmpeg_exe()
SRC = "IBM_Reconciliation_Platform_Demo_v3.mp4"

def audio(t0, dur):
    raw = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-ss", str(t0), "-t", str(dur), "-i", SRC,
                          "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768

# 1) noise floor around the transition (50 ms windows)
a = audio(475.5, 3.0)
print("== 50ms levels 475.5..478.5")
for i in range(0, len(a) - 800 + 1, 800):
    r = 20 * np.log10(np.sqrt((a[i:i+800] ** 2).mean()) + 1e-9)
    print(f"{475.5 + i/16000:7.2f} {r:6.1f}", end=" | ")
print()

# 2) rough f0 of narrator on a loud stretch
a = audio(100, 20)
f0s = []
for i in range(0, len(a) - 640, 320):
    w = a[i:i+640]
    if np.sqrt((w**2).mean()) < 0.05:
        continue
    w = w - w.mean()
    ac = np.correlate(w, w, "full")[len(w)-1:]
    lo, hi = 16000 // 400, 16000 // 70
    k = lo + np.argmax(ac[lo:hi])
    if ac[k] / ac[0] > 0.5:
        f0s.append(16000 / k)
print("== median f0 Hz:", np.median(f0s) if f0s else None, "n=", len(f0s))

# 3) frame brightness of content area through the transition (30fps)
w, h = 480, 270
p = subprocess.Popen([ff, "-hide_banner", "-loglevel", "error", "-ss", "475.5", "-t", "3", "-i", SRC,
                      "-vf", f"fps=30,scale={w}:{h},format=gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
i = 0
print("== mean brightness of content area (every 3rd frame)")
while True:
    b = p.stdout.read(w * h)
    if len(b) < w * h:
        break
    if i % 3 == 0:
        f = np.frombuffer(b, np.uint8).reshape(h, w)
        print(f"{475.5 + i/30:7.2f} {f[60:240, 20:460].mean():6.2f}", end=" | ")
    i += 1
print()

# 4) workbook styling
wb = openpyxl.load_workbook("output/HIERARCHICAL_reconciliation_20261126102947.xlsx")
for ws in wb:
    print("== sheet", ws.title, ws.dimensions)
    for coord in ("A1", "G1", "AA1", "A2", "C2", "D2", "E2", "A5", "A1", "B1"):
        c = ws[coord]
        print(coord, repr(c.value)[:30], "fill", c.fill.fgColor.rgb, c.fill.fill_type, "font", c.font.color.rgb if c.font.color else None, c.font.b)
    print("widths", {k: round(v.width, 1) for k, v in list(ws.column_dimensions.items())[:30]})
    print("freeze", ws.freeze_panes, "autofilter", ws.auto_filter.ref)
ws = wb["Reconciliation_Results"]
print("== match flag counts", {v: sum(1 for r in ws.iter_rows(min_row=2, min_col=3, max_col=3, values_only=True) if r[0] == v) for v in ("Y", "N")})
for r in ws.iter_rows(min_row=2, max_row=106, values_only=True):
    if r[2] == "Y":
        print("Y row", r[:6], r[-1]); break
for r in ws.iter_rows(min_row=2, max_row=106, values_only=True):
    if r[4] and "issing" in str(r[4]):
        print("missing row", r[:6], r[6:12], r[-1]); break
