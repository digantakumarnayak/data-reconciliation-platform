import subprocess, numpy as np, imageio_ffmpeg
from PIL import Image, ImageDraw
ff = imageio_ffmpeg.get_ffmpeg_exe()
V3, V4 = "IBM_Reconciliation_Platform_Demo_v3.mp4", "IBM_Reconciliation_Platform_Demo_v4.mp4"

info = subprocess.run([ff, "-hide_banner", "-i", V4], capture_output=True, text=True).stderr
for ln in info.splitlines():
    if "Duration" in ln or "Stream" in ln:
        print(ln.strip())


def frame(src, t):
    raw = subprocess.run([ff, "-loglevel", "error", "-ss", str(t), "-i", src, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(1080, 1920, 3).astype(float)


print("\nfirst part identical to v3 (mean abs pixel diff, 0-255):")
for t in (3, 60, 200, 300, 440, 470, 476.5):
    print(f"  t={t:6.1f}  diff={np.abs(frame(V3, t) - frame(V4, t)).mean():.2f}")


def audio(src, t0, d):
    raw = subprocess.run([ff, "-loglevel", "error", "-ss", str(t0), "-t", str(d), "-i", src, "-vn", "-ac", "1", "-ar", "48000", "-f", "s16le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(float) / 32768


print("\naudio first part identical (rms of difference vs signal rms):")
for t in (10, 200, 470):
    a, b = audio(V3, t, 3), audio(V4, t, 3)
    print(f"  t={t}  signal_rms={np.sqrt((a**2).mean()):.4f}  diff_rms={np.sqrt(((a-b)**2).mean()):.4f}")

print("\nspeech level, v3 vs new section (active-frame rms):")
for name, src, t0 in (("v3 speech", V3, 100), ("v4 new  ", V4, 500), ("v4 new  ", V4, 640), ("v4 closing", V4, 480 + 290)):
    a = audio(src, t0, 30)
    fr = a[: len(a) // 4800 * 4800].reshape(-1, 4800)
    r = np.sqrt((fr ** 2).mean(1)); act = r > 0.02
    print(f"  {name} @ {t0}: active rms {np.sqrt((fr[act]**2).mean()):.3f}  peak {np.abs(a).max():.2f}")

# contact sheet of one frame per new slide + seam
times = [470, 476.8, 477.4, 480 + 30, 480 + 70, 477 + 110, 477 + 150, 477 + 185, 477 + 230, 477 + 265, 477 + 285, 477 + 300, 785 - 5]
W, H = 640, 360
sheet = Image.new("RGB", (W * 3, H * 5))
for i, t in enumerate(times):
    im = Image.fromarray(frame(V4, t).astype(np.uint8)).resize((W, H), Image.LANCZOS)
    ImageDraw.Draw(im).text((6, 6), f"{t:.1f}s", fill=(255, 255, 0))
    sheet.paste(im, ((i % 3) * W, (i // 3) * H))
sheet.save(".bob/tmp/v4/seg/v4_contact.jpg", quality=88)
print("\ncontact sheet saved")
