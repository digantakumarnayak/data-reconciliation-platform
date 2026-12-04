import subprocess, sys
import numpy as np
import imageio_ffmpeg

ff = imageio_ffmpeg.get_ffmpeg_exe()
src, t0, dur = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
cmd = [ff, "-hide_banner", "-loglevel", "error", "-ss", str(t0), "-t", str(dur), "-i", src,
       "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]
raw = subprocess.run(cmd, capture_output=True).stdout
a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
step = 8000  # 0.5 s
for i in range(0, len(a) - step + 1, step):
    seg = a[i:i + step]
    rms = 20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-9)
    print(f"{t0 + i/16000:7.1f}s  {rms:6.1f} dB  " + "#" * int(max(0, rms + 60)))
