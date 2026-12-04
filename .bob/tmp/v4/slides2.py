"""Slides for the rebuilt Excel + closing section (v4).

Every slide is a function of a reveal state k; each state is rendered once and cross-faded by build_video.py.
Excel visuals are real screenshots captured from output/HIERARCHICAL_reconciliation_20261126102947.xlsx.
Run from the repository root.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, ".bob/tmp/v4")
import slides as sl
from slides import (S, W, H, font, mono, text, rrect, rect, hline, vline, dot, wrap, card, card_height,
                    stack_cards, new_slide, finish, sheet_tabs, CARD_FILL, CARD_BORDER, TERM_FILL, BODY,
                    MUTED, ACCENT, GREEN, AMBER, EYEBROW, TITLE)

SH = Path(".bob/tmp/v4/shots")
GEO = json.load(open(SH / "geometry.json", encoding="utf-8-sig"))
GEO.update(json.load(open(SH / "geometry2.json", encoding="utf-8-sig")))

HL = (255, 176, 32)
RED = (248, 113, 113)
WHITE = (243, 250, 255)
X0, FULL = 110, 1700


# ------------------------------------------------------------------ helpers
def _letters(addr):
    return "".join(ch for ch in addr.split(":")[0] if ch.isalpha())


def col_span(g, first, last=None):
    last = last or first
    cols = {_letters(c[2]): c for c in g["cols"]}
    return cols[first][0], cols[last][0] + cols[last][1]


def row_span(g, first, last=None):
    last = last or first
    rows = {int(r[2]): r for r in g["rows"]}
    return rows[first][0], rows[last][0] + rows[last][1]


def panel(im, d, name, x, y, w, active=None, caption=None, crop_rows_to=None, tabh=46, round_all=False):
    """Paste a real Excel capture at width w. Returns (px per point, height)."""
    g = GEO[name]
    p = Image.open(SH / f"{name}.png").convert("RGB")
    pw, ph = p.size
    k = w / g["w"]
    hh = g["h"]
    if crop_rows_to is not None:
        hh = row_span(g, crop_rows_to)[1]
        p = p.crop((0, 0, pw, min(ph, round(ph * hh / g["h"]))))
    h = hh * k
    p = p.resize((round(w * S), round(h * S)), Image.LANCZOS)
    mask = Image.new("L", p.size, 0)
    extra = 0 if round_all else 60 * S
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, p.size[0] - 1, p.size[1] - 1 + extra], radius=(14 if round_all else 18) * S, fill=255)
    im.paste(p, (round(x * S), round(y * S)), mask)
    if active:
        sheet_tabs(d, x, y + h, w, tabh, active, None, caption)
    return k, h


def hl(im, box, alpha=44, width=4, r=8, color=HL):
    x0, y0, x1, y1 = [v * S for v in box]
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(ov).rounded_rectangle([x0, y0, x1, y1], radius=r * S, fill=color + (alpha,), outline=color + (255,), width=width * S)
    im.paste(ov, (0, 0), ov)


def cell_box(x, y, k, g, c0, c1, r0, r1, pad=2):
    l, r = col_span(g, c0, c1)
    t, b = row_span(g, r0, r1)
    return (x + l * k - pad, y + t * k - pad, x + r * k + pad, y + b * k + pad)


def caption_card(d, x, y, w, title, body, tsize=28, bsize=22):
    h = card_height(body, w, tsize, bsize)
    rrect(d, (x, y, x + w, y + h), 24, CARD_FILL, CARD_BORDER, 1)
    rrect(d, (x, y + 20, x + 8, y + h - 20), 4, HL)
    text(d, (x + 36, y + 28 + tsize), title, font("SemiBold", tsize), WHITE)
    for i, ln in enumerate(wrap(body, font("Regular", bsize), w - 72)):
        text(d, (x + 36, y + 28 + tsize + 16 + bsize + i * round(bsize * 1.45)), ln, font("Regular", bsize), BODY)
    return h


def bars(d, x, y, w, items, maxv, label_w=420, bar_h=34, gap=22, colors=None, lsize=21):
    for i, (lab, v) in enumerate(items):
        yy = y + i * (bar_h + gap)
        col = (colors[i] if colors else ACCENT)
        text(d, (x, yy + bar_h / 2 + 7), lab, font("Regular", lsize), BODY)
        bx0, bx1 = x + label_w, x + w - 90
        rrect(d, (bx0, yy, bx1, yy + bar_h), 8, (16, 22, 44))
        bw = max(8, (bx1 - bx0) * v / maxv)
        rrect(d, (bx0, yy, bx0 + bw, yy + bar_h), 8, col)
        text(d, (x + w, yy + bar_h / 2 + 8), str(v), font("Bold", 24), WHITE, anchor="rs")
    return y + len(items) * (bar_h + gap)


# ------------------------------------------------------------------- slides
def s_overview(k):
    im, d = new_slide("AUDIT OUTPUT", "An Excel audit workbook for every run")
    px, py, pw, ph = 110, 290, 1020, 510
    if k >= 1:
        rrect(d, (px, py, px + pw, py + ph), 24, TERM_FILL, CARD_BORDER, 1)
        text(d, (px + 34, py + 56), "output/HIERARCHICAL_reconciliation_<timestamp>.xlsx", mono(22), (240, 180, 60))
        rrect(d, (px + 34, py + 86, px + 330, py + 130), 12, (255, 255, 255))
        text(d, (px + 182, py + 116), "Reconciliation_Results", font("SemiBold", 20), (22, 101, 52), anchor="ms")
        rrect(d, (px + 342, py + 86, px + 482, py + 130), 12, (36, 44, 70))
        text(d, (px + 412, py + 116), "Summary", font("Regular", 20), MUTED, anchor="ms")
    if k >= 2:
        text(d, (px + 34, py + ph - 30), "27 columns \u00d7 105 rows in this demo run", font("Regular", 20), MUTED)
    if k >= 3:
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
    items = [
        ("One file per run", "The file name carries the strategy and a timestamp, so earlier runs are never overwritten."),
        ("Sized by your data", "Rows follow the records reconciled and columns follow the fields you configure. This demo run: 105 rows \u00d7 27 columns."),
        ("Easy to review", "Blue header row. Match Flag turns red for N and green for Y, so problems stand out at a glance."),
    ]
    stack_cards(d, 1162, 290, 648, items[:k])
    return finish(im)


def s_runcols(k):
    im, d = new_slide("AUDIT OUTPUT \u00b7 RECONCILIATION_RESULTS", "Sheet 1, columns A\u2013F: the result for each record")
    x, y, w = X0, 250, FULL
    kk, h = panel(im, d, "runcols", x, y, w, "Reconciliation_Results", "first 6 of 105 records", crop_rows_to=7)
    g = GEO["runcols"]
    boxes = {1: ("A", "B"), 2: ("C", "C"), 3: ("D", "D"), 4: ("E", "F")}
    if k in boxes:
        hl(im, cell_box(x, y, kk, g, boxes[k][0], boxes[k][1], 1, 7))
    caps = {
        0: ("The first six columns", "Columns A to F describe the outcome for each reconciled record."),
        1: ("Record # and reconciliation_date", "Identify the row, and the run that produced it."),
        2: ("Match Flag", "Y when every compared field agrees, N when anything differs. Cells marked N are shaded red so problems stand out."),
        3: ("Confidence Score", "How closely the sources agree. Record 1 scores 70.83%. Record 6, where only the merchant name differs, scores 97.37%."),
        4: ("Match Status and Key Values", "The result in words, such as Value Mismatch, and the key that links the three records, here the account number."),
    }
    t, b = caps[k]
    caption_card(d, x, y + h + 46 + 30, w, t, b)
    return finish(im)


def s_sources(k):
    im, d = new_slide("AUDIT OUTPUT \u00b7 RECONCILIATION_RESULTS", "Columns G\u2013Z: what each source holds")
    names = [("src1z", "SOURCE 1  \u00b7  COLUMNS G\u2013M", (8, 189, 186)),
             ("src2z", "SOURCE 2  \u00b7  COLUMNS N\u2013S", (190, 149, 255)),
             ("src3z", "SOURCE 3  \u00b7  COLUMNS T\u2013Z", (255, 131, 192))]
    kscale = 1.25
    y = 250
    status_cols = {"src1z": "J", "src2z": "Q", "src3z": "W"}
    boxes = []
    for i, (nm, lab, col) in enumerate(names):
        g = GEO[nm]
        w = g["w"] * kscale
        text(d, (X0, y + 26), lab, font("Bold", 20), col, tracking=2.4)
        iy = y + 40
        kk, h = panel(im, d, nm, X0, iy, w, crop_rows_to=3, round_all=True)
        boxes.append((X0 - 4, iy - 4, X0 + w + 4, iy + h + 4))
        if k == 5:
            c = status_cols[nm]
            hl(im, cell_box(X0, iy, kk, g, c, c, 2, 2))
        y = iy + h + 28
    if k in (1, 2, 3):
        hl(im, boxes[k - 1], alpha=0, width=4)
    if k == 4:
        for b in boxes:
            hl(im, b, alpha=0, width=4)
    text(d, (X0, y + 20), "The date column and the empty notes columns are hidden in this view to fit the screen.",
         font("Regular", 19), MUTED)
    caps = {
        1: ("Source 1", "Keeps its own column names with a Source1_ prefix: transaction_id, amount, status, merchant and account_number."),
        2: ("Source 2", "The same facts under different names. The transaction ID is txn_id, the amount is transaction_amount, the status is transaction_status."),
        3: ("Source 3", "A third naming scheme: trans_id, amt, status_code, merchant_desc and account_ref."),
        4: ("One row, three systems", "Everything every source holds for the same record sits on one row, so no other file is needed to compare them."),
        5: ("Record 1: status", "completed, SUCCESS and COMPLETE. The three systems spell the same status differently, which is why record 1 is flagged."),
    }
    cx = X0 + 1206 + 34
    t, b = caps[k]
    caption_card(d, cx, 250, X0 + FULL - cx, t, b, tsize=26, bsize=21)
    return finish(im)


def s_details(k):
    im, d = new_slide("AUDIT OUTPUT \u00b7 RECONCILIATION_RESULTS", "Column AA: why a record was flagged")
    x, y, w = X0, 250, FULL
    kk, h = panel(im, d, "details", x, y, w, "Reconciliation_Results", "Discrepancy Details", crop_rows_to=None)
    g = GEO["details"]
    if k in (1, 5):
        hl(im, cell_box(x, y, kk, g, "AA", "AA", 1, 8))
    elif k == 2:
        hl(im, cell_box(x, y, kk, g, "AA", "AA", 2, 2))
    elif k == 3:
        hl(im, cell_box(x, y, kk, g, "AA", "AA", 4, 4))
    elif k == 4:
        hl(im, cell_box(x, y, kk, g, "AA", "AA", 7, 7))
    caps = {
        1: ("Discrepancy Details", "Names every field that differs and lists what each source holds, in source order."),
        2: ("Record 1", "Differs on status and on merchant. Source 1 says Amazon, source 2 says Amazon.com, source 3 says Amazon."),
        3: ("Record 3", "Differs on amount, where source 2 holds 75.30 against 75.25 elsewhere, and on merchant, where source 2 says Target Corp."),
        4: ("Record 6", "Only the merchant name differs: Best Buy against Best Buy Co. That is why its confidence is as high as 97.37%."),
        5: ("Evidence in the row", "A reviewer sees the reason in the row itself and does not need to go back to the source files."),
    }
    t, b = caps[k]
    cy = y + h + 46 + 28
    ch = caption_card(d, x, cy, w, t, b)
    ly = cy + ch + 26
    if k >= 2:
        rrect(d, (x, ly, x + w, ly + 168), 22, TERM_FILL, CARD_BORDER, 1)
        text(d, (x + 34, ly + 40), "HOW TO READ AN ENTRY", font("Bold", 16), AMBER, tracking=3)
        f = mono(21)
        segs = [("status", HL), (": ", MUTED), ("(S1=completed, S2=SUCCESS, S3=COMPLETE)", BODY), ("; ", MUTED),
                ("merchant", HL), (": ", MUTED), ("(S1=Amazon, S2=Amazon.com, S3=Amazon)", BODY)]
        cx = x + 34
        pos = []
        for s_, c in segs:
            text(d, (cx, ly + 86), s_, f, c)
            pos.append((cx, cx + f.getlength(s_) / S))
            cx += f.getlength(s_) / S
        lf = font("Regular", 18)
        for (a, b_), lab, col in ((pos[0], "field that differs", HL), (pos[2], "value held by each source", BODY), (pos[3], "next entry", MUTED)):
            mid = (a + b_) / 2
            vline(d, mid, ly + 98, ly + 114, col, 2)
            tx = max(mid, x + 34 + lf.getlength(lab) / S / 2)
            text(d, (tx, ly + 140), lab, lf, col, anchor="ms")
    return finish(im)


def s_missing(k):
    im, d = new_slide("AUDIT OUTPUT \u00b7 RECONCILIATION_RESULTS", "Matched and missing records")
    x, y, w = X0, 250, FULL
    kk, h = panel(im, d, "missing", x, y, w, "Reconciliation_Results", "records 63, 101 and 105 shown", crop_rows_to=None)
    g = GEO["missing"]
    if k == 1:
        hl(im, cell_box(x, y, kk, g, "A", "T", 64, 64))
    elif k == 2:
        hl(im, cell_box(x, y, kk, g, "A", "T", 102, 102))
        hl(im, cell_box(x, y, kk, g, "A", "T", 106, 106))
    caps = {
        1: ("Record 63: matched in all three sources", "Match Flag Y, shaded green, with a confidence of 100%. Every compared field agrees."),
        2: ("Records 101 and 105: missing records", "Record 101 exists only in source 1 and record 105 only in source 3. The other source columns stay empty and the confidence is 0%."),
        3: ("The whole run", "Four records matched, 96 show a value mismatch and 5 are missing from one or more sources: 105 records in total."),
    }
    t, b = caps[k]
    cy = y + h + 46 + 28
    ch = caption_card(d, x, cy, w, t, b)
    if k == 3:
        by = cy + ch + 40
        parts = [(4, GREEN, "Matched"), (96, AMBER, "Value mismatch"), (5, RED, "Missing record")]
        total = 105
        bx = x
        for v, col, lab in parts:
            bw = max(14, FULL * v / total)
            rrect(d, (bx, by, bx + bw - 3, by + 44), 8, col)
            bx += bw
        cards = [(f"Matched \u00b7 4", "Every field agrees.", GREEN),
                 (f"Value mismatch \u00b7 96", "A record exists in the sources but at least one field differs.", AMBER),
                 (f"Missing record \u00b7 5", "A record exists in only some of the sources.", RED)]
        cw = (FULL - 2 * 24) / 3
        for i, (t_, b_, col) in enumerate(cards):
            cx = x + i * (cw + 24)
            cy2 = by + 70
            hh = card_height(b_, cw, 26, 21)
            rrect(d, (cx, cy2, cx + cw, cy2 + hh), 20, CARD_FILL, CARD_BORDER, 1)
            rrect(d, (cx, cy2 + 18, cx + 8, cy2 + hh - 18), 4, col)
            text(d, (cx + 30, cy2 + 28 + 26), t_, font("SemiBold", 26), WHITE)
            for j, ln in enumerate(wrap(b_, font("Regular", 21), cw - 60)):
                text(d, (cx + 30, cy2 + 28 + 26 + 16 + 21 + j * 30), ln, font("Regular", 21), BODY)
    return finish(im)


def s_summary(k):
    im, d = new_slide("AUDIT OUTPUT \u00b7 SUMMARY SHEET", "Sheet 2: the run at a glance")
    g = GEO["summary"]
    x, y = X0, 250
    kk0 = 690 / g["h"]
    w = g["w"] * kk0
    kk, h = panel(im, d, "summary", x, y, w, "Summary", "Sheet 2 of 2")
    rows = {1: (2, 4), 2: (5, 8), 3: (9, 14), 4: (15, 17)}
    if k in rows:
        hl(im, cell_box(x, y, kk, g, "A", "B", rows[k][0], rows[k][1]))
    rx, ry, rw, rh = x + w + 40, 250, X0 + FULL - (x + w + 40), 736
    rrect(d, (rx, ry, rx + rw, ry + rh), 24, TERM_FILL, CARD_BORDER, 1)
    heads = {1: ("RUN IDENTITY", "Stamped on every workbook for the audit trail."),
             2: ("HEADLINE COUNTS", "How large the problem is, in four numbers."),
             3: ("BY CATEGORY", "Records grouped by the kind of discrepancy."),
             4: ("BY FIELD", "Which fields cause the mismatches.")}
    h1, h2 = heads[k]
    text(d, (rx + 40, ry + 62), h1, font("Bold", 18), AMBER, tracking=3)
    text(d, (rx + 40, ry + 104), h2, font("Regular", 24), BODY)
    hline(d, rx + 40, rx + rw - 40, ry + 134, CARD_BORDER)
    if k == 1:
        for i, (a, b) in enumerate([("Client Name", "Auto Discovery Client"), ("Strategy Mode", "HIERARCHICAL"),
                                    ("Execution Date & Time", "2026-11-26 10:29:47")]):
            yy = ry + 190 + i * 150
            text(d, (rx + 40, yy), a, font("Regular", 22), MUTED)
            text(d, (rx + 40, yy + 52), b, font("SemiBold", 36), WHITE)
    elif k == 2:
        tiles = [("Total Records", "105", WHITE), ("Matched Records", "4", GREEN),
                 ("Discrepant Records", "101", RED), ("Match Rate", "3.81%", AMBER)]
        tw, th = (rw - 80 - 24) / 2, 250
        for i, (a, b, col) in enumerate(tiles):
            tx, ty = rx + 40 + (i % 2) * (tw + 24), ry + 170 + (i // 2) * (th + 24)
            rrect(d, (tx, ty, tx + tw, ty + th), 20, CARD_FILL, CARD_BORDER, 1)
            text(d, (tx + 30, ty + 56), a, font("Regular", 22), MUTED)
            text(d, (tx + 30, ty + 172), b, font("Bold", 84), col)
    elif k == 3:
        items = [("multi_field_mismatch", 70), ("single_field_mismatch:merchant", 14), ("single_field_mismatch:status", 11),
                 ("matched", 4), ("single_field_mismatch:amount", 1), ("missing_record", 5)]
        cols = [AMBER, AMBER, AMBER, GREEN, AMBER, RED]
        bars(d, rx + 40, ry + 180, rw - 80, items, 70, label_w=330, colors=cols, lsize=19, gap=34)
    elif k == 4:
        bars(d, rx + 40, ry + 190, rw - 80, [("merchant", 81), ("status", 77), ("amount", 19)], 81, label_w=170, bar_h=48, gap=44,
             colors=[ACCENT, ACCENT, ACCENT], lsize=26)
        for i, ln in enumerate(wrap("One record can differ on several fields, so these counts add up to more than the 101 discrepant records.",
                                    font("Regular", 21), rw - 80)):
            text(d, (rx + 40, ry + 480 + i * 30), ln, font("Regular", 21), MUTED)
    return finish(im)


def s_review(k):
    im, d = new_slide("AUDIT OUTPUT \u00b7 REVIEW", "How a reviewer uses the workbook")
    steps = [("Start with the Summary sheet", "See how large the problem is and which fields cause most of it."),
             ("Filter Match Flag to N", "Switch on an Excel filter to list only the records that need attention."),
             ("Read the discrepancy details", "Compare the details with the source columns side by side.")]
    cw, y = 640, 250
    for i, (t, b) in enumerate(steps):
        active = (k == i + 1)
        hh = card_height(b, cw, 28, 22) + 22
        rrect(d, (X0, y, X0 + cw, y + hh), 24, (16, 36, 84) if active else CARD_FILL, ACCENT if active else CARD_BORDER, 2 if active else 1)
        dot(d, X0 + 58, y + 64, 22, ACCENT if active else (52, 62, 94))
        text(d, (X0 + 58, y + 72), str(i + 1), font("Bold", 24), (255, 255, 255), anchor="ms")
        text(d, (X0 + 100, y + 70), t, font("SemiBold", 28), WHITE if active else (170, 180, 205))
        for j, ln in enumerate(wrap(b, font("Regular", 22), cw - 130)):
            text(d, (X0 + 100, y + 112 + j * 32), ln, font("Regular", 22), BODY if active else (120, 130, 158))
        y += hh + 26
    rx, rw = X0 + cw + 50, FULL - cw - 50
    if k == 1:
        g = GEO["summary"]
        hh = 640
        kk = hh / g["h"]
        w = g["w"] * kk
        panel(im, d, "summary", rx + (rw - w) / 2, 250, w, "Summary", "Sheet 2 of 2")
    elif k == 2:
        g = GEO["filtered"]
        kk, h = panel(im, d, "filtered", rx, 250, rw, "Reconciliation_Results", "Filter: Match Flag = N")
        hl(im, cell_box(rx, 250, kk, g, "C", "C", 1, 1))
        for i, ln in enumerate(wrap("Showing only the rows where the Match Flag is N. Use Excel's own filter on the header row.",
                                    font("Regular", 24), rw)):
            text(d, (rx, 250 + h + 46 + 60 + i * 34), ln, font("Regular", 24), BODY)
    elif k == 3:
        rrect(d, (rx, 250, rx + rw, 250 + 560), 24, TERM_FILL, CARD_BORDER, 1)
        text(d, (rx + 36, 250 + 60), "RECORD 1  \u00b7  ACC101  \u00b7  70.83%  \u00b7  VALUE MISMATCH", font("Bold", 18), AMBER, tracking=2)
        det = "status: (S1=completed, S2=SUCCESS, S3=COMPLETE); merchant: (S1=Amazon, S2=Amazon.com, S3=Amazon)"
        text(d, (rx + 36, 250 + 110), "Discrepancy Details", font("Regular", 20), MUTED)
        for i, ln in enumerate(wrap(det, font("Regular", 24), rw - 72)):
            text(d, (rx + 36, 250 + 150 + i * 34), ln, font("Regular", 24), WHITE)
        tw = (rw - 72 - 2 * 20) / 3
        tiles = [("Source 1", "completed", "Amazon", (8, 189, 186)), ("Source 2", "SUCCESS", "Amazon.com", (190, 149, 255)),
                 ("Source 3", "COMPLETE", "Amazon", (255, 131, 192))]
        for i, (a, b, c, col) in enumerate(tiles):
            tx, ty = rx + 36 + i * (tw + 20), 250 + 270
            rrect(d, (tx, ty, tx + tw, ty + 240), 18, CARD_FILL, CARD_BORDER, 1)
            rrect(d, (tx, ty, tx + tw, ty + 8), 4, col)
            text(d, (tx + 22, ty + 54), a.upper(), font("Bold", 16), col, tracking=2)
            text(d, (tx + 22, ty + 100), "status", font("Regular", 18), MUTED)
            text(d, (tx + 22, ty + 138), b, font("SemiBold", 28), HL)
            text(d, (tx + 22, ty + 178), "merchant", font("Regular", 18), MUTED)
            text(d, (tx + 22, ty + 214), c, font("SemiBold", 26), HL if c != "Amazon" else WHITE)
    elif k == 4:
        items = [("Filter", "Show only the records that matter."), ("Sort", "Order by confidence or by field."),
                 ("Annotate", "Add reviewer notes beside each row."), ("Share", "Send it to reviewers and auditors as a normal .xlsx file.")]
        tw, th = (rw - 24) / 2, 250
        for i, (a, b) in enumerate(items):
            tx, ty = rx + (i % 2) * (tw + 24), 250 + (i // 2) * (th + 24)
            rrect(d, (tx, ty, tx + tw, ty + th), 22, CARD_FILL, CARD_BORDER, 1)
            rrect(d, (tx, ty + 24, tx + 8, ty + th - 24), 4, HL)
            text(d, (tx + 40, ty + 80), a, font("Bold", 38), WHITE)
            for j, ln in enumerate(wrap(b, font("Regular", 23), tw - 80)):
                text(d, (tx + 40, ty + 130 + j * 33), ln, font("Regular", 23), BODY)
        text(d, (rx, 250 + 2 * th + 24 + 60), "It is an ordinary Excel file: no special tool is needed to open it.", font("Regular", 23), MUTED)
    return finish(im)


# ------------------------------------------------------------------- closing
_CL = {}


def s_closing(k):
    """v3's own closing slide with the 'Production ready' badge removed; the thank-you line fades in at k=1."""
    if not _CL:
        bg = np.asarray(sl.bg()).astype(np.uint8)
        a = np.asarray(Image.open(".bob/tmp/v4/seg/full_565.png").convert("RGB")).copy()
        b = np.asarray(Image.open(".bob/tmp/v4/seg/full_578.5.png").convert("RGB")).copy()
        for arr in (a, b):
            arr[290:358, 128:384] = bg[290:358, 128:384]       # badge
            arr[1026:1050, 90:1840] = bg[1026:1050, 90:1840]   # v3 progress bar (redrawn per frame)
        _CL[0], _CL[1] = a, b
    return Image.fromarray(_CL[k])


SLIDES = {
    "overview": (s_overview, [0, 1, 2, 3]),
    "runcols": (s_runcols, [0, 1, 2, 3, 4]),
    "sources": (s_sources, [1, 2, 3, 4, 5]),
    "details": (s_details, [1, 2, 3, 4, 5]),
    "missing": (s_missing, [1, 2, 3]),
    "summary": (s_summary, [1, 2, 3, 4]),
    "review": (s_review, [1, 2, 3, 4]),
    "closing": (s_closing, [0, 1]),
}

if __name__ == "__main__":
    out = Path(".bob/tmp/v4/states")
    out.mkdir(parents=True, exist_ok=True)
    only = sys.argv[1:]
    for name, (fn, ks) in SLIDES.items():
        if only and name not in only:
            continue
        for k in ks:
            fn(k).save(out / f"{name}_{k}.png")
            print("saved", name, k)
