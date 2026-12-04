import subprocess
import numpy as np
from PIL import Image, ImageFont
import imageio_ffmpeg

ff = imageio_ffmpeg.get_ffmpeg_exe()
SRC = "IBM_Reconciliation_Platform_Demo_v3.mp4"
W, H = 1920, 1080
INTER = ".bob/tmp/v4/inter/extras/ttf/"

im = np.asarray(Image.open(".bob/tmp/v3full/t515.png").convert("RGB")).astype(int)

def brightest(x0, y0, x1, y1):
    reg = im[y0:y1, x0:x1].reshape(-1, 3)
    lum = reg.sum(1)
    return tuple(int(v) for v in reg[lum.argmax()])

print("title", brightest(110, 128, 1160, 190))
print("eyebrow", brightest(110, 85, 320, 110))
print("card title", brightest(1194, 335, 1470, 370))
print("card body", brightest(1194, 380, 1780, 480))
print("card fill", tuple(im[420, 1500]), "border L", tuple(im[420, 1161]), tuple(im[420, 1162]), tuple(im[420, 1163]), "border T", tuple(im[302, 1500]), tuple(im[303, 1500]), tuple(im[304, 1500]))
print("card y-extent: col 1500 transitions")
col = im[:, 1500].sum(1)
for y in range(290, 920):
    if abs(col[y] - col[y-1]) > 6:
        print("  y", y, tuple(im[y-1, 1500]), "->", tuple(im[y, 1500]))
print("panel tab bar", tuple(im[330, 700]), "active tab", tuple(im[320, 140]), "tab text", brightest(145, 330, 390, 350), "inactive text", tuple(im[340, 440]))
print("header blue", tuple(im[390, 300]), "header text", brightest(150, 380, 230, 400))
print("row1 pink", tuple(im[430, 300]), "flag N", brightest(160, 450, 185, 475), "row text", tuple(im[462, 250]))
print("row2 white", tuple(im[535, 300]), "row3", tuple(im[597, 300]), "grid line", [tuple(im[505, x]) for x in (300, 301)], "caption bar", tuple(im[657, 600]), "caption text", tuple(im[657, 400]))
print("panel extent: row 500 left", [ (x, tuple(im[500, x])) for x in range(106, 116)])
print("panel top/bottom", [(y, tuple(im[y, 600])) for y in (300, 302, 304, 306, 684, 686, 688, 690)])

# progress bar rows
for y in range(1030, 1046):
    print("bar y", y, tuple(im[y, 300]), tuple(im[y, 1700]))

# progress bar fill vs time
raw = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-ss", "380", "-t", "205", "-i", SRC,
                      "-vf", "fps=1/5,crop=1920:1:0:1037", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
n = len(raw) // (W * 3)
rows = np.frombuffer(raw, np.uint8)[: n * W * 3].reshape(n, W, 3).astype(int)
print("bar fill extents (t, endx, frac)")
for i in range(n):
    r = rows[i]
    filled = np.where(r[:, 2] > 150)[0]
    filled = filled[(filled >= 108) & (filled <= 1812)]
    if len(filled):
        print("  t=%d end=%d frac=%.3f" % (380 + 5 * i, filled.max(), (filled.max() - 110) / 1700))

# font calibration (target widths measured from the reference frame)
def width(font, text, tracking=0.0):
    return font.getlength(text) + tracking * (len(text) - 1)

for wt in ("Bold", "SemiBold"):
    for size in range(52, 68, 2):
        f = ImageFont.truetype(INTER + f"Inter-{wt}.ttf", size)
        print("title", wt, size, round(width(f, "An Excel audit workbook for every run")), "(target ~1048)")
for size in (28, 30, 32):
    for wt in ("SemiBold", "Bold"):
        f = ImageFont.truetype(INTER + f"Inter-{wt}.ttf", size)
        print("card title", wt, size, round(width(f, "Sized by your data")), "(target ~269)")
for size in (22, 24, 26):
    f = ImageFont.truetype(INTER + "Inter-Regular.ttf", size)
    print("card body", size, round(width(f, "Rows follow the records reconciled; columns follow")), "(target ~581)")
for size in (18, 20, 22):
    f = ImageFont.truetype(INTER + "Inter-Bold.ttf", size)
    print("eyebrow", size, round(width(f, "AUDIT OUTPUT")), "(target 206 incl tracking; 12 chars)")
for size in (24, 26, 28):
    f = ImageFont.truetype(INTER + "Inter-Regular.ttf", size)
    print("thanks", size, round(width(f, "Thank you \u2014 let's talk about your reconciliation landscape.")), "(target ~890)")
