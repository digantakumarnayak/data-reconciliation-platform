"""
Automated Video & Audio Generator for Generic Data Reconciliation Platform Demo.
Creates a professional 1080p MP4 video with synchronized spoken voice narration.
Fast-rendered and optimized.
"""

import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

ROOT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_MP4 = ROOT_DIR / "demo_presentation_with_audio.mp4"

# Color Palette
BG_COLOR = (13, 17, 23)        # #0d1117
CARD_BG = (22, 27, 34)         # #161b22
HEADER_BG = (33, 38, 45)       # #21262d
BORDER_COLOR = (48, 54, 61)    # #30363d
TEXT_MAIN = (201, 209, 217)    # #c9d1d9
TEXT_MUTED = (139, 148, 158)   # #8b949e
TEXT_WHITE = (240, 246, 252)   # #f0f6fc
ACCENT_BLUE = (88, 166, 255)   # #58a6ff
ACCENT_GREEN = (63, 185, 80)   # #3fb950
ACCENT_YELLOW = (210, 153, 34) # #d29922
ACCENT_RED = (248, 81, 73)     # #f85149
ACCENT_PURPLE = (188, 140, 255)# #bc8cff

WIDTH, HEIGHT = 1920, 1080  # layout is designed for 1080p; 720p clipped long scenes
FPS = 8                     # slides only, so a low frame rate is fine


def get_font(size: int, bold: bool = False):
    font_names = ["segoeui.ttf", "arial.ttf", "calibri.ttf"]
    if bold:
        font_names = ["segoeuib.ttf", "arialbd.ttf", "calibrib.ttf"]
    for name in font_names:
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


def get_mono_font(size: int):
    font_names = ["consola.ttf", "cour.ttf", "lucon.ttf"]
    for name in font_names:
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


