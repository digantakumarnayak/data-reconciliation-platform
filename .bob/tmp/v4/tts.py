import asyncio, json, subprocess, sys
from pathlib import Path
import numpy as np
import edge_tts, imageio_ffmpeg

sys.path.insert(0, ".bob/tmp/v4")
from content import ORDER, BEATS

ff = imageio_ffmpeg.get_ffmpeg_exe()
OUT = Path(".bob/tmp/v4/audio")
OUT.mkdir(parents=True, exist_ok=True)
VOICE = "en-US-JennyNeural"


async def synth(text, path):
    for attempt in range(4):
        try:
            await edge_tts.Communicate(text, VOICE).save(str(path))
            return
        except Exception as e:  # network hiccup: retry
            print("retry", attempt, type(e).__name__)
            await asyncio.sleep(2)
    raise RuntimeError("tts failed")


def to_wav(mp3, wav):
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(mp3), "-ac", "1", "-ar", "48000", str(wav)], check=True)


def trim(wav):
    raw = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-i", str(wav), "-f", "f32le", "-"], capture_output=True).stdout
    a = np.frombuffer(raw, np.float32)
    idx = np.where(np.abs(a) > 0.01)[0]
    lo, hi = max(0, idx[0] - 2400), min(len(a), idx[-1] + 4800)
    return a[lo:hi]


async def main():
    meta = {}
    for sid in ORDER:
        meta[sid] = []
        for i, (text, k) in enumerate(BEATS[sid]):
            mp3 = OUT / f"{sid}_{i}.mp3"
            wav = OUT / f"{sid}_{i}.wav"
            await synth(text, mp3)
            to_wav(mp3, wav)
            a = trim(wav)
            np.save(OUT / f"{sid}_{i}.npy", a)
            meta[sid].append({"dur": len(a) / 48000, "k": k})
            print(sid, i, round(len(a) / 48000, 2))
    json.dump(meta, open(OUT / "meta.json", "w"))


asyncio.run(main())
