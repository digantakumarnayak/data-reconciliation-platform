import subprocess, numpy as np, imageio_ffmpeg
ff = imageio_ffmpeg.get_ffmpeg_exe()
SRC = "IBM_Reconciliation_Platform_Demo_v3.mp4"


def aud(t0, d):
    raw = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-ss", str(t0), "-t", str(d), "-i", SRC,
                          "-vn", "-ac", "1", "-ar", "48000", "-f", "s16le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float64) / 32768


def tone_amp(a, f):
    t = np.arange(len(a)) / 48000
    best = 0
    for ff_ in np.arange(f - 1.0, f + 1.0, 0.1):
        best = max(best, abs((a * np.exp(-2j * np.pi * ff_ * t)).mean() * 2))
    return best


print("t0     rms    A49    A98    A147   A196  (speech windows should show ~0 if drone is transitions-only)")
for t0 in [5, 30, 60, 100, 130, 200, 250, 300, 340, 400, 440, 470, 476.3, 478.5, 490, 520, 545, 553.2, 570, 579.0]:
    a = aud(t0, 1.2)
    print(f"{t0:6.1f} {20*np.log10(np.sqrt((a**2).mean())+1e-9):6.1f} " + " ".join(f"{tone_amp(a, f):.4f}" for f in (49, 98, 147, 196)))
