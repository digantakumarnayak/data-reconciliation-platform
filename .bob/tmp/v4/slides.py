"""Slide renderer for the extended section of the demo video (v4).

All coordinates are in 1920x1080 space; drawing happens at 2x and is downsampled.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, S = 1920, 1080, 2
WORK = Path(".bob/tmp/v4")
INTER = WORK / "inter/extras/ttf"

TITLE = (240, 246, 255)
EYEBROW = (150, 218, 250)
BODY = (184, 193, 216)
MUTED = (137, 148, 175)
CARD_FILL = (22, 29, 52)
CARD_BORDER = (44, 50, 71)
TERM_FILL = (8, 12, 27)
ACCENT = (59, 130, 246)
GREEN = (66, 190, 101)
AMBER = (241, 194, 27)
INK = (30, 34, 48)
GRID = (214, 219, 228)
BLUE = (15, 98, 254)


@lru_cache(None)
def font(weight, size):
    return ImageFont.truetype(str(INTER / f"Inter-{weight}.ttf"), int(round(size * S)))


@lru_cache(None)
def mono(size):
    return ImageFont.truetype(r"C:\Windows\Fonts\consola.ttf", int(round(size * S)))


# ---------------------------------------------------------------- background
def _blur1d(a, sigma, axis):
    r = int(3 * sigma)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    pad = [(0, 0)] * a.ndim
    pad[axis] = (r, r)
    ap = np.pad(a, pad)
    out = np.zeros_like(a)
    n = a.shape[axis]
    for i, w in enumerate(k):
        sl = [slice(None)] * a.ndim
        sl[axis] = slice(i, i + n)
        out += w * ap[tuple(sl)]
    return out


def build_bg():
    """Clean slide background: smooth glow from the original deck + faint grid; header logo kept."""
    path = WORK / "bg.png"
    if path.exists():
        return Image.open(path).convert("RGB")
    src = np.asarray(Image.open(".bob/tmp/bg_clean.png").convert("RGB")).astype(np.float32)
    mask = np.ones((H, W), np.float32)
    for x0, y0, x1, y1 in [(100, 60, 1400, 225), (100, 280, 1840, 950), (90, 1020, 1840, 1056), (1400, 130, 1840, 280)]:
        mask[y0:y1, x0:x1] = 0
    s = 8
    small = src.reshape(H // s, s, W // s, s, 3).mean((1, 3))
    m = mask.reshape(H // s, s, W // s, s).min((1, 3))
    num = small * m[..., None]
    for ax in (0, 1):
        num = _blur1d(num, 10, ax)
    den = m.copy()
    for ax in (0, 1):
        den = _blur1d(den, 10, ax)
    fill = num / np.maximum(den[..., None], 1e-4)
    fill = np.clip(fill, 0, 255).astype(np.uint8)
    up = np.asarray(Image.fromarray(fill).resize((W, H), Image.BICUBIC)).astype(np.float32)
    hm = np.zeros((H, W), np.float32)
    hm[50:135, 1400:1840] = 1
    hm = np.asarray(Image.fromarray((hm * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))).astype(np.float32) / 255
    out = up * (1 - hm[..., None]) + src * hm[..., None]
    out[:, ::64, :] += 1.8
    out[::64, :, :] += 1.8
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(path)
    return Image.open(path).convert("RGB")


_BG = None


def bg():
    global _BG
    if _BG is None:
        _BG = build_bg()
    return _BG


# ------------------------------------------------------------------ helpers
def text(d, xy, s, f, fill, anchor="ls", tracking=0.0):
    x, y = xy
    if not tracking:
        d.text((x * S, y * S), s, font=f, fill=fill, anchor=anchor)
        return
    cx = x * S
    for ch in s:
        d.text((cx, y * S), ch, font=f, fill=fill, anchor="ls")
        cx += f.getlength(ch) + tracking * S


def rrect(d, box, r, fill=None, outline=None, width=1, corners=None):
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0 * S, y0 * S, x1 * S - 1, y1 * S - 1], radius=r * S, fill=fill,
                        outline=outline, width=int(width * S), corners=corners)


def rect(d, box, fill):
    x0, y0, x1, y1 = box
    d.rectangle([x0 * S, y0 * S, x1 * S - 1, y1 * S - 1], fill=fill)


def hline(d, x0, x1, y, color, w=1):
    d.line([(x0 * S, y * S), (x1 * S, y * S)], fill=color, width=int(w * S))


def vline(d, x, y0, y1, color, w=1):
    d.line([(x * S, y0 * S), (x * S, y1 * S)], fill=color, width=int(w * S))


def dot(d, cx, cy, r, fill):
    d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=fill)


def chevron(d, cx, cy, size, color, w=3):
    d.line([((cx - size / 2) * S, (cy - size) * S), ((cx + size / 2) * S, cy * S),
            ((cx - size / 2) * S, (cy + size) * S)], fill=color, width=int(w * S), joint="curve")


def wrap(s, f, maxw):
    words, lines, cur = s.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if f.getlength(t) <= maxw * S:
            cur = t
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def card_height(body, w, tsize=30, bsize=24, lh=None):
    lh = lh or round(bsize * 1.45)
    n = len(wrap(body, font("Regular", bsize), w - 64))
    return 28 + tsize + 16 + bsize + (n - 1) * lh + 28


def card(d, x, y, w, title, body, tsize=30, bsize=24, lh=None, h=None):
    lh = lh or round(bsize * 1.45)
    lines = wrap(body, font("Regular", bsize), w - 64)
    hh = h or card_height(body, w, tsize, bsize, lh)
    rrect(d, (x, y, x + w, y + hh), 24, CARD_FILL, CARD_BORDER, 1)
    text(d, (x + 32, y + 28 + tsize), title, font("SemiBold", tsize), (243, 250, 255))
    by = y + 28 + tsize + 16 + bsize
    for i, ln in enumerate(lines):
        text(d, (x + 32, by + i * lh), ln, font("Regular", bsize), BODY)
    return hh


def stack_cards(d, x, y, w, items, gap=22, **kw):
    for title, body in items:
        y += card(d, x, y, w, title, body, **kw) + gap
    return y


def row_cards(d, x, y, total_w, items, gap=24, **kw):
    n = len(items)
    w = (total_w - gap * (n - 1)) / n
    hs = [card_height(b, w, kw.get("tsize", 30), kw.get("bsize", 24), kw.get("lh")) for _, b in items]
    h = max(hs)
    for i, (t, b) in enumerate(items):
        card(d, x + i * (w + gap), y, w, t, b, h=h, **kw)
    return y + h


def new_slide(eyebrow, title):
    im = bg().resize((W * S, H * S), Image.BICUBIC).convert("RGB")
    d = ImageDraw.Draw(im)
    text(d, (110, 106), eyebrow, font("Bold", 22), EYEBROW, tracking=3.6)
    text(d, (110, 178), title, font("Bold", 56), TITLE)
    return im, d


def finish(im):
    return im.resize((W, H), Image.LANCZOS)


def cell(d, x, y, w, h, s, f, fill, align="l", pad=14):
    cy = y + h / 2 + f.size / S * 0.35
    if align == "c":
        text(d, (x + w / 2, cy), s, f, fill, anchor="ms")
    else:
        text(d, (x + pad, cy), s, f, fill)


def sheet_tabs(d, x, y, w, h, active, other, caption=None):
    rrect(d, (x, y, x + w, y + h), 18, (223, 231, 238), corners=(False, False, True, True))
    rect(d, (x, y, x + w, y + 20), (223, 231, 238))
    f = font("SemiBold", 17)
    tw = f.getlength(active) / S + 36
    rrect(d, (x + 16, y + 6, x + 16 + tw, y + h - 6), 10, (255, 255, 255))
    text(d, (x + 34, y + h / 2 + 6), active, f, (22, 101, 52))
    if other:
        text(d, (x + 16 + tw + 22, y + h / 2 + 6), other, font("Regular", 17), (96, 105, 122))
    if caption:
        text(d, (x + w - 20, y + h / 2 + 6), caption, font("Regular", 16), (96, 105, 122), anchor="rs")


# -------------------------------------------------------------------- slides
def s_excel_overview():
    im, d = new_slide("AUDIT OUTPUT", "An Excel audit workbook for every run")
    px, py, pw, ph = 110, 290, 1020, 510
    rrect(d, (px, py, px + pw, py + ph), 24, TERM_FILL, CARD_BORDER, 1)
    text(d, (px + 34, py + 56), "output/HIERARCHICAL_reconciliation_<timestamp>.xlsx", mono(22), (240, 180, 60))
    rrect(d, (px + 34, py + 86, px + 34 + 296, py + 130), 12, (255, 255, 255))
    text(d, (px + 34 + 148, py + 116), "Reconciliation_Results", font("SemiBold", 20), (22, 101, 52), anchor="ms")
    rrect(d, (px + 34 + 308, py + 86, px + 34 + 308 + 140, py + 130), 12, (36, 44, 70))
    text(d, (px + 34 + 378, py + 116), "Summary", font("Regular", 20), MUTED, anchor="ms")
    bands = [
        ("A \u2013 F", "Run result", "Record #, date, match flag, confidence, status, key values", 190, (78, 141, 255)),
        ("G \u2013 M", "Source 1", "7 fields, using Source 1's own column names", 205, (8, 189, 186)),
        ("N \u2013 S", "Source 2", "6 fields, using Source 2's own column names", 175, (190, 149, 255)),
        ("T \u2013 Z", "Source 3", "7 fields, using Source 3's own column names", 205, (255, 131, 192)),
        ("AA", "Details", "Discrepancy details in plain text", 165, (241, 194, 27)),
    ]
    bx, by = px + 34, py + 168
    for rng, ttl, body, bw, col in bands:
        rrect(d, (bx, by, bx + bw, by + 250), 14, (18, 25, 48), CARD_BORDER, 1)
        rrect(d, (bx, by, bx + bw, by + 10), 5, col)
        text(d, (bx + 16, by + 62), rng, font("Bold", 30), (255, 255, 255))
        text(d, (bx + 16, by + 100), ttl, font("SemiBold", 22), col)
        for i, ln in enumerate(wrap(body, font("Regular", 18), bw - 32)):
            text(d, (bx + 16, by + 134 + i * 26), ln, font("Regular", 18), BODY)
        bx += bw + 6
    text(d, (px + 34, py + ph - 30), "27 columns \u00d7 105 rows in this demo run", font("Regular", 20), MUTED)
    stack_cards(d, 1162, 290, 648, [
        ("One file per run", "The file name carries the strategy and a timestamp, so earlier runs are never overwritten."),
        ("Sized by your data", "Rows follow the records reconciled and columns follow the fields you configure. This demo run: 105 rows \u00d7 27 columns."),
        ("Easy to review", "Blue header row. Match Flag turns red for N and green for Y, so problems stand out at a glance."),
    ])
    return finish(im)


def s_excel_sheet():
    im, d = new_slide("AUDIT OUTPUT \u00b7 RECONCILIATION_RESULTS", "Sheet 1: every record on one row")
    x0, y0, w = 110, 236, 1700
    cols = [("A", "Record #", 90), ("B", "reconciliation_date", 170), ("C", "Match Flag", 110),
            ("D", "Confidence Score", 160), ("E", "Match Status", 180), ("F", "Key Values", 270),
            ("G\u2013Z", "Source fields", 190), ("AA", "Discrepancy Details", 530)]
    rows = [
        ("1", "2026-11-26", "N", "70.83%", "Value Mismatch", "account_number=ACC101",
         "status: (S1=completed, S2=SUCCESS, S3=COMPLETE); merchant: (S1=Amazon, S2=Amazon.com, S3=Amazon)"),
        ("3", "2026-11-26", "N", "82.60%", "Value Mismatch", "account_number=ACC103",
         "amount: (S1=75.25, S2=75.30, S3=75.25); merchant: (S1=Target, S2=Target Corp, S3=Target)"),
        ("63", "2026-11-26", "Y", "100.00%", "Matched", "account_number=ACC163", ""),
        ("101", "2026-11-26", "N", "0.00%", "Missing Record", "account_number=ACC_COMP_X", ""),
    ]
    lh_, hh_, rh_, th_ = 34, 56, 84, 46
    total = lh_ + hh_ + rh_ * len(rows) + th_
    rrect(d, (x0, y0, x0 + w, y0 + total), 18, (255, 255, 255))
    rrect(d, (x0, y0, x0 + w, y0 + lh_), 18, (238, 241, 246), corners=(True, True, False, False))
    rect(d, (x0, y0 + 18, x0 + w, y0 + lh_), (238, 241, 246))
    rect(d, (x0, y0 + lh_, x0 + w, y0 + lh_ + hh_), BLUE)
    xs = [x0]
    for _, _, cw in cols:
        xs.append(xs[-1] + cw)
    for i, (letter, name, cw) in enumerate(cols):
        cell(d, xs[i], y0, cw, lh_, letter, font("SemiBold", 15), (96, 105, 122), align="c")
        cell(d, xs[i], y0 + lh_, cw, hh_, name, font("Bold", 16), (255, 255, 255))
        if i:
            vline(d, xs[i], y0, y0 + lh_, GRID)
            vline(d, xs[i], y0 + lh_, y0 + lh_ + hh_, (74, 135, 255))
    yy = y0 + lh_ + hh_
    for r in rows:
        hline(d, x0, x0 + w, yy, GRID)
        vals = list(r[:6]) + ["\u2026", r[6]]
        for i, (_, _, cw) in enumerate(cols):
            v = vals[i]
            if i == 2:
                bgc, fg = ((252, 232, 230), (197, 34, 31)) if v == "N" else ((230, 244, 234), (19, 115, 51))
                rect(d, (xs[i] + 1, yy + 1, xs[i] + cw, yy + rh_), bgc)
                cell(d, xs[i], yy, cw, rh_, v, font("Bold", 20), fg, align="c")
            elif i == 6:
                cell(d, xs[i], yy, cw, rh_, v, font("Regular", 20), (130, 138, 155), align="c")
            elif i == 7:
                lines = wrap(v, font("Regular", 16), cw - 28) if v else []
                for k, ln in enumerate(lines):
                    text(d, (xs[i] + 14, yy + rh_ / 2 + 5 + (k - (len(lines) - 1) / 2) * 23), ln, font("Regular", 16), INK)
            else:
                cell(d, xs[i], yy, cw, rh_, v, font("Regular", 17), INK)
            if i:
                vline(d, xs[i], yy, yy + rh_, GRID)
        yy += rh_
    sheet_tabs(d, x0, yy, w, th_, "Reconciliation_Results", "Summary", "4 of 105 rows shown")
    row_cards(d, 110, y0 + total + 30, 1700, [
        ("Match Flag", "Y when every compared field agrees. N when anything differs, including a record missing from a source."),
        ("Confidence Score", "Shows how closely the sources agree: 100% is a clean match, 0% means the record exists in only one source."),
        ("Discrepancy Details", "Names each field that differs and shows what every source holds, so the evidence is in the row."),
    ], tsize=28, bsize=22)
    return finish(im)


def s_excel_sources():
    im, d = new_slide("AUDIT OUTPUT \u00b7 SOURCE COLUMNS", "Reading one record across three sources")
    x0, y0, w = 110, 250, 1007
    cw = [170, 279, 279, 279]
    head = ["Field", "Source 1", "Source 2", "Source 3"]
    rows = [
        ("Transaction ID", ["TXN001"] * 3, ["Source1_transaction_id", "Source2_txn_id", "Source3_trans_id"], False),
        ("Date", ["2026-01-01"] * 3, ["Source1_txn_date", "Source2_transaction_date", "Source3_trans_date"], False),
        ("Amount", ["100.00"] * 3, ["Source1_amount", "Source2_transaction_amount", "Source3_amt"], False),
        ("Status", ["completed", "SUCCESS", "COMPLETE"], ["Source1_status", "Source2_transaction_status", "Source3_status_code"], True),
        ("Merchant", ["Amazon", "Amazon.com", "Amazon"], ["Source1_merchant", "Source2_merchant_name", "Source3_merchant_desc"], True),
        ("Account", ["ACC101"] * 3, ["Source1_account_number", "Source2_acct_num", "Source3_account_ref"], False),
    ]
    hh_, rh_, th_ = 50, 76, 48
    total = hh_ + rh_ * len(rows) + th_
    rrect(d, (x0, y0, x0 + w, y0 + total), 18, (255, 255, 255))
    rrect(d, (x0, y0, x0 + w, y0 + hh_), 18, BLUE, corners=(True, True, False, False))
    xs = [x0]
    for c in cw:
        xs.append(xs[-1] + c)
    for i, hname in enumerate(head):
        cell(d, xs[i], y0, cw[i], hh_, hname, font("Bold", 18), (255, 255, 255))
        if i:
            vline(d, xs[i], y0, y0 + hh_, (74, 135, 255))
    yy = y0 + hh_
    for name, vals, cols_, bad in rows:
        hline(d, x0, x0 + w, yy, GRID)
        for i in range(4):
            if bad and i:
                rect(d, (xs[i] + 1, yy + 1, xs[i] + cw[i], yy + rh_), (252, 232, 230))
            if i == 0:
                cell(d, xs[0], yy, cw[0], rh_, name, font("Bold", 18), INK)
            else:
                col = (197, 34, 31) if bad else INK
                text(d, (xs[i] + 14, yy + 34), vals[i - 1], font("Bold" if bad else "SemiBold", 22), col)
                text(d, (xs[i] + 14, yy + 58), cols_[i - 1], font("Regular", 14), (110, 118, 135))
            if i:
                vline(d, xs[i], yy, yy + rh_, GRID)
        yy += rh_
    sheet_tabs(d, x0, yy, w, th_, "Reconciliation_Results", None,
               "Record 1 \u00b7 ACC101 \u00b7 70.83% \u00b7 Value Mismatch")
    stack_cards(d, 1162, 250, 648, [
        ("Own column names, one row", "Each source keeps its own names, such as status, transaction_status and status_code. The workbook lines them up on one row."),
        ("Why 70.83%?", "Record 1's status and merchant read differently across the three systems. Every other field agrees."),
        ("Missing in a source?", "Record 101 exists only in Source 1. The Source 2 and 3 columns stay empty and the status reads Missing Record at 0.00%."),
    ])
    return finish(im)


def s_excel_summary():
    im, d = new_slide("AUDIT OUTPUT \u00b7 SUMMARY SHEET", "The Summary sheet: the run at a glance")
    x0, y0, w = 110, 240, 1007
    rows = [("Client Name", "Auto Discovery Client"), ("Strategy Mode", "HIERARCHICAL"),
            ("Execution Date & Time", "2026-11-26 10:29:47"), ("Total Records", "105"),
            ("Matched Records", "4"), ("Discrepant Records", "101"), ("Match Rate", "3.81%"),
            ("Category: multi_field_mismatch", "70"), ("Category: single_field_mismatch:merchant", "14"),
            ("Category: single_field_mismatch:status", "11"), ("Category: matched", "4"),
            ("Category: single_field_mismatch:amount", "1"), ("Category: missing_record", "5"),
            ("Discrepancy Field: merchant", "81"), ("Discrepancy Field: status", "77"),
            ("Discrepancy Field: amount", "19")]
    hh_, rh_, th_ = 46, 38, 44
    total = hh_ + rh_ * len(rows) + th_
    mw = 600
    rrect(d, (x0, y0, x0 + w, y0 + total), 18, (255, 255, 255))
    rrect(d, (x0, y0, x0 + w, y0 + hh_), 18, BLUE, corners=(True, True, False, False))
    cell(d, x0, y0, mw, hh_, "Metric", font("Bold", 18), (255, 255, 255))
    cell(d, x0 + mw, y0, w - mw, hh_, "Value", font("Bold", 18), (255, 255, 255))
    vline(d, x0 + mw, y0, y0 + hh_, (74, 135, 255))
    yy = y0 + hh_
    for k, v in rows:
        hline(d, x0, x0 + w, yy, GRID)
        cell(d, x0, yy, mw, rh_, k, font("Bold", 17), INK)
        cell(d, x0 + mw, yy, w - mw, rh_, v, font("Regular", 17), INK)
        vline(d, x0 + mw, yy, yy + rh_, GRID)
        yy += rh_
    sheet_tabs(d, x0, yy, w, th_, "Summary", None, "Sheet 2 of 2")
    stack_cards(d, 1162, 240, 648, [
        ("Run identity", "Client, strategy and execution time are stamped on every workbook for the audit trail."),
        ("Headline counts", "Total, matched and discrepant records plus the match rate. Here: 105, 4, 101 and 3.81%."),
        ("Where the problems are", "Counts by category and by field. Merchant (81), status (77) and amount (19) show what to fix first."),
    ])
    return finish(im)


def s_orchestration():
    im, d = new_slide("ORCHESTRATION", "One orchestrator runs the whole pipeline")
    rrect(d, (110, 252, 1810, 354), 22, (16, 36, 84), ACCENT, 2)
    text(d, (146, 303), "OrchestratorAgent", font("Bold", 32), (255, 255, 255))
    text(d, (146, 338), "Loads the config \u00b7 checks whether an LLM is available \u00b7 builds the matching components \u00b7 calls each stage in order",
         font("Regular", 20), (170, 195, 240))
    stages = [("Load config", "ConfigAgent", "Validates the YAML"),
              ("Read sources", "Data adapters", "CSV files or databases"),
              ("Match records", "Matching engine", "Exact, composite or fuzzy"),
              ("Find differences", "DiscrepancyAgent", "Per-field mismatch types"),
              ("Recommend fixes", "ResolutionAgent", "LLM advice or rule-based"),
              ("Write workbook", "ReportingAgent", "Styled Excel audit file")]
    for i, (t, a, n) in enumerate(stages):
        x, y = 110 + i * 292, 412
        vline(d, x + 120, 354, y, ACCENT, 2)
        rrect(d, (x, y, x + 240, y + 190), 20, CARD_FILL, CARD_BORDER, 1)
        dot(d, x + 38, y + 40, 17, ACCENT)
        text(d, (x + 38, y + 47), str(i + 1), font("Bold", 20), (255, 255, 255), anchor="ms")
        text(d, (x + 20, y + 106), t, font("SemiBold", 23), (243, 250, 255))
        text(d, (x + 20, y + 136), a, font("Regular", 18), EYEBROW)
        text(d, (x + 20, y + 164), n, font("Regular", 18), MUTED)
        if i < 5:
            chevron(d, x + 266, y + 95, 9, (110, 150, 230), 3)
    rrect(d, (110, 640, 1810, 750), 20, (13, 19, 40), (84, 92, 120), 1)
    text(d, (146, 676), "ONE-TIME SETUP", font("Bold", 16), AMBER, tracking=3)
    for i, ln in enumerate(wrap("SchemaDiscoveryAgent drafts the YAML from headers and sample rows, a person reviews it, and the saved *_discovered.yaml is reused by every run.",
                                font("Regular", 22), 1630)):
        text(d, (146, 714 + i * 30), ln, font("Regular", 22), BODY)
    row_cards(d, 110, 782, 1700, [
        ("No prompts mid-run", "The pipeline never waits for input, so the same command runs attended or unattended."),
        ("Works without an LLM", "Matching and discrepancy detection are rule-based. Without a model, fix advice falls back to rules."),
        ("One config per run", "The YAML names the sources, keys, fields and tolerances, so a new client needs no new code."),
    ], tsize=28, bsize=22)
    return finish(im)


def s_automation():
    im, d = new_slide("AUTOMATION", "Three ways to run it without a person")
    gap, cw_ = 28, (1700 - 56) / 3
    cols = [
        ("1 \u00b7 COMMAND LINE", "One command, one config",
         ["python backend/scripts/", "  run_reconciliation.py", "  config/<client>.yaml"],
         "Any scheduler can call it: cron, Windows Task Scheduler, a pipeline job or an enterprise scheduler."),
        ("2 \u00b7 CRON WRAPPER", "scripts/run_fuzzy.sh",
         ["# example: nightly at 02:00", "0 2 * * *  scripts/run_fuzzy.sh"],
         "Sets the environment explicitly, writes a timestamped log and takes a lock, so a new run is skipped while the last one is still going."),
        ("3 \u00b7 WEB WORKBENCH", "FastAPI job endpoints",
         ["POST /api/jobs/run", "GET  /api/jobs/download/{job_id}"],
         "Upload the sources, save the config, run the job and download the workbook, from the UI or from another system."),
    ]
    for i, (lab, ttl, code, body) in enumerate(cols):
        x, y = 110 + i * (cw_ + gap), 252
        rrect(d, (x, y, x + cw_, y + 470), 24, CARD_FILL, CARD_BORDER, 1)
        text(d, (x + 32, y + 50), lab, font("Bold", 16), EYEBROW, tracking=3)
        text(d, (x + 32, y + 92), ttl, font("SemiBold", 28), (243, 250, 255))
        ch = 40 + 30 * len(code)
        rrect(d, (x + 28, y + 118, x + cw_ - 28, y + 118 + ch), 14, TERM_FILL, (40, 46, 66), 1)
        for k, ln in enumerate(code):
            c = (130, 140, 165) if ln.startswith("#") else (120, 220, 160)
            text(d, (x + 46, y + 156 + k * 30), ln, mono(17), c)
        for k, ln in enumerate(wrap(body, font("Regular", 22), cw_ - 64)):
            text(d, (x + 32, y + 118 + ch + 44 + k * 32), ln, font("Regular", 22), BODY)
    steps = [("Discover once", "AI drafts the config"), ("Review and save", "Person approves *_discovered.yaml"),
             ("Schedule the run", "Same config, every time"), ("Collect workbooks", "One new file per run in output/")]
    sw, sg = (1700 - 3 * 44) / 4, 44
    for i, (t, sub) in enumerate(steps):
        x, y = 110 + i * (sw + sg), 770
        rrect(d, (x, y, x + sw, y + 130), 20, (16, 36, 84), ACCENT, 1)
        dot(d, x + 36, y + 40, 16, ACCENT)
        text(d, (x + 36, y + 46), str(i + 1), font("Bold", 18), (255, 255, 255), anchor="ms")
        text(d, (x + 66, y + 48), t, font("SemiBold", 24), (243, 250, 255))
        text(d, (x + 24, y + 98), sub, font("Regular", 19), (170, 195, 240))
        if i < 3:
            chevron(d, x + sw + sg / 2 + 3, y + 65, 9, (110, 150, 230), 3)
    text(d, (110, 960), "Recommended flow for a new dataset: discovery is a one-time, reviewed step. Scheduled runs use the saved config.",
         font("Regular", 21), MUTED)
    return finish(im)


def s_mvp():
    im, d = new_slide("STATUS", "An MVP: working end to end, not yet hardened")
    left = ["Config-driven matching: hierarchical, composite, fuzzy", "AI auto-discovery with a human review step",
            "Console report and Excel audit workbook per run", "Command line and web workbench",
            "Cron wrapper for scheduled runs", "Checked with the built-in tests and demo datasets"]
    right = ["Authentication and access control for the web app", "Run history, monitoring and alerting",
             "Secrets management for database and LLM keys", "Automated regression tests and CI",
             "Load testing on large data volumes", "Hardened deployment: network exposure, TLS"]
    cw_ = (1700 - 40) / 2
    for i, (ttl, items, col) in enumerate([("Works today", left, GREEN), ("Next steps to harden", right, AMBER)]):
        x, y = 110 + i * (cw_ + 40), 256
        rrect(d, (x, y, x + cw_, y + 640), 28, CARD_FILL, CARD_BORDER, 1)
        rrect(d, (x, y, x + 10, y + 640), 5, col)
        text(d, (x + 48, y + 74), ttl, font("Bold", 34), (243, 250, 255))
        for k, it in enumerate(items):
            yy = y + 140 + k * 76
            dot(d, x + 58, yy - 9, 7, col)
            for j, ln in enumerate(wrap(it, font("Regular", 25), cw_ - 140)):
                text(d, (x + 86, yy + j * 32), ln, font("Regular", 25), BODY)
    text(d, (110, 960), "Built to prove the approach on real reconciliation problems. The next step is a joint plan to harden it.",
         font("Regular", 23), MUTED)
    return finish(im)


SLIDES = {
    "excel_overview": s_excel_overview,
    "excel_sheet": s_excel_sheet,
    "excel_sources": s_excel_sources,
    "excel_summary": s_excel_summary,
    "orchestration": s_orchestration,
    "automation": s_automation,
    "mvp": s_mvp,
}

if __name__ == "__main__":
    out = WORK / "slides"
    out.mkdir(parents=True, exist_ok=True)
    for k, fn in SLIDES.items():
        fn().save(out / f"{k}.png")
        print("saved", k)
