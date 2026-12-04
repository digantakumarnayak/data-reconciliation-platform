import subprocess
import numpy as np
from PIL import Image
import imageio_ffmpeg
ff = imageio_ffmpeg.get_ffmpeg_exe()
SRC = "IBM_Reconciliation_Platform_Demo_v3.mp4"
W, H = 1920, 1080
raw = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-ss", "50", "-t", "420", "-i", SRC,
       "-vf", "fps=1/4", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
n = len(raw) // (W * H * 3)
fr = np.frombuffer(raw, np.uint8)[: n * W * H * 3].reshape(n, H, W, 3)
# drop fade frames (very dark overall)
keep = [i for i in range(n) if fr[i].mean() > 14]
print("frames", n, "kept", len(keep))
bg = np.empty((H, W, 3), np.uint8)
for y in range(0, H, 60):
    bg[y:y+60] = np.percentile(fr[keep, y:y+60], 8, axis=0).astype(np.uint8)
Image.fromarray(bg).save(".bob/tmp/bg_clean.png")
