"""Build the UI/prototype addendum and append it to the existing demo video.

The original in Downloads is never modified; a new merged file is written next to it.
Figures (matched/total) are read from the real UI run captured in presentation/assets.
"""
import asyncio
import json
import re
import subprocess
from pathlib import Path

import edge_tts
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
WORK = HERE / "_addendum"
WORK.mkdir(exist_ok=True)
DL = Path.home() / "Downloads"
SRC = DL / "demo_presentation_with_audio.mp4"
OUT = DL / "demo_presentation_with_audio_and_UI.mp4"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
VOICE = "en-US-AriaNeural"
TARGET_MEAN_DB = -20.2  # mean level of the original narration

W, H = 1920, 1080
BG, HEAD, CARD, EDGE = "#0b1016", "#151a22", "#151a22", "#2a313c"
WHITE, MUTED, BLUE, BADGE_BG = "#f0f6fc", "#8b949e", "#58a4fc", "#12233d"
GREEN, AMBER, PURPLE, RED = "#3fb950", "#d29922", "#bc8cff", "#f85149"


def font(size, bold=False):
    return ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf", size)


def wrap(d, text, f, maxw):
    out, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw:
            cur = t
        else:
            out.append(cur)
            cur = w
    out.append(cur)
    return out


def para(d, x, y, text, f, maxw, fill=MUTED, gap=8):
    for line in wrap(d, text, f, maxw):
        d.text((x, y), line, font=f, fill=fill)
        y += f.size + gap
    return y


def slide(badge, title, subtitle):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 100], fill=HEAD)
    d.line([0, 100, W, 100], fill=EDGE, width=2)
    bw = d.textlength(badge, font=font(20, True)) + 40
    d.rounded_rectangle([60, 28, 60 + bw, 72], radius=10, fill=BADGE_BG, outline=BLUE, width=2)
    d.text((80, 37), badge, font=font(20, True), fill=BLUE)
    d.text((60 + bw + 30, 28), title, font=font(36, True), fill=WHITE)
    d.rounded_rectangle([60, 130, 1860, 1000], radius=16, fill=CARD, outline=EDGE, width=2)
    d.text((90, 158), subtitle, font=font(24), fill=MUTED)
    d.line([90, 200, 1830, 200], fill=EDGE, width=2)
    return img, d


def bullets(d, x, y, items, maxw, lab=30, txt=27):
    for label, text, col in items:
        d.ellipse([x, y + 12, x + 16, y + 28], fill=BLUE)
        d.text((x + 34, y), label, font=font(lab, True), fill=col or WHITE)
        lw = d.textlength(label + "  ", font=font(lab, True))
        # first line continues after the label if it fits, otherwise wraps below
        y = para(d, x + 34, y + lab + 10, text, font(txt), maxw - 34) + 22
    return y


def shot(img, name, crop, box):
    s = Image.open(ASSETS / name).convert("RGB").crop(crop)
    bx, by, bw, bh = box
    r = min(bw / s.width, bh / s.height)
    s = s.resize((int(s.width * r), int(s.height * r)), Image.LANCZOS)
    ImageDraw.Draw(img).rectangle([bx - 3, by - 3, bx + s.width + 3, by + s.height + 3], outline=EDGE, width=3)
    img.paste(s, (bx, by))


status = json.loads((ASSETS / "ui_status.json").read_text(encoding="utf-8"))["status"]
m = re.search(r"matched (\d+) of (\d+)", status)
assert m, "UI status did not contain matched/total"
matched, total = m.group(1), m.group(2)

slides = []  # (image, narration)

# 1 ── Intro ---------------------------------------------------------------------------
img, d = slide("UI WORKBENCH", "The Same Engine, Now With a Web Front End", "Prototype: a browser workbench over the reconciliation engine you have just seen")
d.text((90, 240), "Command line (shown so far)", font=font(30, True), fill=BLUE)
para(d, 90, 290, "Configuration written as YAML files, runs started from a terminal. Suited to developers.", font(26), 800)
d.text((990, 240), "Web workbench (prototype)", font=font(30, True), fill=GREEN)
para(d, 990, 290, "Upload files, pick a strategy and map fields in the browser, then download the Excel result. Suited to business users.", font(26), 800)
d.line([90, 470, 1830, 470], fill=EDGE, width=2)
y = bullets(d, 90, 510, [
    ("Same reconciliation logic.", "The workbench calls the same agents and matching engine, so the logic is not repeated in this section.", None),
    ("What is new.", "How a user sets up and runs a reconciliation without YAML or a terminal.", None),
    ("Status.", "The workbench is a prototype. Scheduler integration and database extraction are planned.", AMBER),
], 1700)
slides.append((img, "So far we have shown the reconciliation engine running from the command line, driven by configuration files. "
    "The same engine is also available through a web front end, the Reconciliation Workbench. It uses the same agents and the same "
    "matching logic, so we will not repeat that. What is new is how a user sets up and runs a reconciliation, without writing YAML "
    "or using a terminal. Please note that the workbench is a prototype."))

