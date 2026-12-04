import subprocess
import numpy as np
import imageio_ffmpeg
ff = imageio_ffmpeg.get_ffmpeg_exe()
SRC = "IBM_Reconciliation_Platform_Demo_v3.mp4"
def load(t0, dur, sr=48000):
    raw = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-ss", str(t0), "-t", str(dur), "-i", SRC,
                          "-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768
def db(a): return 20*np.log10(np.sqrt((a**2).mean())+1e-9)
def centroid(a, sr=48000):
    S = np.abs(np.fft.rfft(a * np.hanning(len(a)))); f = np.fft.rfftfreq(len(a), 1/sr)
    return (S*f).sum()/S.sum(), f[np.argmax(S)]
for name, t0, d in [("start 0-0.5", 0, 0.5), ("pause 476.2-477.7", 476.2, 1.5), ("pause 461.6-463.3", 461.7, 1.5), ("pause 466.9-467.7", 466.95, 0.7)]:
    a = load(t0, d)
    print(name, "%.1f dB" % db(a), "centroid/peak Hz", [round(x) for x in centroid(a)])
# end of file
a = load(588, 20)
print("tail len", len(a)/48000)
# speech-only RMS (frames louder than -24 dB) in 100..160
a = load(100, 60)
fr = a[: len(a)//4800*4800].reshape(-1, 4800)
r = 20*np.log10(np.sqrt((fr**2).mean(1))+1e-9)
print("speech frame RMS mean dB", r[r > -24].mean(), "active fraction", (r > -24).mean(), "peak", 20*np.log10(np.abs(a).max()))
words = sum(len(l.split(":",1)[1].split()) for l in open(".bob/tmp/first477_transcript.txt"))
print("recognized words", words)
