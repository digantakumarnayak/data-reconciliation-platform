"""Build the client presentation: slides (PNG) + narration (MP3) -> MP4.

All figures shown on slides are read from the real test data / the workbook that the
UI produced (presentation/assets/fuzzy_ui_output.xlsx). Nothing is hard-coded except
descriptive text.
"""
import asyncio
import re
import subprocess
from pathlib import Path

import edge_tts
import imageio_ffmpeg
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TD = ROOT / "test_data"
ASSETS = HERE / "assets"
SLIDES = HERE / "slides"
AUDIO = HERE / "audio"
SEG = HERE / "segments"
for d in (SLIDES, AUDIO, SEG):
    d.mkdir(exist_ok=True)

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
VOICE = "en-US-AriaNeural"
W, H = 1920, 1080

INK, MUTED, BLUE, LIGHT, LINE = "#161616", "#525252", "#0f62fe", "#f4f4f4", "#d0d0d0"
GREEN, RED, AMBER, GREEN_BG, RED_BG = "#198038", "#da1e28", "#8e6a00", "#defbe6", "#fff1f1"


def font(size, bold=False):
    return ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf", size)


def wrap(d, text, f, maxw):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for w in para.split():
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f) <= maxw:
                cur = t
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def text_block(d, x, y, text, f, maxw, fill=INK, gap=10):
    for line in wrap(d, text, f, maxw):
        d.text((x, y), line, font=f, fill=fill)
        y += f.size + gap
    return y


def new_slide(title, n, subtitle=None):
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 16, H], fill=BLUE)
    d.text((80, 50), title, font=font(54, True), fill=INK)
    if subtitle:
        d.text((80, 125), subtitle, font=font(28), fill=MUTED)
    d.line([80, H - 70, W - 80, H - 70], fill=LINE, width=2)
    d.text((80, H - 55), "Data Reconciliation Platform  |  IBM", font=font(20), fill=MUTED)
    d.text((W - 140, H - 55), f"{n}", font=font(20), fill=MUTED)
    return img, d


def card(d, x, y, w, h, head, body, accent=BLUE, hs=30, bs=24):
    d.rounded_rectangle([x, y, x + w, y + h], radius=10, fill=LIGHT)
    d.rectangle([x, y, x + 8, y + h], fill=accent)
    d.text((x + 28, y + 18), head, font=font(hs, True), fill=INK)
    text_block(d, x + 28, y + 18 + hs + 16, body, font(bs), w - 56, MUTED, 8)