# 2 ── Step 1 --------------------------------------------------------------------------
img, d = slide("UI WORKBENCH", "Step 1: Source Files and Layouts", "Source Processing tab")
y = bullets(d, 90, 240, [
    ("Source files.", "Upload two or three CSV files.", None),
    ("Input layout.", "A text file listing each source's fields. It feeds the dropdowns on the next tab.", None),
    ("Output layout.", "Defines the columns of the result workbook.", None),
    ("Column selection.", "Untick any output column. Reconciliation date, match flag and match status are always added.", None),
], 620, 28, 24)
shot(img, "ui_02_sources_layouts.png", (170, 0, 1330, 760), (760, 225, 1070, 740))
slides.append((img, "Step one, source files and layouts. The user uploads two or three CSV files. Then an input layout text file, "
    "which lists the fields of each source and feeds the dropdowns on the next tab, and an output layout file, which defines the columns "
    "of the result. Any output column can be unticked. The reconciliation date, the match flag, and the match status and reason are always added."))

# 3 ── Step 2 --------------------------------------------------------------------------
img, d = slide("UI WORKBENCH", "Step 2: Matching Configuration", "Matching Configuration tab")
y = bullets(d, 90, 240, [
    ("Strategy.", "Hierarchical, composite, fuzzy, hybrid, or no-key LLM.", None),
    ("Matching key.", "Map the key across sources. Here: employee_email, staff_email, user_email as a fuzzy primary key.", None),
    ("Comparison fields.", "Amount, date, category and department, each with its own match type.", None),
    ("Save.", "Writes a client configuration file, the same kind the command line uses.", None),
], 620, 28, 24)
shot(img, "ui_03_config.png", (170, 250, 1330, 1000), (760, 225, 1070, 740))
slides.append((img, "Step two, matching configuration. The user picks the strategy: hierarchical, composite, fuzzy, hybrid, or no-key LLM. "
    "The field dropdowns are filled from the input layout. Here the email fields of the three systems are mapped as a fuzzy primary key, "
    "and amount, date, category and department are added as comparison fields. Saving writes a client configuration file, "
    "the same kind of file the command line uses."))

# 4 ── Step 3 --------------------------------------------------------------------------
img, d = slide("UI WORKBENCH", "Step 3: Run and Download", "Source Processing tab")
y = bullets(d, 90, 240, [
    ("Start processing.", "One click runs the saved configuration on the uploaded files.", None),
    ("Result.", f"The workbench reports: matched {matched} of {total} records on the fuzzy test data.", GREEN),
    ("Same outcome.", f"Running the same fuzzy test data from the command line also matched {matched} of {total}.", None),
    ("Download.", "The Excel workbook comes back in the layout the user defined.", None),
], 620, 28, 24)
shot(img, "ui_04_result.png", (170, 1270, 1330, 1970), (760, 225, 1070, 740))
slides.append((img, f"Step three, run and download. One click runs the saved configuration on the uploaded files. For the fuzzy test data, "
    f"the workbench reports that it matched {matched} of {total} records. Running the same data from the command line also matched {matched} of {total}. "
    "The Excel workbook is then available for download, in the layout the user defined."))

# 5 ── What it adds -------------------------------------------------------------------
img, d = slide("UI WORKBENCH", "What the Workbench Adds", "Access to the existing engine for non-developers")
bullets(d, 90, 240, [
    ("No YAML, no terminal.", "Strategy, keys and comparison fields are set with dropdowns and saved as configuration.", None),
    ("Layout-driven setup.", "Field lists come from the input layout, reducing typing mistakes.", None),
    ("Output on the user's terms.", "The output layout and column selection decide what the result workbook contains.", None),
    ("Hybrid and LLM strategies.", "When chosen, the page asks for an LLM API key. This build offers Groq.", None),
    ("One engine.", "Command line and workbench share the same agents, so behaviour stays consistent.", None),
], 1700, 30, 27)
slides.append((img, "What the workbench adds is access. Business users can set the strategy, the keys and the comparison fields with dropdowns, "
    "and these are saved as configuration. Field lists come from the input layout, which reduces typing mistakes. The output layout and the column "
    "selection decide what the result workbook contains. When the hybrid or LLM strategies are chosen, the page asks for an LLM API key; "
    "this build offers Groq. And because command line and workbench share the same agents, behaviour stays consistent."))

# 6 ── Prototype status ---------------------------------------------------------------
img, d = slide("PROTOTYPE STATUS", "Where the Workbench Stands Today", "A working prototype, not yet a production product")
d.text((90, 240), "Working in the prototype", font=font(32, True), fill=GREEN)
bullets(d, 90, 300, [
    ("Run a reconciliation.", "Upload, configure, run and download, as just shown.", None),
    ("Five strategies.", "Selectable in the browser.", None),
    ("Layouts and columns.", "Input and output layouts, output column selection.", None),
], 800, 28, 25)
d.text((990, 240), "Not yet in the prototype", font=font(32, True), fill=AMBER)
bullets(d, 990, 300, [
    ("Source types.", "CSV files only. No database extraction yet.", None),
    ("Scheduling.", "Runs are started by hand. No scheduler integration yet.", None),
    ("Access and history.", "No user login. Download links are kept in memory and lost on restart.", None),
], 800, 28, 25)
slides.append((img, "Here is where the workbench stands today. It works for the core flow: upload, configure, run, and download, with five strategies, "
    "layouts, and output column selection. It is a prototype, so some things are not there yet. Sources are CSV files only. "
    "There is no scheduler integration, so runs are started by hand. And there is no user login, and download links are kept in memory, so they are lost when the app restarts."))