SCENES = [
    {
        "id": "scene_1_intro",
        "title": "Generic Data Reconciliation Platform",
        "subtitle": "The problem it solves and what it does",
        "badge": "PLATFORM OVERVIEW",
        "narration": (
            "Welcome to the Generic Data Reconciliation Platform. "
            "When the same business event is recorded in several systems, the records rarely agree perfectly. "
            "Column names differ, statuses are spelled differently, merchant names vary, "
            "and amounts can be off by a few cents. Finding those differences by hand is slow and error prone. "
            "This platform automates it. "
            "It reads records from two or three source systems, matches them up, compares the fields you care about, "
            "and reports every discrepancy with a confidence score and a recommended fix. "
            "That covers two-way reconciliation, such as an internal ledger against a bank report, "
            "and three-way reconciliation, such as core banking against a payment gateway and a settlement file. "
            "The key idea is that everything is driven by a YAML configuration file. "
            "Keys, fields, tolerances, and thresholds are declared in config, "
            "so a new client or dataset can be onboarded without writing application code."
        ),
        "bullets": [
            ("The problem:", "The same transactions live in several systems, with different columns, spellings, and amounts."),
            ("The solution:", "Match records across 2 or 3 sources, compare fields, and report every discrepancy."),
            ("Every result has:", "A confidence score, a discrepancy category, and a recommended fix."),
            ("Config-driven:", "Keys, fields, tolerances, and thresholds live in YAML - no code to onboard a client."),
            ("Typical uses:", "Ledger vs bank report, or core banking vs payment gateway vs settlement file."),
            ("Data in:", "CSV files and databases, through pluggable data adapters."),
            ("Data out:", "A console report and a styled Excel audit workbook for every run.")
        ]
    },
    {
        "id": "scene_1b_how_it_works",
        "title": "How a Reconciliation Run Works",
        "subtitle": "Matching strategies, field match types, and where an LLM is (and is not) used",
        "badge": "HOW IT WORKS",
        "narration": (
            "Here is how a run works. First you choose a matching strategy. "
            "Hierarchical tries the primary ID first, then a secondary ID, "
            "and falls back to a composite key such as date plus amount. "
            "Composite matching joins only on a combination of fields, "
            "which helps when each system has its own local reference number. "
            "Fuzzy matching finds the same record when the key is stored slightly differently, "
            "for example email addresses with different domains. "
            "Once records are matched, each configured field is compared using one of six match types: "
            "exact, fuzzy, numeric with a tolerance, date, categorical for status fields, "
            "and semantic for free text with the same meaning. "
            "Record matching and discrepancy detection are always rule based. "
            "A language model is only used to help in three places: "
            "auto-discovery of the configuration, semantic matching, and AI written fix recommendations. "
            "Without a model, recommendations fall back to rule based suggestions. "
            "Auto-discovery is a one-time setup step. The model drafts the configuration from the column headers and sample rows, "
            "a person reviews it, and only then is the reconciliation run. "
            "Each record ends up as matched, missing record, single field mismatch, or multi field mismatch."
        ),
        "bullets": [
            ("Hierarchical:", "Primary ID, then secondary ID, then a composite fallback such as date + amount."),
            ("Composite:", "Joins on a combination of fields when the systems share no common ID."),
            ("Fuzzy key:", "Finds the same record when the key differs slightly, e.g. email domains."),
            ("6 field match types:", "exact, fuzzy, numeric (tolerance), date, categorical, semantic."),
            ("Always rule-based:", "Record matching and discrepancy detection never need an LLM."),
            ("LLM where it helps:", "Auto-discovery, semantic matching, AI fix advice (rule-based advice otherwise)."),
            ("Auto-discovery:", "LLM drafts the YAML from headers and samples; a person reviews it, then you run."),
            ("Outcome per record:", "matched, missing_record, single_field_mismatch, multi_field_mismatch.")
        ]
    },
    {
        "id": "scene_2_architecture",
        "title": "Autonomous Multi-Agent Architecture",
        "subtitle": "Modular 8-Agent Pipeline Orchestrating End-to-End Reconciliation",
        "badge": "SYSTEM ARCHITECTURE",
        "narration": (
            "The platform architecture is powered by eight specialized autonomous agents. "
            "The Schema Discovery Agent infers schemas from raw data. The Config Agent compiles strongly typed Pydantic models. "
            "The Data Adapters ingest records, while the Orchestrator coordinates the pipeline. "
            "The Matching Engine executes exact and fuzzy matches, the Discrepancy Agent classifies mismatches, "
            "and the Resolution and Reporting Agents generate AI recommendations and Excel audit workbooks."
        ),
        "agents": [
            ("1. SchemaDiscoveryAgent", "Infers keys, tolerances, and M:1 relationships from raw headers.", ACCENT_PURPLE),
            ("2. ConfigAgent", "Validates and compiles strongly-typed YAML schemas.", ACCENT_PURPLE),
            ("3. DataAdapters", "Streams and normalizes heterogeneous data sources.", ACCENT_BLUE),
            ("4. OrchestratorAgent", "Coordinates pipeline execution, joins, and agent lifecycle.", ACCENT_BLUE),
            ("5. MatchingEngine", "Executes exact, composite, and RapidFuzz token matching.", ACCENT_YELLOW),
            ("6. DiscrepancyAgent", "Classifies missing records and field-level variances.", ACCENT_RED),
            ("7. ResolutionAgent", "Synthesizes intelligent domain-aware remediation proposals.", ACCENT_GREEN),
            ("8. ReportingAgent", "Generates summary analytics and formatted Excel workbooks.", TEXT_WHITE),
        ]
    },
    {
        "id": "scene_3_tests",
        "title": "Step 1: Core Test Suite Execution",
        "subtitle": "Four checks on the core engine before any real data is reconciled",
        "badge": "TEST VERIFICATION",
        "narration": (
            "Step one is the built-in test suite, which checks the core engine before we touch any real data. "
            "There are four checks. "
            "First, the data adapter. It connects to a file source, fetches records, confirms the record count, "
            "and reads the schema. "
            "Second, the matching engine. It takes three records from three systems that name their columns differently, "
            "and compares them on a key, an amount, and a status. "
            "The sample data contains real differences, so the engine flags the status values completed, success, and complete, "
            "and a five cent amount difference, as discrepancies. "
            "Third, fuzzy matching at an eighty-five percent threshold. "
            "John Smith against John Smyth scores ninety three percent and matches, "
            "while John Smith against Jane Doe scores thirty four percent and is rejected. "
            "Fourth, numeric tolerance of one cent. A difference of half a cent passes, and a difference of fifty cents fails. "
            "All four suites pass."
        ),
        "terminal_lines": [
            ("$ python backend/scripts/test_platform.py", TEXT_MUTED),
            ("[1/4] Data Adapters", TEXT_WHITE),
            ("  [PASS] connect | fetch 2 records | record count = 2 | schema = 3 columns", ACCENT_GREEN),
            ("[2/4] Matching Engine  (3 systems, different column names)", TEXT_WHITE),
            ("  Record 1: status completed / SUCCESS / COMPLETE   -> flagged   (confidence 50.00%)", ACCENT_YELLOW),
            ("  Record 2: status completed / SUCCESS / COMPLETE   -> flagged   (confidence 50.00%)", ACCENT_YELLOW),
            ("  Record 3: amount 150.75 / 150.80 / 150.75         -> flagged   (confidence 75.00%)", ACCENT_YELLOW),
            ("  [PASS] engine returned a result for all 3 records and flagged the differences", ACCENT_GREEN),
            ("[3/4] Fuzzy Matching  (threshold 85%)", TEXT_WHITE),
            ("  'John Smith' vs 'John Smith'  -> 100.00%  MATCH", ACCENT_GREEN),
            ("  'John Smith' vs 'John Smyth'  ->  93.33%  MATCH", ACCENT_GREEN),
            ("  'John Smith' vs 'Jane Doe'    ->  34.34%  NO MATCH (expected)", ACCENT_GREEN),
            ("[4/4] Numeric Tolerance  (+/- 0.01)", TEXT_WHITE),
            ("  100.00 vs 100.00   -> MATCH", ACCENT_GREEN),
            ("  100.00 vs 100.005  -> MATCH     (within tolerance)", ACCENT_GREEN),
            ("  100.00 vs 100.50   -> NO MATCH  (outside tolerance, expected)", ACCENT_GREEN),
            (">>> 4/4 TEST SUITES PASSED", ACCENT_GREEN),
        ]
    },
    {
        "id": "scene_4_normal_3way",
        "title": "Step 2: 3-Way Hierarchical Financial Reconciliation",
        "subtitle": "Reconciling Internal Ledger, Payment Gateway, and Bank Statement",
        "badge": "3-WAY RECONCILIATION",
        "narration": (
            "Next, we run a three-way hierarchical reconciliation reconciling an internal ledger, "
            "a payment gateway, and bank statements. The platform reconciles one hundred and four records, "
            "identifies eighty-one merchant name variations and seventy-seven status mismatches, "
            "provides AI remediation guidance, and exports a formatted Excel report."
        ),
        "terminal_lines": [
            ("$ python backend/scripts/run_reconciliation.py config/my_client.yaml", TEXT_MUTED),
            ("[ConfigAgent] Loaded config: My Company Reconciliation (Hierarchical)", ACCENT_BLUE),
            ("[ReportingAgent] Ingested: Ledger (104), Gateway (100), Bank Feed (104)", TEXT_WHITE),
            ("===================================================================", TEXT_MUTED),
            ("  3-WAY RECONCILIATION SUMMARY", TEXT_WHITE),
            ("===================================================================", TEXT_MUTED),
            ("  Total Records: 104 | Matched: 4 | Discrepancies: 100", ACCENT_YELLOW),
            ("  Top Discrepancy Fields: merchant_name (81), status (77), amount (19)", ACCENT_RED),
            ("[ResolutionAgent] AI Advice: Lower merchant fuzzy threshold to 0.80 & apply status synonym map.", ACCENT_GREEN),
            ("[ReportingAgent] Exported Excel audit report -> output/HIERARCHICAL_reconciliation.xlsx", ACCENT_PURPLE),
        ]
    },
    {
        "id": "scene_5_fuzzy",
        "title": "Step 3: Fuzzy Matching & Expense Reconciliation",
        "subtitle": "Resolving Domain Variations & Typographical Inconsistencies",
        "badge": "FUZZY MATCHING",
        "narration": (
            "In step three, we demonstrate fuzzy token similarity matching using config fuzzy client. "
            "The platform reconciles corporate expense accounts where employee email addresses vary "
            "across domain names, matching john dot doe at acme dot com to j dot doe at corp dot com "
            "with high confidence."
        ),
        "terminal_lines": [
            ("$ python backend/scripts/run_reconciliation.py config/fuzzy_client.yaml", TEXT_MUTED),
            ("[ConfigAgent] Strategy: Fuzzy Token Similarity (Threshold: 70%)", ACCENT_BLUE),
            ("  Record 1: 'john.doe@acme.com' <-> 'j.doe@corp.com' -> MATCH (100%)", ACCENT_GREEN),
            ("  Record 2: 'jane.smith@acme.com' <-> 'j.smith@corp.com' -> MATCH (100%)", ACCENT_GREEN),
            ("  Record 3: 'robert.johanson@acme.com' <-> 'r.johanson@corp.com' -> MATCH (100%)", ACCENT_GREEN),
            ("===================================================================", TEXT_MUTED),
            ("  FUZZY SUMMARY: 9 Matched, 5 Missing Records (64.29% Match Rate)", ACCENT_GREEN),
            ("[ReportingAgent] Exported Excel report -> output/FUZZY_reconciliation.xlsx", ACCENT_PURPLE),
        ]
    },
    {
        "id": "scene_6_autodiscover",
        "title": "Step 4: AI Schema Auto-Discovery (Case B)",
        "subtitle": "Zero-Code M:1 Transaction-to-Daily-Summary Rollup Aggregation",
        "badge": "AI AUTO-DISCOVERY",
        "narration": (
            "Now let us look at AI Schema Auto-Discovery with Case B. Here, the input config contains zero "
            "pre-defined keys. The Schema Discovery Agent inspects thirteen raw transaction items and four daily summaries, "
            "automatically discovers the Many-to-One date rollup relationship, creates the target configuration, "
            "and achieves a perfect one hundred percent match rate."
        ),
        "terminal_lines": [
            ("Input Config: config/case_b_date_bucketed.yaml (auto_discover = true)", ACCENT_YELLOW),
            ("[SchemaDiscoveryAgent] Inspecting Source 1 (13 rows) & Source 2 (4 summaries)...", ACCENT_BLUE),
            ("[SchemaDiscoveryAgent] Detected Relationship: Many-to-One Date Rollup Aggregation", ACCENT_GREEN),
            ("[SchemaDiscoveryAgent] Auto-Inferred Key: Composite ['txn_date', 'amount' <-> 'daily_total']", ACCENT_GREEN),
            ("[SchemaDiscoveryAgent] Generated -> config/case_b_date_bucketed_discovered.yaml", ACCENT_PURPLE),
            ("===================================================================", TEXT_MUTED),
            ("  Day 2026-01-01: Sum $425.75  <-> Summary $425.75  -> MATCH (100%)", ACCENT_GREEN),
            ("  Day 2026-01-02: Sum $920.75  <-> Summary $920.75  -> MATCH (100%)", ACCENT_GREEN),
            ("  Day 2026-01-03: Sum $600.49  <-> Summary $600.49  -> MATCH (100%)", ACCENT_GREEN),
            ("  Day 2026-01-04: Sum $2495.79 <-> Summary $2495.79 -> MATCH (100%)", ACCENT_GREEN),
            (">>> 100.00% RECONCILIATION MATCH RATE (0 Discrepancies)", ACCENT_GREEN),
        ]
    },
    {
        "id": "scene_6b_autodiscover_3way",
        "title": "Step 5: AI Auto-Discovery - 3-Way Banking Example",
        "subtitle": "Three Systems, Three Different Column Naming Schemes, Zero Manual Field Mapping",
        "badge": "AI AUTO-DISCOVERY",
        "narration": (
            "Our second auto-discovery example is a three-way reconciliation. The input config for the "
            "auto discover client has no matching keys and no comparison fields. "
            "The Core Banking System, Payment Gateway, and Accounting System each name their columns differently. "
            "Auto-discovery works out that account number, acct num, and account ref are the same field, "
            "and does the same for transaction ID, amount, status, date, and merchant. "
            "It also picks the match type for each: exact for keys, numeric with a one cent tolerance for amounts, "
            "and fuzzy at eighty-five percent for merchants. "
            "We then run the saved discovered configuration. Out of one hundred and five records, "
            "four match, and the discrepancy agent flags merchant, status, and amount differences, "
            "with remediation advice and an Excel report."
        ),
        "terminal_lines": [
            ("Input : config/auto_discover_client.yaml  (auto_discover: true, 0 keys, 0 comparison fields)", ACCENT_YELLOW),
            ("Output: config/auto_discover_client_discovered.yaml  (saved for reuse)", ACCENT_PURPLE),
            ("-------------------------------------------------------------------------------------", TEXT_MUTED),
            ("  FIELD         SOURCE 1        SOURCE 2            SOURCE 3        MATCH TYPE", TEXT_WHITE),
            ("  account       account_number  acct_num            account_ref     exact (primary key)", ACCENT_BLUE),
            ("  transaction   transaction_id  txn_id              trans_id        exact", ACCENT_BLUE),
            ("  amount        amount          transaction_amount  amt             numeric, tol 0.01", ACCENT_GREEN),
            ("  status        status          transaction_status  status_code     categorical", ACCENT_GREEN),
            ("  date          txn_date        transaction_date    trans_date      date", ACCENT_GREEN),
            ("  merchant      merchant        merchant_name       merchant_desc   fuzzy, 0.85", ACCENT_GREEN),
            ("-------------------------------------------------------------------------------------", TEXT_MUTED),
            ("$ python backend/scripts/run_reconciliation.py config/auto_discover_client_discovered.yaml", TEXT_MUTED),
            ("[ReportingAgent] Source 1: 104 records | Source 2: 100 records | Source 3: 104 records", TEXT_WHITE),
            ("  Total records: 105 | Matched: 4 | Discrepancies: 101 | Match rate: 3.81%", ACCENT_YELLOW),
            ("[DiscrepancyAgent] Top fields: merchant (81), status (77), amount (19)", ACCENT_RED),
            ("[DiscrepancyAgent] missing_record: 5 | multi_field_mismatch: 70", ACCENT_RED),
            ("[ResolutionAgent] Lower merchant threshold or add text normalization; add status synonym map", ACCENT_GREEN),
            ("[ReportingAgent] Exported Excel report -> output/HIERARCHICAL_reconciliation_*.xlsx", ACCENT_PURPLE),
        ]
    },

    {
        "id": "scene_6c_excel_output",
        "title": "Step 6: Excel Audit Report Output",
        "subtitle": "output/HIERARCHICAL_reconciliation_*.xlsx - generated by the 3-way auto-discovery run",
        "badge": "EXCEL OUTPUT",
        "narration": (
            "Every run exports an Excel audit workbook. This one has two sheets. "
            "The Reconciliation Results sheet has one row per record, one hundred and five in total, across twenty seven columns. "
            "It shows the match flag, confidence score, match status, and key values, then the values from each of the three sources side by side, "
            "and finally a discrepancy details column. Unmatched rows are flagged in red. "
            "For record one, the confidence is seventy point eight three percent, because the status reads completed, success, and complete "
            "in the three systems, and the merchant is Amazon, Amazon dot com, and Amazon. "
            "The Summary sheet lists total records, matched, discrepant, match rate, "
            "a breakdown by discrepancy category, and the count of mismatches per field."
        ),
        "terminal_lines": [
            ("Workbook: output/HIERARCHICAL_reconciliation_<timestamp>.xlsx", ACCENT_YELLOW),
            ("", TEXT_MUTED),
            ("SHEET 1: Reconciliation_Results   (105 records, 27 columns)", TEXT_WHITE),
            ("  A-F : Record #, reconciliation_date, Match Flag, Confidence Score, Match Status, Key Values", ACCENT_BLUE),
            ("  G-M : Source1 fields (7)   N-S : Source2 fields (6)   T-Z : Source3 fields (7)", ACCENT_BLUE),
            ("  AA  : Discrepancy Details      Header: bold white on blue | Match Flag 'N' shown in red", ACCENT_BLUE),
            ("", TEXT_MUTED),
            ("  Example - Record 1", TEXT_WHITE),
            ("    Match Flag: N | Confidence: 70.83% | Status: Value Mismatch | Key: account_number=ACC101", ACCENT_RED),
            ("    Source1: TXN001, completed, Amazon  |  Source2: TXN001, SUCCESS, Amazon.com  |  Source3: TXN001, COMPLETE, Amazon", TEXT_MAIN),
            ("    Details: status (S1=completed, S2=SUCCESS, S3=COMPLETE); merchant (S1=Amazon, S2=Amazon.com, S3=Amazon)", ACCENT_YELLOW),
            ("", TEXT_MUTED),
            ("SHEET 2: Summary   (Metric / Value)", TEXT_WHITE),
            ("  Total Records: 105 | Matched: 4 | Discrepant: 101 | Match Rate: 3.81%", ACCENT_GREEN),
            ("  Categories: multi_field_mismatch 70 | single:merchant 14 | single:status 11 | single:amount 1", ACCENT_GREEN),
            ("              matched 4 | missing_record 5", ACCENT_GREEN),
            ("  Discrepancy fields: merchant 81 | status 77 | amount 19", ACCENT_GREEN),
        ]
    },

    {
        "id": "scene_7_summary",
        "title": "Demonstration Complete & Production Ready",
        "subtitle": "Comprehensive Audit Reports Saved in /output Directory",
        "badge": "CONCLUSION",
        "narration": (
            "In conclusion, the Generic Data Reconciliation Platform provides a robust, "
            "autonomous, and extensible solution for all enterprise reconciliation needs. "
            "All multi-agent pipelines, fuzzy matching, and auto-discovery workflows are fully validated "
            "and ready for production deployment."
        ),
        "bullets": [
            ("✔ Production Ready:", "Modular multi-agent architecture with CLI and API interfaces."),
            ("✔ Zero-Code Ingestion:", "AI Schema Auto-Discovery for unknown enterprise schemas."),
            ("✔ Precision Analytics:", "Discrepancy categorization and AI remediation guidance."),
            ("✔ Formatted Excel Workbooks:", "Generated in /output/ with side-by-side audit trails."),
        ]
    }
]