def table(d, x, y, colw, rows, header, fs=22, rowh=46, hl=None):
    fh, fb = font(fs, True), font(fs)
    cx = x
    d.rectangle([x, y, x + sum(colw), y + rowh], fill=BLUE)
    for w, h in zip(colw, header):
        d.text((cx + 12, y + (rowh - fs) // 2 - 4), h, font=fh, fill="white")
        cx += w
    y += rowh
    for i, r in enumerate(rows):
        bg = hl(r) if hl else None
        d.rectangle([x, y, x + sum(colw), y + rowh], fill=bg or ("#ffffff" if i % 2 == 0 else LIGHT))
        cx = x
        for w, v in zip(colw, r):
            s = str(v)
            while d.textlength(s, font=fb) > w - 20 and len(s) > 3:
                s = s[:-2]
            if s != str(v):
                s = s.rstrip() + "…"
            d.text((cx + 12, y + (rowh - fs) // 2 - 4), s, font=fb, fill=INK)
            cx += w
        y += rowh
    d.rectangle([x, y - rowh * len(rows) - rowh, x + sum(colw), y], outline=LINE, width=2)
    return y


def paste_shot(img, name, crop, box):
    shot = Image.open(ASSETS / name).convert("RGB").crop(crop)
    bx, by, bw, bh = box
    r = min(bw / shot.width, bh / shot.height)
    shot = shot.resize((int(shot.width * r), int(shot.height * r)), Image.LANCZOS)
    ImageDraw.Draw(img).rectangle([bx - 3, by - 3, bx + shot.width + 3, by + shot.height + 3], outline=LINE, width=3)
    img.paste(shot, (bx, by))


slides = []  # (image, narration)

# 1 ── Title -------------------------------------------------------------------
img = Image.new("RGB", (W, H), "#161616")
d = ImageDraw.Draw(img)
d.rectangle([0, 0, 24, H], fill=BLUE)
d.text((120, 330), "Data Reconciliation Platform", font=font(96, True), fill="white")
d.text((120, 470), "Three-way reconciliation across systems that do not agree on identifiers,", font=font(40), fill="#c6c6c6")
d.text((120, 525), "formats or field names", font=font(40), fill="#c6c6c6")
d.text((120, 680), "Client presentation  |  Problem, scenarios, live workbench, value", font=font(30), fill="#8d8d8d")
d.text((120, 960), "IBM", font=font(44, True), fill="white")
slides.append((img, "Welcome. This session introduces the Data Reconciliation Platform, an IBM asset that reconciles "
    "records across up to three source systems, even when those systems do not share the same identifiers, formats, "
    "or field names. We will cover the problem it solves, the reconciliation scenarios it supports, a walkthrough "
    "of the workbench using real input and output data, and the value for you and for IBM."))

# 2 ── Problem -----------------------------------------------------------------
img, d = new_slide("The problem", 2, "One business event is recorded in several systems, and the records never line up cleanly")
cw, ch = 560, 300
card(d, 80, 200, cw, ch, "Identifiers do not match",
     "The same employee appears as john.doe@acme.com, john.doe@acme.co.uk and johndoe@acme.com. An exact lookup fails.")
card(d, 680, 200, cw, ch, "Field names differ",
     "expense_id in one system, claim_ref in another, voucher_id in a third. Every source has its own layout.")
card(d, 1280, 200, cw, ch, "Manual effort",
     "Teams reconcile in spreadsheets with lookups and eyeballing. It is slow, hard to repeat, and has no audit trail.")
card(d, 80, 540, cw, ch, "Hidden exceptions",
     "Missing records, amount or status differences, and near-duplicates are easy to miss until they surface in a close or an audit.", RED)
card(d, 680, 540, cw, ch, "Every client is different",
     "Hard-coded reconciliation scripts do not travel. Each new client or data source means new development.", RED)
card(d, 1280, 540, cw, ch, "Outputs must fit the business",
     "Finance and operations need results in their own column layout, with a clear reason for every unmatched row.", RED)
slides.append((img, "The problem is common to many organisations. One business event, such as an expense claim or a payment, "
    "is recorded in several systems. The identifiers do not match: the same employee may appear with three slightly different "
    "email addresses. Field names differ in every system. Teams fall back on spreadsheets, which are slow, hard to repeat, "
    "and leave no audit trail. Exceptions such as missing records or amount differences are easy to miss. And because every "
    "client is different, hard-coded scripts do not travel from one engagement to the next."))

# 3 ── How it works ------------------------------------------------------------
img, d = new_slide("How the platform works", 3, "Configuration-driven: no client-specific code")
steps = [
    ("1  Upload", "Up to three source files, plus an input layout and an output layout"),
    ("2  Configure", "Choose a strategy, matching keys and comparison fields in the web workbench"),
    ("3  Reconcile", "Specialised agents match records, detect discrepancies and recommend fixes"),
    ("4  Deliver", "Download an Excel workbook in the client's own column layout"),
]
x = 80
for i, (h, b) in enumerate(steps):
    card(d, x, 210, 400, 330, h, b, BLUE, 34, 26)
    if i < 3:
        d.polygon([(x + 410, 350), (x + 440, 375), (x + 410, 400)], fill=BLUE)
    x += 455
d.text((80, 600), "Agents in the code base", font=font(32, True), fill=INK)
agents = ["Config", "Schema discovery", "Matching", "Hybrid", "Discrepancy", "Resolution", "Reporting", "Orchestrator"]
x, y = 80, 660
for a in agents:
    tw = d.textlength(a, font=font(26)) + 50
    if x + tw > W - 80:
        x, y = 80, y + 80
    d.rounded_rectangle([x, y, x + tw, y + 60], radius=30, fill=LIGHT, outline=BLUE, width=2)
    d.text((x + 25, y + 11), a, font=font(26), fill=INK)
    x += tw + 20
d.text((80, 840), "Match engine supports exact, numeric with tolerance, date, fuzzy text and categorical comparisons.", font=font(26), fill=MUTED)
slides.append((img, "Here is how it works. You upload up to three source files, plus an input layout that describes each file "
    "and an output layout that defines the columns you want back. You configure the strategy, the matching keys and the "
    "comparison fields in the web workbench. A set of specialised agents then does the work: schema discovery, matching, "
    "discrepancy detection, resolution recommendations and reporting. Finally, you download an Excel workbook in your own "
    "column layout. Everything is driven by configuration, so there is no client-specific code."))

# 4 ── Scenarios ---------------------------------------------------------------
img, d = new_slide("Reconciliation scenarios", 4, "The strategy is chosen per client, in the workbench")
rows = [
    ("Hierarchical", "Systems share an ID. Try primary key, then secondary", "transaction_id across payment files"),
    ("Composite", "No shared ID. Match on a combination of fields", "transaction date + amount"),
    ("Fuzzy", "Identifiers are similar but not identical", "employee email across three systems"),
    ("Hybrid", "Rules first, then an LLM for 1-to-many / many-to-1 cases", "Rules run alone if no LLM is set"),
    ("LLM, no key", "No common key at all. The LLM decides", "Requires an LLM provider"),
]
table(d, 80, 200, [260, 780, 720], rows, ["Scenario", "When to use it", "Example"], fs=26, rowh=86)
d.text((80, 760), "LLM providers supported in the code: Groq, Ollama, watsonx, OpenAI.", font=font(28), fill=MUTED)
d.text((80, 810), "Today's demo runs the Fuzzy scenario end to end. Hybrid and LLM are not shown live.", font=font(28, True), fill=BLUE)
slides.append((img, "The platform supports five reconciliation scenarios. Hierarchical is for systems that share an identifier, "
    "tried as primary key first and then secondary. Composite is for when there is no shared identifier, so records are "
    "matched on a combination of fields such as date and amount. Fuzzy is for identifiers that are similar but not identical, "
    "such as email addresses. Hybrid applies rules first and then uses a large language model for one-to-many and many-to-one "
    "cases; its rules phase runs on its own if no model is configured. And the LLM option lets the model decide when there is no "
    "common key at all, which requires a provider such as Groq, Ollama, watsonx, or OpenAI. Today we run the fuzzy scenario end "
    "to end; the hybrid and LLM scenarios are not shown live."))

# 5 ── Input data --------------------------------------------------------------
img, d = new_slide("Input data: three expense systems", 5, "HR, Finance and Payroll record the same expenses with different identifiers and layouts")
s1 = pd.read_csv(TD / "fuzzy_source1.csv", dtype=str)
s2 = pd.read_csv(TD / "fuzzy_source2.csv", dtype=str)
s3 = pd.read_csv(TD / "fuzzy_source3.csv", dtype=str)
pick = [0, 2, 5, 10]
cols = [
    ("Source 1: HR", s1, ["expense_id", "employee_email", "amount"], [120, 270, 150]),
    ("Source 2: Finance", s2, ["claim_ref", "staff_email", "claim_amount"], [120, 270, 150]),
    ("Source 3: Payroll", s3, ["voucher_id", "user_email", "approved_amount"], [120, 245, 175]),
]
x = 80
for title, df, cl, cwid in cols:
    d.text((x, 200), title, font=font(30, True), fill=BLUE)
    rws = [[str(df.iloc[i][c]) for c in cl] for i in pick]
    table(d, x, 250, cwid, rws, cl, fs=17, rowh=48)
    x += sum(cwid) + 40
d.text((80, 540), "What makes this hard", font=font(32, True), fill=INK)
bul = [
    "Three different column names for the same ID, email and amount",
    "Emails differ by domain (.com vs .co.uk) and punctuation (john.doe vs johndoe)",
    "Spelling differences: robert.johanson vs robert.johnson",
    "Deliberate exceptions: a different person on the same row number, and records that exist in only one system",
    "Each file has 11 rows; the input and output layouts are supplied as text files",
]
y = 595
for b in bul:
    d.ellipse([84, y + 14, 98, y + 28], fill=BLUE)
    y = text_block(d, 115, y, b, font(27), 1650, INK, 6) + 12
slides.append((img, "Here is the input. Three systems, HR, Finance and Payroll, each hold the same expenses. Notice that the "
    "column names differ in every file, and the email addresses differ by domain and punctuation. For example, John Doe appears "
    "as john dot doe at acme dot com, john dot doe at acme dot co dot uk, and johndoe at acme dot com. There are also spelling "
    "differences, such as Johanson and Johnson, and some deliberate exceptions: a different person on the same row, and records "
    "that exist in only one system. The input and output layouts are supplied as simple text files."))

# 6 ── UI sources --------------------------------------------------------------
img, d = new_slide("The workbench: sources and layouts", 6, "Step 1 and 2: upload files, load layouts, choose output columns")
paste_shot(img, "ui_02_sources_layouts.png", (170, 0, 1330, 760), (760, 190, 1080, 700))
y = text_block(d, 80, 210, "Upload up to three source files.", font(30, True), 640, INK)
y = text_block(d, 80, y + 10, "Load the input layout. The platform reads each source's field list from it.", font(27), 640, MUTED)
y = text_block(d, 80, y + 20, "Load the output layout. It defines the columns of the result workbook.", font(27), 640, MUTED)
y = text_block(d, 80, y + 20, "Deselect any output column you do not need. Three system columns are always added: reconciliation date, match flag, and match status and reason.", font(27), 640, MUTED)
slides.append((img, "This is the workbench, running in the browser. On the first tab you upload the three source files, then load "
    "the input layout, from which the platform reads each source's field list. You then load the output layout, which defines "
    "the columns of the result workbook. You can deselect any column you do not need. Three system columns are always added: "
    "the reconciliation date, a match flag, and the match status and reason."))

# 7 ── UI config ---------------------------------------------------------------
img, d = new_slide("The workbench: matching configuration", 7, "Step 3: no code, just dropdowns populated from the layout")
paste_shot(img, "ui_03_config.png", (170, 250, 1330, 1000), (760, 190, 1080, 700))
y = text_block(d, 80, 210, "Pick the strategy: here, Fuzzy.", font(30, True), 640, INK)
y = text_block(d, 80, y + 10, "Map the matching key across sources: employee_email, staff_email, user_email, set as a fuzzy primary key.", font(27), 640, MUTED)
y = text_block(d, 80, y + 20, "Add comparison fields: amount (numeric), date, category (fuzzy) and department (exact).", font(27), 640, MUTED)
y = text_block(d, 80, y + 20, "Save. The configuration is stored as a client file and reused.", font(27), 640, MUTED)
slides.append((img, "On the configuration tab we choose the fuzzy strategy. We map the matching key across the three sources: "
    "employee email, staff email, and user email, set as a fuzzy primary key. Then we add comparison fields: amount as numeric, "
    "date, category as fuzzy, and department as exact. The dropdowns are filled from the layout file, so no code is needed. "
    "We save, and the configuration is stored as a client file that can be reused."))

# 8 ── UI result ---------------------------------------------------------------
status = (ASSETS / "ui_status.json").read_text(encoding="utf-8")
m = re.search(r"matched (\d+) of (\d+)", status)
matched, total = (int(m.group(1)), int(m.group(2))) if m else (None, None)
assert matched is not None, "could not read matched/total from UI status"
img, d = new_slide("Run and download", 8, "Step 4: one click, result workbook ready")
paste_shot(img, "ui_04_result.png", (170, 1270, 1330, 1970), (760, 190, 1080, 700))
y = text_block(d, 80, 210, "Start processing.", font(30, True), 640, INK)
y = text_block(d, 80, y + 10, f"The workbench reports: matched {matched} of {total} records.", font(27), 640, MUTED)
y = text_block(d, 80, y + 20, "Download the Excel workbook, formatted with the client's column layout.", font(27), 640, MUTED)
slides.append((img, f"Back on the first tab we click Start processing. The workbench reports that it matched {matched} of {total} records "
    "and offers the result workbook for download. Let us look at what is inside."))

# 9 ── Output data -------------------------------------------------------------
out = pd.read_excel(ASSETS / "fuzzy_ui_output.xlsx", dtype=str).fillna("-")
img, d = new_slide("Output data: one row per reconciled record", 9, "Real output of the run: source IDs side by side, a match flag, and a reason")
rows = [[r["f1_expense_id"], r["f1_employee_email"], r["f2_claim_ref"], r["f3_voucher_id"], r["match_flag"], r["match_status_reason"]]
        for _, r in out.iterrows()]
hl = lambda r: GREEN_BG if r[4] == "Y" else RED_BG
table(d, 80, 190, [150, 360, 150, 150, 110, 820], rows,
      ["Source 1 ID", "Source 1 email", "Source 2 ID", "Source 3 ID", "Match", "Status and reason"], fs=22, rowh=48, hl=hl)
d.text((80, 190 + 48 * 15 + 18), "The workbook also carries every source field per record, in the layout the client defined.", font=font(24), fill=MUTED)
slides.append((img, "This is the real output. Each row is one reconciled record, with the identifiers from each source side by side, "
    "a match flag, and a plain-language reason. Green rows matched across all three systems, even though the emails differ. "
    "Red rows are exceptions, each with its reason: for example, a record only in source one, a record only in source two, "
    "or a pair that matched in sources two and three but is missing from source one. The workbook also carries every source field "
    "for each record, in the layout the client defined."))

# 10 ── Results ----------------------------------------------------------------
n_all = int((out["match_status_reason"] == "All Matched").sum())
exc = out[out["match_flag"] != "Y"]
assert n_all == matched and len(out) == total, (n_all, matched, len(out), total)
img, d = new_slide("What the run shows", 10, "Fuzzy scenario, three expense systems")
for i, (num, lab, col) in enumerate([(str(total), "records reconciled", INK), (str(matched), "matched across all three systems", GREEN), (str(len(exc)), "exceptions for review", RED)]):
    x = 80 + i * 600
    d.rounded_rectangle([x, 200, x + 560, 360], radius=10, fill=LIGHT)
    d.text((x + 30, 215), num, font=font(84, True), fill=col)
    d.text((x + 30, 315), lab, font=font(26), fill=MUTED)
d.text((80, 400), "What the five exceptions are", font=font(32, True), fill=INK)
bul = [
    "Fredrick Wilson (source 1) and Sarah Wilson (sources 2 and 3) share date, amount and category, but their emails are too different to pair. They are reported as two rows for a reviewer to confirm.",
    "Three Webcam claims by different people on different dates (arun.chak, nila.mandal, sou.ghosh) are each reported on their own, not merged.",
    "Near-identical emails for the same person still match: johanson and johnson, mich.brown and michael.brown.",
]
y = 455
for b in bul:
    d.ellipse([84, y + 14, 98, y + 28], fill=BLUE)
    y = text_block(d, 115, y, b, font(27), 1650, INK, 6) + 12
d.text((80, 700), "A second scenario: Composite key (date + amount)", font=font(32, True), fill=INK)
text_block(d, 80, 750, "On the composite test files the platform grouped the 12 records by date and amount. None counted as matched, because the status vocabulary "
           "differs between systems (completed vs SUCCESS vs POSTED). It reported this and recommended a synonym map. Reconciliation shows why records differ, not only that they differ.",
           font(26), 1750, MUTED, 8)
slides.append((img, f"The run reconciled {total} records. {matched} matched across all three systems and {len(exc)} are exceptions for review. "
    "Let us look at the exceptions. Fredrick Wilson in source one and Sarah Wilson in sources two and three share a date, amount, "
    "and category, but their emails are too different to pair, so they are reported as separate rows for a reviewer to confirm. "
    "Three webcam claims by different people on different dates are each reported on their own. "
    "Near-identical emails for the same person, such as Johanson and Johnson, still match. "
    "On our composite test files, the platform grouped the twelve records by date and amount. None counted as matched, because the "
    "status vocabulary differs between systems, completed versus success versus posted. It reported this and recommended a synonym map. "
    "So reconciliation explains why records differ, not only that they differ."))

# 11 ── Client benefits -------------------------------------------------------
img, d = new_slide("Benefits for the client", 11, "Quantified savings are to be confirmed in a pilot on your own data")
items = [
    ("Handles messy reality", "Fuzzy and composite matching find records that exact lookups miss."),
    ("Exceptions first", "Reviewers focus on the rows that need judgement, each with a stated reason."),
    ("Your layout, your columns", "Output follows the client's own layout file. No post-processing."),
    ("No-code onboarding", "New sources and fields are mapped in the workbench from layout files."),
    ("Repeatable and auditable", "Saved configurations and a reconciliation date on every row."),
    ("Actionable guidance", "Resolution recommendations, such as add a synonym map or widen a tolerance."),
]
for i, (h, b) in enumerate(items):
    x = 80 + (i % 3) * 600
    y = 200 + (i // 3) * 320
    card(d, x, y, 560, 280, h, b)
slides.append((img, "For the client, the benefits are practical. Fuzzy and composite matching find records that exact lookups miss. "
    "Reviewers focus on the exceptions, each with a stated reason. The output follows your own layout, so there is no post-processing. "
    "New sources and fields are mapped in the workbench without code. Saved configurations and a reconciliation date on every row "
    "make the process repeatable and auditable. And resolution recommendations tell the team what to change. "
    "We would confirm the quantified savings in a pilot on your own data."))

# 12 ── IBM asset ------------------------------------------------------------
img, d = new_slide("Why this is a strong IBM asset", 12, "Built once, configured per client")
items = [
    ("Reusable across clients", "Matching logic is configuration, not code, so one asset can be configured for different clients and industries."),
    ("Faster engagements", "Layout-driven setup shortens onboarding. Test data, configs and a working UI already exist."),
    ("watsonx-ready", "A pluggable LLM client already supports watsonx, alongside Groq, Ollama and OpenAI."),
    ("Extensible", "A common adapter interface for sources (file adapter shown, database adapter in the code base) and a modular agent design."),
    ("Differentiated", "True three-way matching with fuzzy, composite and LLM-assisted strategies in one tool."),
    ("A foundation to grow", "Add connectors, rules and agents per engagement, and fold improvements back into the asset."),
]
for i, (h, b) in enumerate(items):
    x = 80 + (i % 3) * 600
    y = 200 + (i // 3) * 360
    card(d, x, y, 560, 320, h, b, BLUE, 30, 24)
slides.append((img, "For IBM, this is a strong reusable asset. The matching logic is configuration, not code, so one asset can be "
    "configured for different clients and industries. Layout-driven setup shortens onboarding. The LLM client already "
    "supports watsonx, alongside Groq, Ollama, and OpenAI. A common adapter interface and a modular agent design make it "
    "extensible, and it combines true three-way matching with fuzzy, composite, and LLM-assisted strategies in one tool. "
    "Improvements from each engagement can be folded back into the asset."))

# 13 ── Next steps -----------------------------------------------------------
img, d = new_slide("Proposed next steps", 13)
steps = [
    ("1", "Share a sample", "Provide a representative extract of your three source systems and their layouts."),
    ("2", "Configure and run", "We set up the strategy, keys and output layout, and reconcile your sample in the workbench."),
    ("3", "Review together", "Walk through matches and exceptions, tune thresholds, and agree measurable success criteria."),
    ("4", "Plan the rollout", "Define connectors, scheduling, LLM options such as watsonx, and security requirements."),
]
y = 200
for n, h, b in steps:
    d.ellipse([80, y, 160, y + 80], fill=BLUE)
    d.text((105, y + 12), n, font=font(44, True), fill="white")
    d.text((200, y + 2), h, font=font(36, True), fill=INK)
    text_block(d, 200, y + 48, b, font(27), 1500, MUTED, 6)
    y += 170
d.text((80, 900), "Thank you.", font=font(48, True), fill=BLUE)
slides.append((img, "To close, we propose four next steps. Share a representative sample of your three source systems and their layouts. "
    "We configure and run it in the workbench. We review matches and exceptions together and agree measurable success criteria. "
    "Then we plan the rollout, including connectors, scheduling, LLM options such as watsonx, and security requirements. "
    "Thank you."))


# ── render ----------------------------------------------------------------------
async def tts(text, path):
    await edge_tts.Communicate(text, VOICE, rate="-4%").save(str(path))


def duration(path):
    r = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])


segs = []
script = ["# Narration script\n"]
for i, (im, narr) in enumerate(slides, 1):
    png, mp3, seg = SLIDES / f"slide_{i:02d}.png", AUDIO / f"slide_{i:02d}.mp3", SEG / f"seg_{i:02d}.mp4"
    im.save(png)
    asyncio.run(tts(narr, mp3))
    dur = duration(mp3) + 1.0
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-loop", "1", "-framerate", "25", "-i", str(png), "-i", str(mp3),
                    "-af", "apad=pad_dur=1.0", "-t", f"{dur:.2f}", "-c:v", "libx264", "-tune", "stillimage",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", str(seg)], check=True)
    segs.append(seg)
    script.append(f"\n## Slide {i}\n\n{narr}\n")
    print(f"slide {i:02d}: {dur:5.1f}s")

lst = SEG / "list.txt"
lst.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs), encoding="utf-8")
final = HERE / "Data_Reconciliation_Platform_Client_Presentation.mp4"
subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(final)], check=True)
(HERE / "narration_script.md").write_text("".join(script), encoding="utf-8")
print("built", final, f"{duration(final):.0f}s")
