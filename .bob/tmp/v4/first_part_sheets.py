"""Contact sheets of the unchanged first part of v3 (0-477s), one frame per slide, to check for on-screen 'production' wording."""
import subprocess
import imageio_ffmpeg
from PIL import Image, ImageDraw

ff = imageio_ffmpeg.get_ffmpeg_exe()
SRC = "IBM_Reconciliation_Platform_Demo_v3.mp4"
cuts = [0, 8.5, 23.2, 44, 70.5, 106.5, 138.5, 154, 190.5, 225.5, 285.5, 295.5, 320, 335.5, 359.5, 370, 395.5, 411.5, 446.5, 462.5, 477]
times = [round((a + b) / 2 + 1.5, 1) for a, b in zip(cuts[:-1], cuts[1:])]
W, H = 960, 540
per = 6
for s in range(0, len(times), per):
    chunk = times[s:s + per]
    sheet = Image.new("RGB", (W * 2, H * 3))
    for i, t in enumerate(chunk):
        subprocess.run([ff, "-loglevel", "error", "-y", "-ss", str(t), "-i", SRC, "-frames:v", "1",
                        "-vf", f"scale={W}:{H}", ".bob/tmp/v4/seg/tmp.png"], check=True)
        im = Image.open(".bob/tmp/v4/seg/tmp.png").convert("RGB")
        ImageDraw.Draw(im).text((8, 8), f"{t}s", fill=(255, 255, 0))
        sheet.paste(im, ((i % 2) * W, (i // 2) * H))
    sheet.save(f".bob/tmp/v4/seg/first_{s // per}.jpg", quality=88)
    print("sheet", s // per, chunk)