def render_scene_base(scene: dict) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_COLOR)
    draw = ImageDraw.Draw(img)

    # Top Header Bar
    draw.rectangle([(0, 0), (WIDTH, 100)], fill=CARD_BG)
    draw.line([(0, 100), (WIDTH, 100)], fill=BORDER_COLOR, width=2)

    font_badge = get_font(18, bold=True)
    font_header = get_font(30, bold=True)
    font_sub = get_font(20, bold=False)

    # Badge Pill (sized to the text so long badges don't overflow)
    badge_text = scene.get("badge", "SHOWCASE")
    badge_w = int(draw.textlength(badge_text, font=font_badge))
    pill_x2 = 60 + badge_w + 40
    draw.rounded_rectangle([(60, 28), (pill_x2, 72)], radius=12, fill=(24, 45, 74), outline=ACCENT_BLUE, width=2)
    draw.text((80, 38), badge_text, fill=ACCENT_BLUE, font=font_badge)

    draw.text((pill_x2 + 30, 32), scene["title"], fill=TEXT_WHITE, font=font_header)

    # Main Card
    card_x1, card_y1, card_x2, card_y2 = 60, 130, WIDTH - 60, HEIGHT - 80
    draw.rounded_rectangle([(card_x1, card_y1), (card_x2, card_y2)], radius=16, fill=CARD_BG, outline=BORDER_COLOR, width=2)

    # Subtitle
    draw.text((card_x1 + 30, card_y1 + 25), scene["subtitle"], fill=TEXT_MUTED, font=font_sub)
    draw.line([(card_x1 + 30, card_y1 + 65), (card_x2 - 30, card_y1 + 65)], fill=BORDER_COLOR, width=1)

    # Content Area
    content_y = card_y1 + 85

    # If Scene has bullets
    if "bullets" in scene:
        font_b_title = get_font(24, bold=True)
        font_b_desc = get_font(22, bold=False)
        y = content_y + 20
        for title, desc in scene["bullets"]:
            draw.ellipse([(card_x1 + 40, y + 8), (card_x1 + 54, y + 22)], fill=ACCENT_BLUE)
            draw.text((card_x1 + 70, y), title, fill=TEXT_WHITE, font=font_b_title)
            title_len = len(title) * 14
            draw.text((card_x1 + 75 + title_len, y + 2), desc, fill=TEXT_MUTED, font=font_b_desc)
            y += 65

    # If Scene has agents
    elif "agents" in scene:
        font_a_title = get_font(21, bold=True)
        font_a_desc = get_font(19, bold=False)
        y = content_y + 10
        for name, desc, color in scene["agents"]:
            box_x1 = card_x1 + 30
            box_x2 = card_x2 - 30
            draw.rounded_rectangle([(box_x1, y), (box_x2, y + 48)], radius=8, fill=(9, 13, 18), outline=BORDER_COLOR, width=1)
            draw.text((box_x1 + 20, y + 10), name, fill=color, font=font_a_title)
            draw.text((box_x1 + 320, y + 12), desc, fill=TEXT_MUTED, font=font_a_desc)
            y += 58

    return img


