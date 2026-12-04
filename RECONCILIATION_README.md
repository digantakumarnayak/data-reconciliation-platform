# Generic Data Reconciliation Platform

An AI-assisted, config-driven platform that performs two-way and three-way data reconciliation across source systems — detecting discrepancies, classifying mismatches, generating fix recommendations, and exporting an Excel audit workbook. It runs from the command line or from a browser-based workbench (prototype).

---

## Overview

The platform matches records from **two or three data sources**, compares configured fields, and reports discrepancies with confidence scores and recommended actions. All business logic is defined in YAML config files — no code changes are needed to onboard a new client or dataset.

```
YAML Config → Ingest CSVs → Match Records → Detect Discrepancies → Recommend Fixes → Excel Report
```

---

## Quick Start

```powershell
# Install dependencies
pip install -r backend/requirements.txt

# Verify the core engine (4 built-in test suites)
python backend/scripts/test_platform.py

# Run reconciliation (no LLM needed for normal runs)
python backend/scripts/run_reconciliation.py config/my_client.yaml

# Enable LLM features (AI recommendations + semantic matching + auto-discovery)
$env:LLM_PROVIDER = "ollama"
python backend/scripts/run_reconciliation.py config/my_client.yaml
```

Each run prints a console report and writes an Excel workbook to `output/` (see [Excel Output Report](#excel-output-report)). To use the browser front end instead, see [Web Workbench](#web-workbench-prototype).

---

## Available Configs

| Config | Strategy | Dataset |
|--------|----------|---------|
| `config/my_client.yaml` | Hierarchical | Banking transactions (3 sources) |
| `config/composite_client.yaml` | Composite | Payment systems (3 sources) |
| `config/fuzzy_client.yaml` | Fuzzy | Expense claims, email key (3 sources) |
| `config/auto_discover_client.yaml` | Auto-discover | Banking transactions (3 sources) |
| `config/auto_discover_client_discovered.yaml` | Hierarchical | Reviewed output of the banking auto-discovery; run this one |
| `config/auto_discover_cgm_client.yaml` | Auto-discover | Consumer Global Market (3 sources) |
| `config/case_a_implicit_key.yaml` | Hierarchical | Transactions vs payments, implicit key (2 sources) |
| `config/case_b_date_bucketed.yaml` | Auto-discover | 13 transactions vs 4 daily summaries, many-to-one roll-up (2 sources) |
| `config/case_b_date_bucketed_discovered.yaml` | Composite | Reviewed output of Case B |
| `config/ecommerce_1to1_autodiscover.yaml` | Auto-discover | E-commerce orders vs payment settlements (2 sources) |
| `config/ecommerce_1to1_autodiscover_discovered.yaml` | Hierarchical | Reviewed output of the e-commerce discovery |
| `config/travel_bank_recon_discover.yaml` | Auto-discover | Travel vendor vs bank transactions (2 sources) |

`config/example.client.yaml`, `config/client_complex_matching.yaml` and `config/client_retail.yaml` are structural templates and have no sample data attached.

**Date-bucketed (many-to-one) data:** when source 1 has several rows per key and source 2 has one summary row per key, the CLI automatically sums source 1 by key before matching (for example, transactions against a daily summary).

---

## Matching Strategies

### Hierarchical
Three-level fallback lookup for data with a shared transaction ID.

| Level | Type | Example |
|-------|------|---------|
| 1 — Primary | Single field, exact | `transaction_id = TXN001` |
| 2 — Secondary | Single field, exact | `account_number = ACC101` |
| 3 — Composite fallback | Multi-field join | `txn_date + amount = 2026-01-01\|100.00` |

### Composite
Matches exclusively via a combination of fields (e.g. date + amount). Used when each source has its own local reference ID that does not appear in the other sources.

### Fuzzy
Matches on a key field that is stored slightly differently across systems (e.g. email addresses with different domain suffixes). Uses `rapidfuzz.token_set_ratio`.

### Hybrid
Phase 1 runs the fuzzy strategy (or hierarchical when no fuzzy key is configured). Phase 2 passes the records left unmatched to the `HybridAgent`, which uses an LLM to find 1:1, 1:N and N:1 matches. Without an LLM, Phase 2 is skipped and the leftovers are reported as unmatched rows.

### LLM (no key)
Used from the web workbench when the sources share no usable key ("No key - LLM decides"). The LLM proposes the matches. Requires `LLM_PROVIDER`.

Valid `strategy_mode` values are `hierarchical`, `composite`, `fuzzy`, `hybrid`, `llm` and `weighted` (see [Known Limitations](#known-limitations)).

---

## Field Match Types

| Type | Use case | Config options |
|------|----------|----------------|
| `exact` | IDs, codes, references | — |
| `fuzzy` | Names, emails with slight differences | `similarity_threshold` (0.0–1.0) |
| `numeric` | Monetary amounts, quantities | `tolerance` (e.g. `0.01`) |
| `date` | Dates and timestamps | 24-hour tolerance built-in |
| `categorical` | Status fields — case-insensitive exact match | — |
| `semantic` | Free-text with same meaning but different wording | LLM required; falls back to fuzzy if unavailable |

---

## Auto-Discovery

When a config has `auto_discover: true`, the **SchemaDiscoveryAgent** uses an LLM to infer matching keys, comparison fields, match types, and strategy from source data headers and sample rows.

### Two-Step Workflow

Auto-discovery **stops after generating the YAML** and waits for human review. This prevents incorrect LLM output from silently producing wrong reconciliation results.

```powershell
# Step 1: LLM discovers schema → saves _discovered.yaml → exits
$env:LLM_PROVIDER = "ollama"
python backend/scripts/run_reconciliation.py config/auto_discover_client.yaml

# Step 2: Review config/auto_discover_client_discovered.yaml
#   - Verify primary / secondary / composite key structure
#   - Check match types (exact vs fuzzy vs numeric)
#   - Add any missing comparison fields

# Step 3: Run reconciliation with the approved config (no LLM needed)
python backend/scripts/run_reconciliation.py config/auto_discover_client_discovered.yaml
```

### Speed Note

Auto-discovery is slow — typically **30–120 seconds** with a local Ollama model:
- Ollama cold start: 30–60s to load the model into memory on first call
- `llama3.2` on CPU: 30–90s to generate the response (2GB model, CPU inference)

After the first successful discovery, always reuse the saved `_discovered.yaml`. Auto-discovery is a one-time setup step — not something to run on every reconciliation.

To use a faster model: `$env:LLM_PROVIDER="watsonx"` (IBM watsonx) or `$env:LLM_PROVIDER="openai"` (OpenAI) — both respond in 2–5 seconds with better output quality.

---

## When is the LLM Used?

| Feature | LLM required? | Fallback when no LLM |
|---------|---------------|----------------------|
| Auto-discovery (`auto_discover: true`) | **Required** | Error — cannot run without LLM |
| Semantic field matching (`match_type: semantic`) | **Required** | Falls back to fuzzy (threshold 0.60) |
| `hybrid` strategy, LLM pass | Optional | Rule-based phase only; leftovers reported as unmatched |
| `llm` strategy (web workbench) | **Required** | Error — cannot run without LLM |
| Resolution recommendations | **Required** for AI advice | Rule-based pattern matching on field names and discrepancy counts |
| Record matching (exact / fuzzy / numeric / date / categorical) | Not used | Always rule-based |
| Discrepancy detection and classification | Not used | Always rule-based |

---

## Config File Structure

```yaml
client:
  name: "My Client"
  id: "my_client_001"
  version: "1.0.0"

matching_strategy:
  strategy_mode: hierarchical   # hierarchical | composite | fuzzy | hybrid | llm | weighted
  auto_discover: false          # true = LLM discovers keys (stops after, awaits review)
  min_confidence_score: 0.85

matching_keys:
  # Primary key
  - field_group: transaction_id
    source1_field: transaction_id
    source2_field: txn_id
    source3_field: trans_id
    match_type: exact
    is_primary: true

  # Secondary key (fallback)
  - field_group: account_number
    source1_field: account_number
    source2_field: acct_num
    source3_field: account_ref
    match_type: exact
    is_primary: false

  # Composite key (last-resort fallback)
  - field_group: composite_date_amount
    source1_field: txn_date
    source2_field: transaction_date
    source3_field: trans_date
    match_type: exact
    is_primary: false
    composite_key_fields:
      - { source1_field: txn_date,  source2_field: transaction_date,   source3_field: trans_date }
      - { source1_field: amount,    source2_field: transaction_amount,  source3_field: amt }

comparison_fields:
  - field_group: amount
    source1_field: amount
    source2_field: transaction_amount
    source3_field: amt
    match_type: numeric
    tolerance: 0.01
    severity: critical

  - field_group: status
    source1_field: status
    source2_field: transaction_status
    source3_field: status_code
    match_type: categorical
    severity: medium

data_sources:
  source1:
    name: "Core Banking System"
    type: file
    file_path: test_data/source1.csv
    enabled: true
    priority: 1
  source2:
    name: "Payment Gateway"
    type: file
    file_path: test_data/source2.csv
    enabled: true
    priority: 2
  source3:
    name: "Accounting System"
    type: file
    file_path: test_data/source3.csv
    enabled: true
    priority: 3
```

---

## Excel Output Report

Every command-line run exports an Excel audit workbook. Nothing extra needs to be configured.

| Item | Value |
|------|-------|
| Location | `output/` (created automatically, project root) |
| File name | `<STRATEGY>_reconciliation_<YYYYMMDDHHMMSS>.xlsx`, e.g. `HIERARCHICAL_reconciliation_20261126102947.xlsx` |
| Written by | `ReportingAgent.export_excel()` in `backend/src/agents/reporting_agent.py` |
| Sheets | `Reconciliation_Results`, `Summary` and `Resolution_Recommendations` |

Each run creates a new timestamped file, so earlier workbooks are never overwritten.

### Sheet 1: `Reconciliation_Results`

One row per record. The column count depends on the source files. The 3-way banking example (105 records) has 27 columns:

| Columns | Content |
|---------|---------|
| A–F | `Record #`, `reconciliation_date`, `Match Flag`, `Confidence Score`, `Match Status`, `Key Values` |
| G onward | One block of columns per source, prefixed `Source1_`, `Source2_`, `Source3_` (the source's own column names, so 7 + 6 + 7 in the example) |
| Last | `Discrepancy Details` |

| Column | Meaning |
|--------|---------|
| `Match Flag` | `Y` when every compared field agrees, `N` otherwise |
| `Confidence Score` | Percentage text such as `70.83%` |
| `Match Status` | `Matched`, `Value Mismatch`, or `Missing Record` (the record is absent from at least one source) |
| `Key Values` | The key(s) used to match, e.g. `account_number=ACC101` |
| `Discrepancy Details` | One entry per differing field, e.g. `status: (S1=completed, S2=SUCCESS, S3=COMPLETE); merchant: (S1=Amazon, S2=Amazon.com, S3=Amazon)`. Two-source runs use `(S1=… vs S2=…)`. `None` when the record matches |

Formatting: header row is bold white on IBM blue (`#0F62FE`); the `Match Flag` cell is green for `Y` and red for `N`; light grey cell borders; column widths auto-fit (12–45 characters).

Example (record 1 of the banking run): Match Flag `N`, Confidence `70.83%`, Match Status `Value Mismatch`, because status reads `completed / SUCCESS / COMPLETE` and merchant reads `Amazon / Amazon.com / Amazon` across the three systems.

### Sheet 2: `Summary`

A two-column `Metric` / `Value` table:

| Metric | Example |
|--------|---------|
| Client Name, Strategy Mode, Execution Date & Time | `Auto Discovery Client`, `HIERARCHICAL`, `2026-11-26 10:29:47` |
| Total Records / Matched Records / Discrepant Records | `105` / `4` / `101` |
| Match Rate | `3.81%` |
| `Category: <name>` (one row per category) | `multi_field_mismatch` 70, `single_field_mismatch:merchant` 14, `single_field_mismatch:status` 11, `single_field_mismatch:amount` 1, `matched` 4, `missing_record` 5 |
| `Discrepancy Field: <name>` (one row per field) | `merchant` 81, `status` 77, `amount` 19 |

### Sheet 3: `Resolution_Recommendations`

The same fix advice the `ResolutionAgent` prints to the console, one row per discrepancy pattern, so it travels with the audit file:

| Column | Meaning |
|--------|---------|
| `#` | Row number |
| `Field / Category` | The discrepant field (e.g. `merchant_name`, `status`, `amount`) or `missing_record` |
| `Records Affected` | How many records show it (blank for `missing_record`, whose count is in the text) |
| `Recommendation` | The advice: rule-based text built from the config (tolerance, similarity threshold, match type), or LLM-generated when `LLM_PROVIDER` is set |

Example (banking run): `status` (77 records) → add a normalization/synonym map or use case-insensitive equivalence; `amount` (19 records) → review whether the tolerance (currently 0.01) should be widened.

### How a reviewer uses it

1. Start with the `Summary` sheet to see how large the problem is and which fields cause most of it. Then read `Resolution_Recommendations` for the suggested fixes.
2. On `Reconciliation_Results`, filter `Match Flag` to `N` to list only the records that need attention.
3. Read `Discrepancy Details` and compare it with the source columns beside it.
4. Sort by `Confidence Score`, add reviewer notes in spare columns, and share the file. It is an ordinary `.xlsx`.

> The web workbench writes a different workbook layout. See [Web Workbench](#web-workbench-prototype).

---

## Web Workbench (Prototype)

A browser front end over the same reconciliation engine. A business user uploads files, picks a strategy and fields, runs the job and downloads the Excel result, with no YAML or terminal. It is a **prototype**, not a production product.

```powershell
# From the project root, with dependencies installed
cd backend
python -m uvicorn src.web_app:app --host 127.0.0.1 --port 8000
# Open http://127.0.0.1:8000
```

> Always pass `--host 127.0.0.1`. Running `python src/web_app.py` instead uses `HOST` from `backend/src/core/config.py`, which defaults to `0.0.0.0` (all interfaces). The prototype has no authentication.

### What the user does

| Step | Tab / action | Details |
|------|--------------|---------|
| 1. Source files and layouts | Source Processing | Upload 2 or 3 files (source 3 is optional). Optionally upload an **input layout** (field list per source, with `File 1`, `File 2`, `File 3` headings) that feeds the field dropdowns, and an **output layout** (one column name per line, `#` for comments) that sets the workbook columns |
| 2. Matching configuration | Matching Configuration | Choose a strategy, define matching keys (primary / secondary / tertiary / composite / fuzzy / none-LLM) and comparison fields with a match type, tolerance or similarity threshold. **Save** writes `backend/runtime/configs/workbench_client.yaml` |
| 3. Run and download | Source Processing | Tick the output columns, run, then download the workbook |

Strategies offered in the dropdown: Hierarchical, Composite, Fuzzy, Hybrid (rules + LLM) and "No key - LLM decides". Hybrid runs without an LLM (the LLM pass is skipped). "No key" and auto-discovery need `LLM_PROVIDER` to be set. A hierarchical config whose keys are all fuzzy is promoted to the fuzzy strategy automatically.

### Workbench output workbook

| Item | Value |
|------|-------|
| Location | `backend/runtime/outputs/reconciliation_<YYYYMMDDHHMMSS>.xlsx` (UTC) |
| Sheet | One sheet, `Reconciliation` (no `Summary` sheet) |
| Per-source columns | `f1_<field>`, `f2_<field>`, `f3_<field>`, or exactly the columns in the uploaded output layout / ticked in the UI |
| System columns (always added) | `reconciliation_date`, `match_flag` (`Y` / `N`), `match_status_reason` |
| Formatting | Bold white header on IBM blue, auto-fit widths (capped at 50) |

`match_status_reason` values: `All Matched`; `Mismatch — <field: [v1 | v2 | v3]>`; `Source 1 & 2 matched — missing in Source 3`; `Source 1 & 3 matched — missing in Source 2`; `Source 2 & 3 matched — not in Source 1`; `Record only in Source 1/2/3`; and `LLM Matched (1:N)` or `(N:1)` with the model's reason for aggregated matches.

API endpoints: `POST /api/config/workbench`, `POST /api/jobs/run`, `GET /api/jobs/download/{job_id}`, and `/api/layouts/*` for layout upload, status, fields and output columns.

### Not yet in the prototype

- Scheduler integration (runs are started by hand).
- Database extraction (sources are uploaded CSV files; `database_adapter.py` exists but is not wired into the CLI or the workbench).
- Access control and run history (jobs are held in memory and lost on restart).

---

## Agent Architecture

| Agent | File | Responsibility |
|-------|------|----------------|
| **OrchestratorAgent** | `orchestrator_agent.py` | Central coordinator — wires all agents together, drives the reconciliation pipeline |
| **ConfigAgent** | `config_agent.py` | Loads and validates the client YAML; fails fast on invalid match types or severities |
| **SchemaDiscoveryAgent** | `schema_discovery_agent.py` | LLM-powered auto-discovery — samples schemas, infers keys/fields/strategy, applies post-processing corrections, saves `_discovered.yaml` |
| **MatchingAgent** | `matching_agent.py` | Translates YAML config into `FieldMapping` objects; assigns `key_priority` (1=primary, 2=secondary) |
| **MatchingEngine** | `core/matching_engine.py` | Core comparison engine — all 6 match types, composite FIFO lookup, fuzzy key scan, semantic LLM match |
| **DiscrepancyAgent** | `discrepancy_agent.py` | Classifies results (matched / missing_record / single_field_mismatch / multi_field_mismatch); counts top discrepancy fields |
| **ResolutionAgent** | `resolution_agent.py` | LLM-powered or rule-based fix recommendations |
| **HybridAgent** | `hybrid_agent.py` | Second pass of the `hybrid` strategy — asks the LLM to match the records the rules left over (1:1, 1:N, N:1) |
| **ReportingAgent** | `reporting_agent.py` | Console output (per-record results, summary totals) and the Excel audit workbook export |

---

## Project Structure

```
data-reconciliation-platform/
├── backend/
│   ├── requirements.txt
│   ├── scripts/
│   │   ├── run_reconciliation.py          # Unified CLI entry point
│   │   └── test_platform.py               # Built-in 4-suite test run
│   └── src/
│       ├── web_app.py                     # Web workbench (FastAPI)
│       ├── agents/
│       │   ├── orchestrator_agent.py
│       │   ├── config_agent.py
│       │   ├── schema_discovery_agent.py  # Auto-discovery
│       │   ├── matching_agent.py
│       │   ├── discrepancy_agent.py
│       │   ├── resolution_agent.py
│       │   ├── hybrid_agent.py            # LLM pass of the hybrid strategy
│       │   └── reporting_agent.py         # Console output + Excel export
│       ├── core/
│       │   ├── matching_engine.py         # All match type logic
│       │   ├── client_config_loader.py    # Pydantic config models
│       │   └── config.py                  # App settings (HOST, PORT, ...)
│       ├── adapters/
│       │   ├── csv_adapter.py             # CSV ingestion (utf-8-sig, BOM-safe)
│       │   └── database_adapter.py        # Not yet wired into the CLI / workbench
│       ├── llm/
│       │   └── llm_client.py              # Provider-agnostic LLM wrapper
│       └── models/
│           └── reconciliation.py          # MatchResult, FieldMapping, MatchType, etc.
├── config/                                # See "Available Configs"
├── test_data/                             # Sample CSV datasets for every config
├── output/                                # CLI Excel workbooks (generated)
├── scripts/                               # Demo walkthrough and demo video generators
└── backend/runtime/                       # Web workbench uploads, configs, layouts, outputs (generated)
```

---

## LLM Providers

| Provider | Setup | Notes |
|----------|-------|-------|
| Ollama (local) | `$env:LLM_PROVIDER="ollama"` | Default model: `llama3.2`. Slow on CPU. Best for offline/dev use. |
| IBM watsonx | `$env:LLM_PROVIDER="watsonx"` + `WATSONX_API_KEY` + `WATSONX_PROJECT_ID` | Default: `granite-3-3-8b-instruct`. Recommended for production. 2–5s response. |
| OpenAI | `$env:LLM_PROVIDER="openai"` + `OPENAI_API_KEY` | Default: `gpt-4o-mini`. 2–5s response. |

---

## Demo Video

`IBM_Reconciliation_Platform_Demo_v4.mp4` (about 17 minutes, 1080p) walks through the whole platform:

1. The problem, the solution, config-driven onboarding, and the six field match types.
2. The rule-based core and where an LLM is (and is not) used.
3. The eight-agent pipeline.
4. Live demo: built-in test suite, 3-way hierarchical run, fuzzy matching, and two AI auto-discovery examples.
5. The Excel audit workbook: both sheets, the discrepancy column, matched and missing records, and how a reviewer uses it.
6. The web workbench: source files and layouts, matching configuration, run and download, what it adds, where it stands today, and planned next steps.
7. Closing summary.

Supporting files: `scripts/demo_walkthrough.py` (timed terminal walkthrough, started by `scripts/record_screen_demo.ps1`) and `scripts/generate_demo_video.py` (slide-based narrated video). `demo_presentation_with_audio_and_UI.mp4` is the source of the web workbench section.

---

## Known Limitations

- Source files must be CSV. The web upload box accepts `.xlsx` / `.xls` file names, but the CSV adapter reads them as CSV text.
- Database extraction and scheduling are planned, not built.
- `strategy_mode: weighted` is accepted by the config validator, but the CLI has no separate weighted runner and treats it as hierarchical.
- Auto-discovery and `llm` strategy need an LLM provider. The supported providers are Ollama, IBM watsonx and OpenAI (see below).
- The web workbench is a single-user prototype with no authentication or run history.

---

## License

Proprietary — IBM Internal use only.
