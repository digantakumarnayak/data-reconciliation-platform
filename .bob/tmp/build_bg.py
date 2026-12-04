import subprocess
import numpy as np
from PIL import Image
import imageio_ffmpeg

ff = imageio_ffmpeg.get_ffmpeg_exe()
SRC = "IBM_Reconciliation_Platform_Demo_v3.mp4"
W, H = 1920, 1080

# one frame every 8s between 50s and 470s (content slides all share the same background)
cmd = [ff, "-hide_banner", "-loglevel", "error", "-ss", "50", "-t", "420", "-i", SRC,
       "-vf", "fps=1/8", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
raw = subprocess.run(cmd, capture_output=True).stdout
n = len(raw) // (W * H * 3)
frames = np.frombuffer(raw, np.uint8)[: n * W * H * 3].reshape(n, H, W, 3)
print("frames", n)
bg = np.empty((H, W, 3), np.uint8)
for y in range(0, H, 90):
    bg[y:y+90] = np.median(frames[:, y:y+90], axis=0).astype(np.uint8)
Image.fromarray(bg).save(".bob/tmp/bg_median.png")
for name, (x, y) in {"tl": (20, 20), "mid": (960, 540), "tr": (1800, 40), "bl": (20, 1060), "br": (1900, 1060), "center-left": (60, 600)}.items():
    print(name, bg[y, x])

# sample colours from a known content slide frame (Excel slide ~ 480s)
r = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-ss", "480", "-i", SRC, "-frames:v", "1",
                    "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
f = np.frombuffer(r, np.uint8).reshape(H, W, 3)
Image.fromarray(f).save(".bob/tmp/ref_excel.png")
print("card interior", f[420, 1500], "card border row", f[304, 1500], "card border col", f[420, 1162])
print("title px (max in title row)", f[130:190, 110:600].reshape(-1, 3).max(0))
print("eyebrow px (max)", f[85:110, 110:320].reshape(-1, 3).max(0))
print("header text px", f[85:110, 1580:1810].reshape(-1, 3).max(0))
print("progress bar", f[1037, 120], f[1037, 800], f[1037, 1700], "track", f[1037, 1750])