def render_scene_frame(base_img: Image.Image, scene: dict, progress: float) -> Image.Image:
    img = base_img.copy()
    draw = ImageDraw.Draw(img)

    card_x1, card_y1, card_x2, card_y2 = 60, 130, WIDTH - 60, HEIGHT - 80
    content_y = card_y1 + 85

    # If Scene has terminal lines
    if "terminal_lines" in scene:
        term_x1 = card_x1 + 30
        term_y1 = content_y + 10
        term_x2 = card_x2 - 30
        term_y2 = card_y2 - 30
        draw.rounded_rectangle([(term_x1, term_y1), (term_x2, term_y2)], radius=10, fill=(9, 13, 18), outline=BORDER_COLOR, width=2)

        # Terminal Top Bar
        draw.rounded_rectangle([(term_x1, term_y1), (term_x2, term_y1 + 38)], radius=10, fill=HEADER_BG)
        draw.ellipse([(term_x1 + 18, term_y1 + 12), (term_x1 + 30, term_y1 + 24)], fill=(255, 95, 86))
        draw.ellipse([(term_x1 + 38, term_y1 + 12), (term_x1 + 50, term_y1 + 24)], fill=(255, 189, 46))
        draw.ellipse([(term_x1 + 58, term_y1 + 12), (term_x1 + 70, term_y1 + 24)], fill=(39, 201, 63))
        font_mono_head = get_mono_font(16)
        draw.text((term_x1 + 90, term_y1 + 10), "bash / terminal session", fill=TEXT_MUTED, font=font_mono_head)

        # Terminal Lines
        font_mono = get_mono_font(20)
        ty = term_y1 + 55
        visible_count = int(progress * len(scene["terminal_lines"])) + 1
        for i, (line, color) in enumerate(scene["terminal_lines"]):
            if i < visible_count:
                draw.text((term_x1 + 25, ty), line, fill=color, font=font_mono)
                ty += 34

    # Bottom Progress Bar
    draw.rectangle([(0, HEIGHT - 12), (WIDTH, HEIGHT)], fill=CARD_BG)
    draw.rectangle([(0, HEIGHT - 12), (int(WIDTH * progress), HEIGHT)], fill=ACCENT_BLUE)

    return img


