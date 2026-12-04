import subprocess, sys, glob
import numpy as np
import imageio_ffmpeg
ff = imageio_ffmpeg.get_ffmpeg_exe()

def load(path, t0=None, dur=None):
    cmd = [ff, "-hide_banner", "-loglevel", "error"]
    if t0 is not None:
        cmd += ["-ss", str(t0), "-t", str(dur)]
    cmd += ["-i", path, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.int16).astype(np.float32) / 32768

def f0stats(a):
    peak = np.abs(a).max()
    a = a / peak * 0.5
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
    f = np.array(f0s)
    return np.percentile(f, [10, 50, 90]).round(0), len(f)

def spec(a):
    a = a / np.abs(a).max()
    S = np.abs(np.fft.rfft(a[: len(a)//512*512].reshape(-1, 512) * np.hanning(512), axis=1)).mean(0)
    bands = [S[i:i+16].mean() for i in range(0, 256, 16)]
    b = np.log(np.array(bands) + 1e-6)
    return b - b.mean()

orig = load("IBM_Reconciliation_Platform_Demo_v3.mp4", 100, 40)
print("orig", f0stats(orig))
so = spec(orig)
for p in sorted(glob.glob(".bob/tmp/voice/*.mp3")):
    a = load(p)
    print(p, f0stats(a), "dur %.1fs" % (len(a)/16000), "spec dist %.2f" % np.abs(spec(a) - so).mean())
