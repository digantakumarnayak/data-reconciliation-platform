"""Assemble IBM_Reconciliation_Platform_Demo_v4.mp4.

0 - 477.0 s : v3 unchanged (re-encoded once, visually identical)
477.0 s ->  : new Excel section + closing slide, rendered here (no 'production ready' wording)
Run from the repository root.
"""
import json
import math
import subprocess
import sys
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image

sys.path.insert(0, ".bob/tmp/v4")
from content import ORDER, BEATS

FF = imageio_ffmpeg.get_ffmpeg_exe()
FPS, W, H, SR = 30, 1920, 1080, 48000
CUT = 477.0
SRC = "IBM_Reconciliation_Platform_Demo_v3.mp4"
OUT = "IBM_Reconciliation_Platform_Demo_v4.mp4"
AUD, ST = Path(".bob/tmp/v4/audio"), Path(".bob/tmp/v4/states")
NEW_WAV = Path(".bob/tmp/v4/new_audio.wav")

LEAD, GAP, HOLD, FO, FI, XF = 0.85, 0.40, 0.90, 0.45, 0.50, 0.40
BAR0, BAR1 = 0.8326, 0.9576          # v3's progress bar fill at the cut, and where it ends

# ---------------------------------------------------------------- narration
beats = {sid: [np.load(AUD / f"{sid}_{i}.npy") for i in range(len(BEATS[sid]))] for sid in ORDER}
allsp = np.concatenate([b for sid in ORDER for b in beats[sid]])
fr = allsp[: len(allsp) // 4800 * 4800].reshape(-1, 4800)
act = np.sqrt((fr ** 2).mean(1)) > 0.02
GAIN = 0.144 / np.sqrt((fr[act] ** 2).mean())      # v3 speech: active rms 0.144
print("speech gain %.2f, peak after gain %.2f" % (GAIN, np.abs(allsp).max() * GAIN))

# ----------------------------------------------------------------- timeline
slides, T = [], 0.0
for sid in ORDER:
    t, bstarts = T + LEAD, []
    for b in beats[sid]:
        bstarts.append(t)
        t += len(b) / SR + GAP
    last_end = bstarts[-1] + len(beats[sid][-1]) / SR
    fo = 1.0 if sid == "closing" else FO
    F = last_end + (2.2 if sid == "closing" else HOLD)
    slides.append(dict(sid=sid, T=T, F=F, Tn=F + fo, fo=fo, bstarts=bstarts))
    T = F + fo
N = int(math.ceil((T + 0.4) * FPS))
TOTAL = N / FPS
for s in slides:
    print("%-9s T=%7.2f  F=%7.2f  beats@%s" % (s["sid"], s["T"], s["F"], [round(x, 1) for x in s["bstarts"]]))
print("new section: %.1fs, %d frames; full video %.1fs" % (TOTAL, N, CUT + TOTAL))

for s in slides:
    sid = s["sid"]
    cur = 0 if (ST / f"{sid}_0.png").exists() else BEATS[sid][0][1]
    s["init"], s["sw"] = cur, []
    for bs, (_, k) in zip(s["bstarts"], BEATS[sid]):
        if k != cur:
            s["sw"].append((bs - 0.1, k, cur))
            cur = k
F_REVIEW = [s for s in slides if s["sid"] == "review"][0]["F"]

# -------------------------------------------------------------------- audio
def v3_audio(t0, d):
    raw = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-ss", str(t0), "-t", str(d), "-i", SRC,
                          "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float64) / 32768


# the transition drone in v3 is a stack of 49 Hz harmonics: fit it just before the cut and continue it
FIT0 = 0.75
seg = v3_audio(CUT - FIT0, FIT0)
tt = np.arange(len(seg)) / SR - FIT0
HARM = [49.0 * n for n in range(1, 7)]
M = np.column_stack([f(2 * np.pi * h * tt) for h in HARM for f in (np.cos, np.sin)])
coef, *_ = np.linalg.lstsq(M, seg, rcond=None)
print("drone fit: explains %.0f%% of the energy before the cut" % (100 * (1 - ((seg - M @ coef) ** 2).sum() / (seg ** 2).sum())))


def drone(t):
    out = np.zeros_like(t)
    for i, h in enumerate(HARM):
        out += coef[2 * i] * np.cos(2 * np.pi * h * t) + coef[2 * i + 1] * np.sin(2 * np.pi * h * t)
    return out


def ramp(t, a, b):
    return np.clip((t - a) / (b - a), 0, 1)


n_samp = N * (SR // FPS)
tgrid = np.arange(n_samp) / SR
mix = np.zeros(n_samp)
env = np.zeros(n_samp)
for i, s in enumerate(slides):
    Tk = s["T"]
    if i == 0:
        e = 1 - ramp(tgrid, 1.0, 1.7)
    else:
        e = ramp(tgrid, Tk - 1.0, Tk - 0.5) * (1 - ramp(tgrid, Tk + 1.0, Tk + 1.7))
    env = np.maximum(env, e)
mix += drone(tgrid) * env

for s in slides:
    for bs, b in zip(s["bstarts"], beats[s["sid"]]):
        b = b.astype(np.float64) * GAIN
        n = min(480, len(b) // 4)
        b[:n] *= np.linspace(0, 1, n)
        b[-n:] *= np.linspace(1, 0, n)
        i0 = int(round(bs * SR))
        mix[i0:i0 + len(b)] += b[: n_samp - i0]
peak = np.abs(mix).max()
print("mix peak %.2f" % peak)
if peak > 0.8:   # soft knee: only samples above 0.8 are touched (about 0.04% of them)
    m_ = np.abs(mix)
    over = m_ > 0.8
    mix[over] = np.sign(mix[over]) * (0.8 + 0.18 * np.tanh((m_[over] - 0.8) / 0.18))
with wave.open(str(NEW_WAV), "wb") as wf:
    wf.setnchannels(1)
    wf.setsampwidth(2)
    wf.setframerate(SR)
    wf.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())

# -------------------------------------------------------------------- video
_cache = {}


def state(sid, k):
    key = (sid, k)
    if key not in _cache:
        _cache[key] = np.asarray(Image.open(ST / f"{sid}_{k}.png").convert("RGB"))
    return _cache[key]


def sm(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


GRAD = np.stack([np.linspace(a, b, 1700) for a, b in zip((58, 187, 244), (136, 136, 243))], 1).astype(np.uint8)
TRACK = np.array((26, 30, 45), np.uint8)


def slide_at(t):
    for s in slides:
        if s["T"] <= t < s["Tn"]:
            return s
    return slides[-1]


def frame(t):
    s = slide_at(t)
    sid = s["sid"]
    k, blend = s["init"], None
    for ts, knew, kprev in s["sw"]:
        if t >= ts:
            k = knew
            if t < ts + XF:
                blend = (kprev, knew, sm((t - ts) / XF))
    if blend:
        a, b, w = blend
        img = (state(sid, a).astype(np.float32) * (1 - w) + state(sid, b).astype(np.float32) * w + 0.5).astype(np.uint8)
    else:
        img = state(sid, k).copy()
    if sid != "closing":
        p = BAR0 + (BAR1 - BAR0) * min(max(t / F_REVIEW, 0), 1)
        n = int(round(p * 1700))
        row = np.empty((1700, 3), np.uint8)
        row[:] = TRACK
        row[:n] = GRAD[:n]
        img[1036:1040, 110:1810] = row
    m = 1.0
    if t < s["T"] + FI:
        m = sm((t - s["T"]) / FI)
    elif t > s["F"]:
        m = 1 - sm((t - s["F"]) / s["fo"])
    if m < 1.0:
        img = ((img.astype(np.uint16) * int(m * 256)) >> 8).astype(np.uint8)
    return img


if __name__ == "__main__":
    if "--audio-only" in sys.argv:
        sys.exit(0)
    fc = (
        "[0:v]setsar=1,format=yuv420p[v0];"
        "[1:v]setsar=1,format=yuv420p[v1];"
        f"[0:a]aresample={SR},aformat=channel_layouts=mono,atrim=end={CUT},apad=whole_dur={CUT}[a0];"
        f"[2:a]aresample={SR},aformat=channel_layouts=mono[a1];"
        "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]"
    )
    cmd = [FF, "-hide_banner", "-loglevel", "error", "-y",
           "-t", str(CUT), "-i", SRC,
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(NEW_WAV),
           "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", OUT]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(N):
        proc.stdin.write(frame(i / FPS).tobytes())
        if i % 300 == 0:
            print("frame", i, "/", N, flush=True)
    proc.stdin.close()
    print("exit", proc.wait())