# 7 ── Roadmap -----------------------------------------------------------------------
img, d = slide("ROADMAP", "Planned Next Steps", "Planned, not yet delivered")
cards = [
    ("Scheduler integration", PURPLE, "Integrate the workbench and engine with different schedulers, so reconciliations run automatically at set times instead of being started by hand."),
    ("Database extraction", BLUE, "Add features to extract source data directly from databases for reconciliation, in addition to uploaded files."),
]
x = 90
for h, col, body in cards:
    d.rounded_rectangle([x, 250, x + 840, 640], radius=14, fill=BG, outline=EDGE, width=2)
    d.rectangle([x, 250, x + 8, 640], fill=col)
    d.text((x + 36, 280), h, font=font(34, True), fill=col)
    para(d, x + 36, 345, body, font(28), 770)
    x += 900
d.text((90, 700), "Together", font=font(30, True), fill=WHITE)
para(d, 90, 750, "Reconciliation that can run unattended, from the source systems to the result workbook, without manual file handling.", font(28), 1700)
slides.append((img, "Looking ahead, two features are planned. First, integration with different schedulers, so reconciliations run automatically "
    "at set times instead of being started by hand. Second, features to extract source data directly from databases for reconciliation, "
    "in addition to uploaded files. Together, these make reconciliation possible without manual file handling."))

# 8 ── Summary -----------------------------------------------------------------------
img, d = slide("SUMMARY", "Engine Demonstrated, Workbench in Prototype", "What this demonstration showed")
bullets(d, 90, 240, [
    ("Engine.", "Demonstrated end to end from the command line, including fuzzy matching and Excel audit reports.", None),
    ("Workbench.", "A prototype browser front end over the same engine: upload, configure, run, download.", AMBER),
    ("Planned.", "Scheduler integration and database extraction.", PURPLE),
    ("Next.", "Feedback on the prototype will guide what is built first.", None),
], 1700, 32, 28)
slides.append((img, "To summarise, the reconciliation engine has been demonstrated end to end from the command line, including fuzzy matching "
    "and Excel audit reports. The workbench is a prototype front end over the same engine. Scheduler integration and database extraction are planned. "
    "Your feedback on the prototype will guide what we build first. Thank you."))


# ── encode ----------------------------------------------------------------------------
async def tts(text, path):
    await edge_tts.Communicate(text, VOICE, rate="-4%").save(str(path))


def probe(path, *args):
    return subprocess.run([FFMPEG, "-hide_banner", "-i", str(path), *args], capture_output=True, text=True).stderr


def duration(path):
    mm = re.search(r"Duration: (\d+):(\d+):([\d.]+)", probe(path))
    return int(mm[1]) * 3600 + int(mm[2]) * 60 + float(mm[3])


def mean_db(path):
    mm = re.search(r"mean_volume: (-?[\d.]+) dB", probe(path, "-af", "volumedetect", "-f", "null", "NUL"))
    return float(mm[1])


segs = []
for i, (im, narr) in enumerate(slides, 1):
    png, mp3, seg = WORK / f"s{i:02d}.png", WORK / f"s{i:02d}.mp3", WORK / f"s{i:02d}.mp4"
    im.save(png)
    asyncio.run(tts(narr, mp3))
    gain = TARGET_MEAN_DB - mean_db(mp3)
    dur = duration(mp3) + 1.0
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-loop", "1", "-framerate", "8", "-i", str(png), "-i", str(mp3),
                    "-af", f"volume={gain:.1f}dB,alimiter=limit=0.97,aresample=22050,apad=pad_dur=1.0",
                    "-t", f"{dur:.2f}", "-r", "8", "-c:v", "libx264", "-profile:v", "baseline", "-pix_fmt", "yuv420p",
                    "-g", "16", "-c:a", "aac", "-b:a", "89k", "-ar", "22050", "-ac", "1", str(seg)], check=True)
    segs.append(seg)
    print(f"slide {i}: {dur:5.1f}s  gain {gain:+.1f} dB")

assert SRC.exists(), SRC
lst = WORK / "list.txt"
lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in [SRC, *segs]), encoding="utf-8")
subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                "-movflags", "+faststart", str(OUT)], check=True)
print("original :", f"{duration(SRC):.1f}s")
print("addendum :", f"{sum(duration(s) for s in segs):.1f}s")
print("merged   :", f"{duration(OUT):.1f}s ->", OUT)
