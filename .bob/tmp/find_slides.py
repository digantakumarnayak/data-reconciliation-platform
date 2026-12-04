import subprocess, sys
import numpy as np
import imageio_ffmpeg

ff = imageio_ffmpeg.get_ffmpeg_exe()
src = sys.argv[1]
# crop the title strip (x 100..1300, y 70..200) at 4 fps, small gray frames
w, h = 600, 65
cmd = [ff, "-hide_banner", "-loglevel", "error", "-i", src,
       "-vf", f"fps=4,crop=1200:130:100:70,scale={w}:{h},format=gray",
       "-f", "rawvideo", "-"]
p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
prev = None
i = 0
last_change = None
while True:
    buf = p.stdout.read(w * h)
    if len(buf) < w * h:
        break
    f = np.frombuffer(buf, np.uint8).astype(np.float32)
    if prev is not None:
        d = np.abs(f - prev).mean()
        if d > 2.0:
            print(f"{i/4:7.2f}s  diff={d:5.2f}")
    prev = f
    i += 1