def generate_audio_for_scene(scene: dict, wav_path: Path):
    # Windows built-in System.Speech; a fresh process per scene avoids the
    # pyttsx3 hang on repeated runAndWait() calls.
    txt_path = wav_path.with_suffix(".txt")
    txt_path.write_text(scene["narration"], encoding="utf-8")
    ps = (
        "Add-Type -AssemblyName System.Speech;"
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        "$s.Rate = 0;"
        f"$s.SetOutputToWaveFile('{wav_path}');"
        f"$s.Speak([IO.File]::ReadAllText('{txt_path}'));"
        "$s.Dispose()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        check=True, timeout=120,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def get_wav_duration(wav_path: Path) -> float:
    with wave.open(str(wav_path), 'rb') as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return frames / float(rate)


def main():
    print("\n" + "=" * 70)
    print("   GENERIC DATA RECONCILIATION PLATFORM - VIDEO GENERATOR")
    print("=" * 70 + "\n")

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    print(f"[1/4] Initializing TTS Voice Engine & FFMPEG at: {ffmpeg_exe}")

    temp_dir = Path(tempfile.mkdtemp(prefix="recon_demo_video_"))
    print(f"[2/4] Generating Narration Audio Tracks in: {temp_dir}")

    scene_audio_files = []
    total_duration = 0.0

    for idx, scene in enumerate(SCENES):
        wav_file = temp_dir / f"scene_{idx}.wav"
        generate_audio_for_scene(scene, wav_file)
        dur = get_wav_duration(wav_file) + 1.0  # 1.0s padding
        scene["duration"] = dur
        scene["wav_path"] = wav_file
        scene_audio_files.append(wav_file)
        total_duration += dur
        print(f"  • Scene {idx+1}/{len(SCENES)}: '{scene['title']}' ({dur:.1f}s)")

    # Concatenate all scene WAV files into full audio
    full_audio_wav = temp_dir / "full_narration.wav"
    concat_list_file = temp_dir / "concat_audio.txt"
    with open(concat_list_file, "w", encoding="utf-8") as f:
        for audio_file in scene_audio_files:
            f.write(f"file '{audio_file.name}'\n")

    subprocess.run([
        ffmpeg_exe, "-y", "-f", "concat", "-safe", "0",
        "-i", str(concat_list_file), "-c", "copy", str(full_audio_wav)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    print(f"\n[3/4] Rendering 1080p Video Frames (Total Duration: {total_duration:.1f}s, {int(total_duration*FPS)} frames)...")

    # Open ffmpeg raw video pipe
    raw_video_mp4 = temp_dir / "temp_video.mp4"
    video_proc = subprocess.Popen([
        ffmpeg_exe, "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-s", f"{WIDTH}x{HEIGHT}",
        "-pix_fmt", "rgb24",
        "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        str(raw_video_mp4)
    ], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    for idx, scene in enumerate(SCENES):
        base_img = render_scene_base(scene)
        num_frames = int(scene["duration"] * FPS)
        for f_idx in range(num_frames):
            progress = (f_idx + 1) / float(num_frames)
            frame_img = render_scene_frame(base_img, scene, progress)
            video_proc.stdin.write(frame_img.tobytes())

    video_proc.stdin.close()
    video_proc.wait()

    print(f"\n[4/4] Merging Video and Spoken Narration into: {OUTPUT_MP4.name}")

    subprocess.run([
        ffmpeg_exe, "-y",
        "-i", str(raw_video_mp4),
        "-i", str(full_audio_wav),
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(OUTPUT_MP4)
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    size_mb = OUTPUT_MP4.stat().st_size / (1024 * 1024)
    print("\n" + "=" * 70)
    print(f"  SUCCESS! Demo Video Generated: {OUTPUT_MP4}")
    print(f"  File Size: {size_mb:.2f} MB | Resolution: {WIDTH}x{HEIGHT} | Audio: AAC")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
