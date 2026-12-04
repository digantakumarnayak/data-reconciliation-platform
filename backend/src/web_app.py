"""
Simple web UI and API for running reconciliation jobs.
"""
import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import yaml
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.adapters.csv_adapter import CSVAdapter
from src.agents.orchestrator_agent import OrchestratorAgent
from src.core.client_config_loader import ClientConfiguration
from src.core.config import settings
from src.llm.llm_client import LLMClient
from src.models.reconciliation import DataSourceConfig, SourceType

app = FastAPI(title="Reconciliation UI", version="1.0.0")

BASE_DIR = Path(__file__).resolve().parent.parent
RUNTIME_DIR = BASE_DIR / "runtime"
UPLOAD_DIR = RUNTIME_DIR / "uploads"
OUTPUT_DIR = RUNTIME_DIR / "outputs"
CONFIG_DIR = RUNTIME_DIR / "configs"
LAYOUT_DIR = RUNTIME_DIR / "layouts"
for directory in (UPLOAD_DIR, OUTPUT_DIR, CONFIG_DIR, LAYOUT_DIR):
    directory.mkdir(parents=True, exist_ok=True)

# Persistent layout store: keys are "input" and "output"
# Pre-populate from any files already in LAYOUT_DIR (survives server restarts)
LAYOUT_STORE: Dict[str, Dict[str, str]] = {}
for _lt in ("input", "output"):
    _existing = sorted(LAYOUT_DIR.glob(f"{_lt}_layout_*"))
    if _existing:
        _p = _existing[-1]
        LAYOUT_STORE[_lt] = {"filename": _p.name, "path": str(_p)}

JOB_STORE: Dict[str, Dict[str, Any]] = {}


class ConfigUpdateRequest(BaseModel):
    client: Dict[str, Any]
    matching_strategy: Dict[str, Any]
    matching_keys: List[Dict[str, Any]]
    comparison_fields: List[Dict[str, Any]]


def _sanitize_filename(name: str) -> str:
    return Path(name).name.replace(" ", "_")


async def _save_upload(upload: UploadFile, destination: Path) -> Path:
    with destination.open("wb") as target:
        while True:
            chunk = await upload.read(1024 * 1024)
            if not chunk:
                break
            target.write(chunk)
    await upload.close()
    return destination


def _build_output_rows(
    results: List[Any],
    selected_columns: List[str] | None = None,
    output_layout_path: "Path | None" = None,
) -> "pd.DataFrame":
    """
    Build the output DataFrame from reconciliation results.

    Column naming convention for per-source fields mirrors the output layout
    file prefixes: f1_<field>, f2_<field>, f3_<field>.

    Row types and their match_status_reason:
      s1+s2+s3 match      → "All Matched"
      s1+s2+s3 mismatch   → "Mismatch — <field details>"
      s1 only (no s2/s3)  → "Record missing in Source 2 and Source 3"
      s2+s3 only (no s1)  → "Record not in Source 1" (with is_match reflecting s2↔s3)
      s2 only             → "Record missing in Source 1 and Source 3"
      s3 only             → "Record missing in Source 1 and Source 2"

    System columns always appended:
      - reconciliation_date  : today's date YYYY-MM-DD
      - match_flag           : Y / N
      - match_status_reason  : human-readable status
    """
    from datetime import date as _date

    today = _date.today().isoformat()

    rows: List[Dict[str, Any]] = []
    for result in results:
        src1 = getattr(result, "source1_data", None) or {}
        src2 = getattr(result, "source2_data", None) or {}
        src3 = getattr(result, "source3_data", None) or {}
        grouped = getattr(result, "grouped_records", None) or []
        match_type_label = getattr(result, "match_type_label", None)

        s1 = result.source1_present
        s2 = result.source2_present
        s3 = result.source3_present

        row: Dict[str, Any] = {}

        # For 1:N: src1 is the single source-1 record; the N source-2 records live
        # in grouped_records — comma-join each field across the group for display.
        # For N:1: src2 is the single source-2 record; grouped_records holds N s1 recs.
        if match_type_label == "1:N" and grouped:
            for field, value in src1.items():
                row[f"f1_{field}"] = value
            # Collect all unique field names across the N source-2 records
            all_f2_keys: List[str] = []
            for rec in grouped:
                for k in rec:
                    if k not in all_f2_keys:
                        all_f2_keys.append(k)
            for field in all_f2_keys:
                row[f"f2_{field}"] = ", ".join(str(rec.get(field, "")) for rec in grouped)
            for field, value in src3.items():
                row[f"f3_{field}"] = value
        elif match_type_label == "N:1" and grouped:
            # grouped holds the N source-1 records; src2 is the single source-2 record
            all_f1_keys: List[str] = []
            for rec in grouped:
                for k in rec:
                    if k not in all_f1_keys:
                        all_f1_keys.append(k)
            for field in all_f1_keys:
                row[f"f1_{field}"] = ", ".join(str(rec.get(field, "")) for rec in grouped)
            for field, value in src2.items():
                row[f"f2_{field}"] = value
            for field, value in src3.items():
                row[f"f3_{field}"] = value
        else:
            # Standard 1:1 / rule-based row
            for field, value in src1.items():
                row[f"f1_{field}"] = value
            for field, value in src2.items():
                row[f"f2_{field}"] = value
            for field, value in src3.items():
                row[f"f3_{field}"] = value

        # System columns
        row["reconciliation_date"] = today
        row["match_flag"] = "Y" if result.is_match else "N"

        disc = result.discrepancies or []
        disc_detail = ""
        if disc:
            parts = []
            for d in disc:
                field_name = d.get("field") or d.get("source1_field", "unknown")
                v1 = d.get("source1_value", "")
                v2 = d.get("source2_value", "")
                v3 = d.get("source3_value", "")
                parts.append(f"{field_name}: [{v1} | {v2} | {v3}]")
            disc_detail = " — " + "; ".join(parts)

        # LLM-matched aggregation rows get their own status reason
        if result.is_match and match_type_label in ("1:N", "N:1"):
            llm_reason = (result.match_details or {}).get("reason", "")
            row["match_status_reason"] = f"LLM Matched ({match_type_label}) — {llm_reason}"
        elif result.is_match:
            row["match_status_reason"] = "All Matched"
        elif s1 and s2 and s3:
            # All three present but field comparison failed
            row["match_status_reason"] = f"Mismatch{disc_detail}"
        elif s1 and s2 and not s3:
            row["match_status_reason"] = f"Source 1 & 2 matched — missing in Source 3{disc_detail}"
        elif s1 and not s2 and s3:
            row["match_status_reason"] = f"Source 1 & 3 matched — missing in Source 2{disc_detail}"
        elif not s1 and s2 and s3:
            row["match_status_reason"] = f"Source 2 & 3 matched — not in Source 1{disc_detail}"
        elif s1 and not s2 and not s3:
            row["match_status_reason"] = "Record only in Source 1"
        elif not s1 and s2 and not s3:
            row["match_status_reason"] = "Record only in Source 2"
        elif not s1 and not s2 and s3:
            row["match_status_reason"] = "Record only in Source 3"
        else:
            row["match_status_reason"] = "Unmatched"

        rows.append(row)

    df = pd.DataFrame(rows)

    # Apply column selection from UI checkboxes (subset of layout columns)
    if selected_columns:
        # Always include system columns even if not in layout
        sys_cols = ["reconciliation_date", "match_flag", "match_status_reason"]
        ordered = [c for c in selected_columns if c in df.columns]
        for sc in sys_cols:
            if sc not in ordered and sc in df.columns:
                ordered.append(sc)
        # Fill missing columns with empty string
        for c in ordered:
            if c not in df.columns:
                df[c] = ""
        df = df[ordered] if ordered else df
    elif output_layout_path and output_layout_path.exists():
        df = _apply_output_layout(df, output_layout_path)

    return df


def _parse_output_layout(layout_path: Path) -> List[str]:
    """
    Read an output layout file and return an ordered list of column names.
    Each non-empty, non-comment line is treated as one column name.
    Lines starting with '#' are ignored.
    Tabs and other whitespace are stripped from both ends of each line.
    """
    columns: List[str] = []
    for raw in layout_path.read_text(encoding="utf-8").splitlines():
        # strip ALL whitespace including embedded tabs before/after the name
        col = raw.strip().rstrip("\t").strip()
        if col and not col.startswith("#"):
            columns.append(col)
    return columns


def _parse_input_layout_fields(layout_path: Path) -> Dict[str, List[str]]:
    """
    Parse an input layout file that contains per-source field lists.

    Supported format:
        File 1
        field_a
        field_b

        File 2
        field_c
        ...

    A line that matches /^file\\s+\\d+/i (case-insensitive) starts a new
    source section.  All subsequent non-empty, non-comment lines until the
    next section header are treated as field names.

    Returns a dict like::
        {"source1": ["field_a", "field_b"], "source2": [...], "source3": [...]}
    """
    import re

    result: Dict[str, List[str]] = {"source1": [], "source2": [], "source3": []}
    section_pattern = re.compile(r"^file\s+(\d+)", re.IGNORECASE)
    current_source: str | None = None

    for raw_line in layout_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip().rstrip("\t")
        if not line or line.startswith("#"):
            continue
        header_match = section_pattern.match(line)
        if header_match:
            idx = int(header_match.group(1))
            if 1 <= idx <= 3:
                current_source = f"source{idx}"
            else:
                current_source = None
            continue
        if current_source and current_source in result:
            result[current_source].append(line)

    return result


def _apply_output_layout(df: pd.DataFrame, layout_path: Path) -> pd.DataFrame:
    """
    Reorder / filter the dataframe to match the columns defined in the layout file.
    Columns listed in the layout but absent in the dataframe are added as empty columns.
    Columns in the dataframe but not in the layout are dropped.
    """
    columns = _parse_output_layout(layout_path)
    if not columns:
        return df
    for col in columns:
        if col not in df.columns:
            df[col] = ""
    return df[columns]


async def _run_job(
    config_path: Path,
    selected_columns: List[str] | None = None,
    has_source3: bool = True,
) -> Dict[str, Any]:
    project_root = BASE_DIR
    llm = LLMClient.from_env() if os.environ.get("LLM_PROVIDER") else None
    orchestrator = OrchestratorAgent(llm=llm, project_root=project_root)
    client_config = orchestrator.load_config(config_path)

    # "llm" strategy and auto_discover both require an LLM — hard-fail early.
    # "hybrid" does NOT require one: Phase 1 runs deterministically and Phase 2
    # simply skips when llm=None, emitting unmatched records as solo rows.
    strategy_mode = client_config.matching_strategy.strategy_mode
    if (client_config.matching_strategy.auto_discover or strategy_mode == "llm") and llm is None:
        raise RuntimeError("LLM-backed flows require LLM_PROVIDER to be configured")

    if client_config.matching_strategy.auto_discover:
        await orchestrator.discover_and_enrich_config(client_config, config_path)
        discovered_path = config_path.parent / f"{config_path.stem}_discovered.yaml"
        client_config = orchestrator.load_config(discovered_path)
        config_path = discovered_path

    strategy = client_config.matching_strategy.strategy_mode

    def make_adapter(source):
        source_type = SourceType.FILE if source.type == "file" else SourceType.DATABASE
        return CSVAdapter(
            DataSourceConfig(
                name=source.name,
                type=source_type,
                enabled=source.enabled,
                connection={},
                key_fields=[],
                compare_fields=[],
            ),
            str(Path(source.file_path)),
        )

    adapter1 = make_adapter(client_config.data_sources["source1"])
    adapter2 = make_adapter(client_config.data_sources["source2"])
    adapter3 = make_adapter(client_config.data_sources["source3"])

    await adapter1.connect()
    await adapter2.connect()
    await adapter3.connect()

    data1 = await adapter1.fetch_data()
    data2 = await adapter2.fetch_data()
    # When source3 was not uploaded the file is a copy of source2; ignore it
    data3 = await adapter3.fetch_data() if has_source3 else []

    matching_engine, field_mappings = orchestrator.build_matching_components(client_config)

    sys.path.insert(0, str(BASE_DIR / "scripts"))
    from run_reconciliation import _run_composite, _run_fuzzy, _run_hierarchical, _run_hybrid

    # Auto-promote to fuzzy strategy when all matching keys have match_type=fuzzy
    # but strategy_mode is still set to hierarchical (common UI misconfiguration).
    key_mappings = [m for m in field_mappings if m.is_key]
    all_keys_fuzzy = key_mappings and all(m.match_type.value == "fuzzy" for m in key_mappings)
    if strategy == "hierarchical" and all_keys_fuzzy:
        strategy = "fuzzy"

    if strategy == "composite":
        results = await _run_composite(orchestrator, matching_engine, field_mappings, data1, data2, data3, has_source3=has_source3)
    elif strategy == "fuzzy":
        results = await _run_fuzzy(orchestrator, matching_engine, field_mappings, data1, data2, data3, has_source3=has_source3)
    elif strategy == "hybrid":
        results = await _run_hybrid(orchestrator, matching_engine, field_mappings, data1, data2, data3, has_source3=has_source3, llm=llm)
    elif strategy == "llm":
        results = await orchestrator.run_llm_matching(
            matching_engine,
            data1,
            data2,
            data3,
            client_config.matching_strategy.min_confidence_score,
        )
    else:
        results = await _run_hierarchical(orchestrator, matching_engine, field_mappings, data1, data2, data3, has_source3=has_source3)

    await adapter1.disconnect()
    await adapter2.disconnect()
    await adapter3.disconnect()

    matched = sum(1 for result in results if result.is_match)
    output_path = OUTPUT_DIR / f"reconciliation_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.xlsx"

    # Resolve output layout path (used only when no explicit column selection)
    output_layout_info = LAYOUT_STORE.get("output")
    output_layout_path = None
    if output_layout_info:
        _p = Path(output_layout_info["path"])
        if _p.exists():
            output_layout_path = _p

    df = _build_output_rows(results, selected_columns=selected_columns, output_layout_path=output_layout_path)

    # Write to XLSX with a styled header row
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Reconciliation")
        ws = writer.sheets["Reconciliation"]
        from openpyxl.styles import Font, PatternFill, Alignment
        header_fill = PatternFill(start_color="0F62FE", end_color="0F62FE", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center")
        for column_cells in ws.columns:
            max_len = max((len(str(c.value)) if c.value else 0) for c in column_cells)
            ws.column_dimensions[column_cells[0].column_letter].width = min(max_len + 4, 50)

    return {
        "output_file": str(output_path),
        "matched": matched,
        "total": len(results),
        "config_path": str(config_path),
    }


@app.get("/", response_class=HTMLResponse)
async def home() -> str:
    return """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Reconciliation Workbench</title>
  <style>
    :root {
      --bg: #f4f4f4;
      --surface: #ffffff;
      --surface-2: #f4f4f4;
      --text: #161616;
      --muted: #525252;
      --border: #c6c6c6;
      --accent: #0f62fe;
      --accent-hover: #0353e9;
      --danger: #da1e28;
      --danger-hover: #ba1b23;
      --success: #198038;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: 'IBM Plex Sans', 'Segoe UI', sans-serif;
      background: var(--bg);
      color: var(--text);
    }
    .shell {
      max-width: 1200px;
      margin: 0 auto;
      padding: 32px 24px 64px;
    }
    .hero {
      background: var(--surface);
      border-left: 4px solid var(--accent);
      padding: 24px;
      margin-bottom: 24px;
    }
    .hero h1 {
      margin: 0 0 8px;
      font-size: 2rem;
      font-weight: 400;
    }
    .hero p {
      margin: 0;
      color: var(--muted);
    }
    .tabs {
      display: flex;
      border-bottom: 1px solid var(--border);
      margin-bottom: 24px;
      gap: 24px;
    }
    .tab {
      background: none;
      border: none;
      border-bottom: 2px solid transparent;
      padding: 16px 0;
      cursor: pointer;
      font-size: 0.95rem;
      color: var(--muted);
    }
    .tab.active {
      color: var(--text);
      border-bottom-color: var(--accent);
    }
    .panel {
      display: none;
      background: var(--surface);
      padding: 24px;
      border: 1px solid var(--border);
    }
    .panel.active { display: block; }
    .col-selector {
      border: 1px solid var(--border);
      background: var(--surface-2);
      padding: 16px;
      margin-bottom: 16px;
    }
    .col-selector-title {
      font-size: 0.9rem;
      font-weight: 600;
      color: var(--text);
      margin: 0 0 12px;
    }
    .col-selector-hint {
      font-size: 0.8rem;
      color: var(--muted);
      margin: 0 0 12px;
    }
    .col-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
      gap: 8px;
    }
    .col-item {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 6px 8px;
      background: var(--surface);
      border: 1px solid var(--border);
      font-size: 0.85rem;
    }
    .col-item.system-col {
      border-color: #a7f0ba;
      background: #defbe6;
    }
    .col-item input[type="checkbox"] {
      width: 16px;
      height: 16px;
      flex-shrink: 0;
      border-bottom: none;
      padding: 0;
      background: transparent;
    }
    .col-item label {
      margin: 0;
      font-size: 0.85rem;
      cursor: pointer;
      color: var(--text);
    }
    .col-item.system-col label { color: var(--success); font-weight: 600; }
    .col-selector-actions {
      display: flex;
      gap: 8px;
      margin-top: 10px;
    }
    .col-selector-actions button {
      font-size: 0.8rem;
      padding: 6px 12px;
      background: transparent;
      border: 1px solid var(--border);
      cursor: pointer;
      color: var(--muted);
    }
    .col-selector-actions button:hover { color: var(--text); border-color: var(--text); }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 16px;
    }
    .field {
      display: flex;
      flex-direction: column;
      gap: 8px;
      margin-bottom: 16px;
    }
    label {
      font-size: 0.875rem;
      color: var(--muted);
    }
    input, select, textarea, button {
      font: inherit;
    }
    input, select, textarea {
      border: none;
      border-bottom: 1px solid var(--border);
      background: var(--surface-2);
      padding: 12px;
      outline: none;
    }
    textarea { min-height: 96px; resize: vertical; }
    .file-drop {
      border: 1px dashed var(--border);
      padding: 16px;
      background: var(--surface-2);
    }
    .layout-section {
      border: 1px solid var(--border);
      background: var(--surface-2);
      padding: 16px;
      margin-bottom: 16px;
    }
    .layout-section-title {
      font-size: 0.9rem;
      font-weight: 600;
      color: var(--text);
      margin: 0 0 12px;
    }
    .layout-badge {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: #defbe6;
      color: var(--success);
      border: 1px solid #a7f0ba;
      padding: 6px 12px;
      font-size: 0.8rem;
      margin-top: 8px;
    }
    .layout-badge span { flex: 1; }
    .actions {
      display: flex;
      gap: 16px;
      margin-top: 24px;
      align-items: center;
      flex-wrap: wrap;
    }
    button.primary, a.primary {
      background: var(--accent);
      color: white;
      border: none;
      text-decoration: none;
      padding: 12px 18px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    button.primary:hover, a.primary:hover { background: var(--accent-hover); }
    button.secondary {
      background: transparent;
      color: var(--accent);
      border: 1px solid var(--accent);
      padding: 12px 18px;
      cursor: pointer;
    }
    button.danger {
      background: transparent;
      color: var(--danger);
      border: 1px solid var(--danger);
      padding: 6px 12px;
      cursor: pointer;
      font-size: 0.8rem;
    }
    button.danger:hover { background: var(--danger); color: white; }
    .status {
      padding: 16px;
      background: var(--surface-2);
      border-left: 4px solid var(--accent);
      margin-top: 24px;
      white-space: pre-wrap;
    }
    .status.error { border-left-color: var(--danger); }
    .status.success { border-left-color: var(--success); }
    .key-row, .comparison-row {
      border: 1px solid var(--border);
      background: var(--surface-2);
      padding: 16px;
      margin-bottom: 16px;
    }
    .section-title {
      font-size: 1.25rem;
      margin: 0 0 16px;
      font-weight: 400;
    }
    .divider {
      border: none;
      border-top: 1px solid var(--border);
      margin: 24px 0;
    }
    .download-bar {
      display: flex;
      align-items: center;
      gap: 16px;
      margin-top: 24px;
      padding: 16px;
      border: 1px solid var(--border);
      background: var(--surface-2);
      flex-wrap: wrap;
    }
    .download-bar p { margin: 0; flex: 1; font-size: 0.9rem; color: var(--muted); }
    .download-bar.ready { border-color: #a7f0ba; background: #defbe6; }
    .download-bar.ready p { color: var(--success); }
    a.dl-btn {
      background: var(--accent);
      color: white;
      border: none;
      text-decoration: none;
      padding: 12px 18px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      pointer-events: none;
      opacity: 0.4;
    }
    a.dl-btn.active {
      pointer-events: auto;
      opacity: 1;
    }
    a.dl-btn:hover { background: var(--accent-hover); }
  </style>
</head>
<body>
  <div class="shell">
    <section class="hero">
      <h1>Data Reconciliation Workbench</h1>
      <p>Upload source files, configure matching rules, and download the reconciliation output workbook.</p>
    </section>

    <div class="tabs">
      <button class="tab active" data-tab="process">Source Processing</button>
      <button class="tab" data-tab="config">Matching Configuration</button>
    </div>

    <!-- ══════════════════════════════════════════════
         SOURCE PROCESSING TAB
    ══════════════════════════════════════════════ -->
    <section id="process" class="panel active">
      <h2 class="section-title">Source Files</h2>
      <div style="display:flex;justify-content:flex-end;margin-bottom:8px;">
        <button class="danger" id="clearAllSources" type="button">✕ Clear all source files</button>
      </div>
      <div class="grid">
        <div class="field file-drop">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <label for="source1">Source file 1</label>
            <button class="danger" id="clearSource1" type="button" style="font-size:0.75rem;padding:3px 8px;">✕</button>
          </div>
          <input id="source1" type="file" accept=".csv,.xlsx,.xls" />
          <span id="source1Name" style="font-size:0.78rem;color:var(--muted);margin-top:4px;display:none;"></span>
        </div>
        <div class="field file-drop">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <label for="source2">Source file 2</label>
            <button class="danger" id="clearSource2" type="button" style="font-size:0.75rem;padding:3px 8px;">✕</button>
          </div>
          <input id="source2" type="file" accept=".csv,.xlsx,.xls" />
          <span id="source2Name" style="font-size:0.78rem;color:var(--muted);margin-top:4px;display:none;"></span>
        </div>
        <div class="field file-drop">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <label for="source3">Source file 3</label>
            <button class="danger" id="clearSource3" type="button" style="font-size:0.75rem;padding:3px 8px;">✕</button>
          </div>
          <input id="source3" type="file" accept=".csv,.xlsx,.xls" />
          <span id="source3Name" style="font-size:0.78rem;color:var(--muted);margin-top:4px;display:none;"></span>
        </div>
      </div>

      <hr class="divider" />

      <!-- INPUT LAYOUT -->
      <div class="layout-section">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px;">
          <p class="layout-section-title" style="margin:0;">Input File Layout</p>
          <button class="danger" id="clearInputLayout" type="button">✕ Clear input layout</button>
        </div>
        <div id="inputLayoutStored" style="display:none;">
          <div class="layout-badge" style="margin-bottom:10px;">
            <span id="inputLayoutName"></span>
          </div>
        </div>
        <div class="field file-drop" style="margin-bottom:0;">
          <label for="layoutFile">Upload input layout file (.txt / .doc / .docx)</label>
          <input id="layoutFile" type="file" accept=".txt,.doc,.docx" />
        </div>
        <div class="field" style="margin-top:12px;margin-bottom:0;">
          <label for="layoutDatabase">Input layout — database / schema notes (optional)</label>
          <textarea id="layoutDatabase" placeholder="Paste database schema, table names, or connection notes"></textarea>
        </div>
      </div>

      <hr class="divider" />

      <!-- OUTPUT LAYOUT -->
      <div class="layout-section">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px;">
          <p class="layout-section-title" style="margin:0;">Output File Layout</p>
          <button class="danger" id="clearOutputLayout" type="button">✕ Clear output layout</button>
        </div>
        <div id="outputLayoutStored" style="display:none;">
          <div class="layout-badge" style="margin-bottom:10px;">
            <span id="outputLayoutName"></span>
          </div>
        </div>
        <div class="field file-drop" style="margin-bottom:0;">
          <label for="outputLayoutFile">Upload output layout file (.txt / .doc / .docx) — defines columns in the output workbook</label>
          <input id="outputLayoutFile" type="file" accept=".txt,.doc,.docx" />
        </div>
      </div>

      <hr class="divider" />

      <!-- OUTPUT COLUMN SELECTOR -->
      <div class="col-selector" id="colSelectorSection">
        <p class="col-selector-title">Output Workbook Columns</p>
        <p class="col-selector-hint">All columns from the output layout are pre-selected. Deselect any you do not want in the output file. System columns (green) are always included.</p>
        <div class="col-grid" id="colGrid">
          <!-- populated by JS once output layout is uploaded -->
          <span style="color:var(--muted);font-size:0.85rem;">Upload an output layout file above to populate this list. The three system columns below are always present.</span>
        </div>
        <div class="col-selector-actions">
          <button type="button" id="colSelectAll">Select all</button>
          <button type="button" id="colDeselectAll">Deselect all</button>
        </div>
      </div>

      <hr class="divider" />

      <div class="actions">
        <button id="runButton" class="primary" type="button">&#9654; Start processing</button>
      </div>

      <div id="jobStatus" class="status">No reconciliation job has been started yet.</div>

      <!-- DOWNLOAD BAR — always visible, activates after a successful run -->
      <div id="downloadBox" class="download-bar">
        <p id="downloadSummary">Run a reconciliation job to generate the output workbook.</p>
        <a id="downloadLink" class="dl-btn" href="#" download>&#8595;&nbsp;Download output workbook (.xlsx)</a>
      </div>
    </section>

    <!-- ══════════════════════════════════════════════
         MATCHING CONFIGURATION TAB
    ══════════════════════════════════════════════ -->
    <section id="config" class="panel">
      <h2 class="section-title">Matching Configuration</h2>
      <div class="field">
        <label for="clientName">Client name</label>
        <input id="clientName" type="text" value="Workbench Client" />
      </div>
      <div class="field">
        <label for="strategyMode">Strategy mode</label>
        <select id="strategyMode">
          <option value="hierarchical">Hierarchical</option>
          <option value="composite">Composite</option>
          <option value="fuzzy">Fuzzy</option>
          <option value="hybrid">Hybrid (rules + LLM)</option>
          <option value="llm">No key - LLM decides</option>
        </select>
      </div>
      <div class="field" id="groqKeyField" style="display:none;">
        <label for="groqApiKey">Groq API key <span style="color:var(--muted);font-weight:400;">(required for Hybrid / LLM strategies)</span></label>
        <input id="groqApiKey" type="password" placeholder="gsk_..." autocomplete="off" />
        <span style="font-size:0.78rem;color:var(--muted);margin-top:2px;">
          Free key at <a href="https://console.groq.com/keys" target="_blank" style="color:var(--accent);">console.groq.com/keys</a>
          &nbsp;·&nbsp; Default model: <code>llama-3.3-70b-versatile</code>
        </span>
      </div>
      <h3 class="section-title">Matching keys</h3>
      <div id="keyContainer"></div>
      <button id="addKeyButton" class="secondary" type="button">Add matching key</button>
      <h3 class="section-title" style="margin-top:24px;">Comparison fields</h3>
      <div id="comparisonContainer"></div>
      <button id="addComparisonButton" class="secondary" type="button">Add comparison field</button>
      <div class="actions">
        <button id="saveConfigButton" class="primary" type="button">Save configuration</button>
      </div>
      <div id="configStatus" class="status">Configuration has not been saved yet.</div>
    </section>
  </div>

  <script>
    /* ── Tab switching ─────────────────────────────────── */
    const tabs = document.querySelectorAll('.tab');
    const panels = document.querySelectorAll('.panel');
    tabs.forEach((tab) => {
      tab.addEventListener('click', () => {
        tabs.forEach((t) => t.classList.remove('active'));
        panels.forEach((p) => p.classList.remove('active'));
        tab.classList.add('active');
        document.getElementById(tab.dataset.tab).classList.add('active');
      });
    });

    /* ── Persistent layout helpers (localStorage) ──────── */
    const LS_INPUT_KEY  = 'wb_input_layout_name';
    const LS_OUTPUT_KEY = 'wb_output_layout_name';

    function showStoredBadge(type, filename) {
      const stored  = document.getElementById(type + 'LayoutStored');
      const nameEl  = document.getElementById(type + 'LayoutName');
      stored.style.display = 'block';
      nameEl.textContent   = '\u2714 ' + filename;
    }
    function hideStoredBadge(type) {
      document.getElementById(type + 'LayoutStored').style.display = 'none';
    }

    // Restore badges from localStorage on page load
    const storedInput  = localStorage.getItem(LS_INPUT_KEY);
    const storedOutput = localStorage.getItem(LS_OUTPUT_KEY);
    if (storedInput)  showStoredBadge('input',  storedInput);
    if (storedOutput) showStoredBadge('output', storedOutput);

    /* ── Source file clear buttons ──────────────────────── */
    function clearSourceFile(n) {
      const inp = document.getElementById('source' + n);
      const lbl = document.getElementById('source' + n + 'Name');
      if (!inp) return;
      inp.value = '';
      // Dispatch a change event so the badge clears
      inp.dispatchEvent(new Event('change'));
      lbl.textContent = '';
      lbl.style.display = 'none';
    }
    // Use event delegation on the file inputs via a shared handler
    document.getElementById('process').addEventListener('change', function(e) {
      const inp = e.target;
      const m = inp.id && inp.id.match(/^source([123])$/);
      if (!m) return;
      const n = m[1];
      const lbl = document.getElementById('source' + n + 'Name');
      if (lbl) {
        lbl.textContent = inp.files[0] ? '\u2714 ' + inp.files[0].name : '';
        lbl.style.display = inp.files[0] ? 'inline' : 'none';
      }
    });
    [1, 2, 3].forEach(n => {
      document.getElementById('clearSource' + n).addEventListener('click', () => clearSourceFile(n));
    });
    document.getElementById('clearAllSources').addEventListener('click', () => {
      [1, 2, 3].forEach(n => clearSourceFile(n));
    });

    // Clear input layout — also reset field dropdowns to plain text inputs
    // (the full rebuild happens lower down once layoutFields helpers are defined)
    document.getElementById('clearInputLayout').addEventListener('click', async () => {
      await fetch('/api/layouts/input',  { method: 'DELETE' });
      localStorage.removeItem(LS_INPUT_KEY);
      hideStoredBadge('input');
      document.getElementById('layoutFile').value = '';
      // Reset field cache and rebuild rows (functions defined below)
      if (typeof layoutFields !== 'undefined') {
        layoutFields = { source1: [], source2: [], source3: [] };
        const keySnaps = snapshotRows(keyContainer);
        const cmpSnaps = snapshotRows(comparisonContainer);
        keyContainer.innerHTML = '';
        comparisonContainer.innerHTML = '';
        keySnaps.forEach(v => addKeyRow(v));
        cmpSnaps.forEach(v => addComparisonRow(v));
      }
    });

    // Clear output layout
    document.getElementById('clearOutputLayout').addEventListener('click', async () => {
      await fetch('/api/layouts/output', { method: 'DELETE' });
      localStorage.removeItem(LS_OUTPUT_KEY);
      hideStoredBadge('output');
      document.getElementById('outputLayoutFile').value = '';
    });

    /* ── Config builder helpers ─────────────────────────── */
    const keyContainer        = document.getElementById('keyContainer');
    const comparisonContainer = document.getElementById('comparisonContainer');
    const configStatus        = document.getElementById('configStatus');
    const jobStatus           = document.getElementById('jobStatus');
    const downloadBox         = document.getElementById('downloadBox');
    const downloadLink        = document.getElementById('downloadLink');
    const downloadSummary     = document.getElementById('downloadSummary');

    /* ── Layout field cache ─────────────────────────────── */
    let layoutFields = { source1: [], source2: [], source3: [] };

    /**
     * Snapshot the current values of all key/comparison rows so they can be
     * re-rendered after layout fields change.
     */
    function snapshotRows(container) {
      return Array.from(container.children).map(row => {
        const snap = {};
        row.querySelectorAll('[data-name]').forEach(el => {
          const n = el.dataset.name;
          // For "other" companion inputs, their value is the real field name
          if (n && n.endsWith('__other')) return;
          // If a select currently shows "other…", use the companion input value
          if (el.tagName === 'SELECT' && el.value === '__other__') {
            const sibling = el.nextElementSibling;
            snap[n] = (sibling && sibling.classList.contains('field-other')) ? sibling.value : '';
          } else {
            snap[n] = el.value;
          }
        });
        return snap;
      });
    }

    /**
     * Build a field select for a specific source (source1/source2/source3).
     * Falls back to a plain text input when no fields are known.
     */
    function buildFieldControl(dataName, sourceKey, currentValue) {
      const fields = layoutFields[sourceKey] || [];
      if (fields.length === 0) {
        return `<input data-name="${dataName}" value="${currentValue || ''}">`;
      }
      const hasMatch = currentValue && fields.includes(currentValue);
      let options = '<option value="">— select field —</option>';
      fields.forEach(f => {
        options += `<option value="${f}"${f === currentValue ? ' selected' : ''}>${f}</option>`;
      });
      options += `<option value="__other__"${(!hasMatch && currentValue) ? ' selected' : ''}>other\u2026</option>`;
      const otherDisplay = (!hasMatch && currentValue) ? '' : 'display:none;';
      return `<select data-name="${dataName}" class="field-select">${options}</select>` +
             `<input data-name="${dataName}__other" class="field-other" style="${otherDisplay}margin-top:4px;" placeholder="type field name" value="${(!hasMatch && currentValue) ? currentValue : ''}">`;
    }

    /**
     * Build a field-group control using the union of all source fields.
     * Falls back to a plain text input when no fields are known.
     */
    function buildGroupControl(currentValue) {
      const all = [...new Set([
        ...(layoutFields.source1 || []),
        ...(layoutFields.source2 || []),
        ...(layoutFields.source3 || [])
      ])];
      if (all.length === 0) {
        return `<input data-name="field_group" value="${currentValue || ''}">`;
      }
      const hasMatch = currentValue && all.includes(currentValue);
      let options = '<option value="">— select group —</option>';
      all.forEach(f => {
        options += `<option value="${f}"${f === currentValue ? ' selected' : ''}>${f}</option>`;
      });
      options += `<option value="__other__"${(!hasMatch && currentValue) ? ' selected' : ''}>other\u2026</option>`;
      const otherDisplay = (!hasMatch && currentValue) ? '' : 'display:none;';
      return `<select data-name="field_group" class="field-select">${options}</select>` +
             `<input data-name="field_group__other" class="field-other" style="${otherDisplay}margin-top:4px;" placeholder="type group name" value="${(!hasMatch && currentValue) ? currentValue : ''}">`;
    }

    /** Attach change listeners to field selects so the "other" input shows/hides. */
    function wireOtherInputs(row) {
      row.querySelectorAll('select.field-select').forEach(sel => {
        sel.addEventListener('change', () => {
          const sibling = sel.nextElementSibling;
          if (!sibling || !sibling.classList.contains('field-other')) return;
          sibling.style.display = sel.value === '__other__' ? '' : 'none';
          if (sel.value !== '__other__') sibling.value = '';
        });
      });
    }

    function addKeyRow(values = {}) {
      const row = document.createElement('div');
      row.className = 'key-row';
      row.innerHTML =
        '<div style="display:flex;justify-content:flex-end;margin-bottom:4px;">' +
        '<button type="button" class="danger" style="font-size:0.75rem;padding:3px 8px;" onclick="this.closest(&#39;.key-row&#39;).remove()">&#10005; Remove</button></div>' +
        '<div class="grid">' +
        '<div class="field"><label>Field group</label>' + buildGroupControl(values.field_group) + '</div>' +
        '<div class="field"><label>Source 1 field</label>' + buildFieldControl('source1_field','source1',values.source1_field) + '</div>' +
        '<div class="field"><label>Source 2 field</label>' + buildFieldControl('source2_field','source2',values.source2_field) + '</div>' +
        '<div class="field"><label>Source 3 field</label>' + buildFieldControl('source3_field','source3',values.source3_field) + '</div>' +
        '<div class="field"><label>Key type</label><select data-name="key_type"><option value="primary">Primary</option><option value="secondary">Secondary</option><option value="tertiary">Tertiary</option><option value="composite">Composite</option><option value="fuzzy">Fuzzy</option><option value="llm">No key / LLM</option></select></div>' +
        '<div class="field"><label>Match type</label><select data-name="match_type"><option value="exact">Exact</option><option value="date">Date</option><option value="numeric">Amount/Numeric</option><option value="fuzzy">Fuzzy</option><option value="semantic">LLM/Semantic</option><option value="categorical">Categorical</option></select></div>' +
        '</div>';
      row.querySelector('[data-name="key_type"]').value   = values.key_type   || 'secondary';
      row.querySelector('[data-name="match_type"]').value = values.match_type || 'exact';
      wireOtherInputs(row);
      keyContainer.appendChild(row);
    }

    function addComparisonRow(values = {}) {
      const row = document.createElement('div');
      row.className = 'comparison-row';
      row.innerHTML =
        '<div style="display:flex;justify-content:flex-end;margin-bottom:4px;">' +
        '<button type="button" class="danger" style="font-size:0.75rem;padding:3px 8px;" onclick="this.closest(&#39;.comparison-row&#39;).remove()">&#10005; Remove</button></div>' +
        '<div class="grid">' +
        '<div class="field"><label>Field group</label>' + buildGroupControl(values.field_group) + '</div>' +
        '<div class="field"><label>Source 1 field</label>' + buildFieldControl('source1_field','source1',values.source1_field) + '</div>' +
        '<div class="field"><label>Source 2 field</label>' + buildFieldControl('source2_field','source2',values.source2_field) + '</div>' +
        '<div class="field"><label>Source 3 field</label>' + buildFieldControl('source3_field','source3',values.source3_field) + '</div>' +
        '<div class="field"><label>Match type</label><select data-name="match_type"><option value="exact">Exact</option><option value="date">Date</option><option value="numeric">Amount/Numeric</option><option value="fuzzy">Fuzzy</option><option value="semantic">LLM/Semantic</option><option value="categorical">Categorical</option></select></div>' +
        '</div>';
      row.querySelector('[data-name="match_type"]').value = values.match_type || 'exact';
      wireOtherInputs(row);
      comparisonContainer.appendChild(row);
    }

    /**
     * Fetch layout fields from the backend, update the cache, and rebuild all
     * existing key/comparison rows so their selects reflect the new fields.
     */
    async function fetchAndApplyLayoutFields() {
      try {
        const res = await fetch('/api/layouts/fields');
        if (!res.ok) return;
        const data = await res.json();
        const anyFields = (data.source1 || []).length || (data.source2 || []).length || (data.source3 || []).length;
        if (!anyFields) return;
        layoutFields = data;
        // Snapshot existing rows, clear containers, rebuild with selects
        const keySnaps  = snapshotRows(keyContainer);
        const cmpSnaps  = snapshotRows(comparisonContainer);
        keyContainer.innerHTML = '';
        comparisonContainer.innerHTML = '';
        keySnaps.forEach(v => addKeyRow(v));
        cmpSnaps.forEach(v => addComparisonRow(v));
      } catch (e) { /* silently ignore network errors */ }
    }

    function collectRows(container) {
      return Array.from(container.children).map((row) => {
        const data = {};
        row.querySelectorAll('[data-name]').forEach((el) => {
          const n = el.dataset.name;
          if (!n || n.endsWith('__other')) return;
          // Resolve "other…" selects to the companion input value
          if (el.tagName === 'SELECT' && el.value === '__other__') {
            const sibling = el.nextElementSibling;
            data[n] = (sibling && sibling.classList.contains('field-other')) ? sibling.value : '';
          } else {
            data[n] = el.value;
          }
        });
        return data;
      });
    }

    document.getElementById('addKeyButton').addEventListener('click', () => addKeyRow());
    document.getElementById('addComparisonButton').addEventListener('click', () => addComparisonRow());

    /* ── Groq key field visibility ──────────────────────── */
    const groqKeyField  = document.getElementById('groqKeyField');
    const strategyModeEl = document.getElementById('strategyMode');
    function updateGroqVisibility() {
      const v = strategyModeEl.value;
      groqKeyField.style.display = (v === 'hybrid' || v === 'llm') ? '' : 'none';
    }
    strategyModeEl.addEventListener('change', updateGroqVisibility);
    updateGroqVisibility();

    /* ── Restore Groq key from sessionStorage ───────────── */
    const savedGroqKey = sessionStorage.getItem('wb_groq_key');
    if (savedGroqKey) document.getElementById('groqApiKey').value = savedGroqKey;
    document.getElementById('groqApiKey').addEventListener('input', function() {
      sessionStorage.setItem('wb_groq_key', this.value);
    });

    /* ── Save config ────────────────────────────────────── */
    document.getElementById('saveConfigButton').addEventListener('click', async () => {
      const payload = {
        client: {
          name: document.getElementById('clientName').value,
          id: 'workbench_client',
          description: 'Configuration created from the reconciliation workbench',
          version: '1.0.0'
        },
        matching_strategy: {
          strategy_mode: document.getElementById('strategyMode').value,
          min_confidence_score: 0.85,
          allow_partial_matches: false,
          auto_discover: false
        },
        matching_keys:      collectRows(keyContainer),
        comparison_fields:  collectRows(comparisonContainer)
      };
      const response = await fetch('/api/config/workbench', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const result = await response.json();
      configStatus.className = 'status' + (response.ok ? ' success' : ' error');
      configStatus.textContent = response.ok
        ? 'Configuration saved to ' + result.config_path
        : result.detail;
    });

    /* ── Output column selector ─────────────────────────── */
    const colGrid = document.getElementById('colGrid');

    function renderColGrid(columns) {
      colGrid.innerHTML = '';
      if (!columns || columns.length === 0) {
        colGrid.innerHTML = '<span style="color:var(--muted);font-size:0.85rem;">No columns found in layout file.</span>';
        return;
      }
      columns.forEach(col => {
        const item = document.createElement('div');
        item.className = 'col-item' + (col.system ? ' system-col' : '');
        const cbId = 'col_' + col.name.replace(/[^a-z0-9]/gi, '_');
        item.innerHTML =
          '<input type="checkbox" id="' + cbId + '" data-col="' + col.name + '" checked>' +
          '<label for="' + cbId + '">' + col.label + (col.system ? ' \u2605' : '') + '</label>';
        // System columns cannot be deselected
        if (col.system) {
          item.querySelector('input').disabled = true;
        }
        colGrid.appendChild(item);
      });
    }

    function getSelectedColumns() {
      return Array.from(colGrid.querySelectorAll('input[type="checkbox"]'))
        .filter(cb => cb.checked)
        .map(cb => cb.dataset.col);
    }

    async function fetchAndRenderOutputColumns() {
      try {
        const res = await fetch('/api/layouts/output-columns');
        if (!res.ok) return;
        const data = await res.json();
        renderColGrid(data.columns || []);
      } catch(e) { /* ignore */ }
    }

    document.getElementById('colSelectAll').addEventListener('click', () => {
      colGrid.querySelectorAll('input[type="checkbox"]:not(:disabled)').forEach(cb => { cb.checked = true; });
    });
    document.getElementById('colDeselectAll').addEventListener('click', () => {
      colGrid.querySelectorAll('input[type="checkbox"]:not(:disabled)').forEach(cb => { cb.checked = false; });
    });

    /* ── Upload layout files (persistent) ──────────────── */
    async function uploadLayout(type, file) {
      const fd = new FormData();
      fd.append('file', file);
      const res = await fetch('/api/layouts/' + type, { method: 'POST', body: fd });
      if (res.ok) {
        const lsKey = type === 'input' ? LS_INPUT_KEY : LS_OUTPUT_KEY;
        localStorage.setItem(lsKey, file.name);
        showStoredBadge(type, file.name);
        if (type === 'input') await fetchAndApplyLayoutFields();
        if (type === 'output') await fetchAndRenderOutputColumns();
      }
    }

    document.getElementById('layoutFile').addEventListener('change', async (e) => {
      if (e.target.files[0]) await uploadLayout('input', e.target.files[0]);
    });
    document.getElementById('outputLayoutFile').addEventListener('change', async (e) => {
      if (e.target.files[0]) await uploadLayout('output', e.target.files[0]);
    });

    /* ── Run job ────────────────────────────────────────── */
    document.getElementById('runButton').addEventListener('click', async () => {
      // Collect by slot so source2 always goes as "source2", etc.
      const slotFiles = [1, 2, 3].map(n => document.getElementById('source' + n).files[0] || null);
      const nonEmpty = slotFiles.filter(Boolean);

      if (nonEmpty.length === 0) {
        jobStatus.className = 'status error';
        jobStatus.textContent = 'Please upload at least one source file.';
        return;
      }

      const formData = new FormData();
      slotFiles.forEach((file, idx) => {
        if (file) formData.append('source' + (idx + 1), file);
      });
      formData.append('layout_database', document.getElementById('layoutDatabase').value);
      // Send Groq API key if provided
      const groqKey = document.getElementById('groqApiKey').value.trim();
      if (groqKey) formData.append('groq_api_key', groqKey);
      // Send selected output columns as JSON
      const selCols = getSelectedColumns();
      if (selCols.length > 0) formData.append('selected_columns', JSON.stringify(selCols));

      jobStatus.className = 'status';
      jobStatus.textContent = 'Processing reconciliation job\u2026';
      downloadBox.classList.remove('visible');

      const response = await fetch('/api/jobs/run', { method: 'POST', body: formData });
      const result   = await response.json();

      if (!response.ok) {
        jobStatus.className = 'status error';
        jobStatus.textContent = result.detail;
        return;
      }

      jobStatus.className = 'status success';
      jobStatus.textContent = 'Reconciliation complete \u2014 matched ' + result.matched + ' of ' + result.total + ' records.';
      downloadSummary.textContent = '\u2714 Output workbook ready \u2014 ' + result.matched + ' matched / ' + result.total + ' total records.';
      downloadLink.href = '/api/jobs/download/' + result.job_id;
      downloadLink.classList.add('active');
      downloadBox.classList.add('ready');
    });

    /* ── Seed default rows, then hydrate dropdowns + column selector on load ── */
    addKeyRow({ field_group: 'transaction_id', key_type: 'primary', match_type: 'exact' });
    addComparisonRow({ field_group: 'amount', match_type: 'numeric' });
    fetchAndApplyLayoutFields();
    fetchAndRenderOutputColumns();
  </script>
</body>
</html>
    """


@app.post("/api/config/workbench")
async def save_workbench_config(request: ConfigUpdateRequest) -> Dict[str, Any]:
    config_path = CONFIG_DIR / "workbench_client.yaml"

    # Convert matching keys: the UI sends key_type ("primary"/"secondary"/etc.)
    # but ClientConfiguration expects is_primary (bool) + match_type.
    # Also ensure source fields fall back to the field_group name when blank.
    def _normalise_key(k: Dict[str, Any]) -> Dict[str, Any]:
        key_type = k.get("key_type", "secondary")
        fg = k.get("field_group") or ""
        return {
            "field_group":   fg,
            "source1_field": k.get("source1_field") or fg,
            "source2_field": k.get("source2_field") or fg,
            "source3_field": k.get("source3_field") or fg,
            "match_type":    k.get("match_type", "exact"),
            "is_primary":    key_type == "primary",
            "composite_key_fields": k.get("composite_key_fields"),
            "similarity_threshold": k.get("similarity_threshold"),
            "tolerance":     k.get("tolerance"),
        }

    def _normalise_field(f: Dict[str, Any]) -> Dict[str, Any]:
        fg = f.get("field_group") or ""
        return {
            "field_group":   fg,
            "source1_field": f.get("source1_field") or fg,
            "source2_field": f.get("source2_field") or fg,
            "source3_field": f.get("source3_field") or fg,
            "match_type":    f.get("match_type", "exact"),
            "similarity_threshold": f.get("similarity_threshold"),
            "tolerance":     f.get("tolerance"),
        }

    payload = {
        "client": request.client,
        "matching_strategy": request.matching_strategy,
        "matching_keys":     [_normalise_key(k) for k in request.matching_keys],
        "comparison_fields": [_normalise_field(f) for f in request.comparison_fields],
        "business_rules": [],
        "data_sources": {
            "source1": {"name": "Source 1", "type": "file", "enabled": True, "priority": 1},
            "source2": {"name": "Source 2", "type": "file", "enabled": True, "priority": 2},
            "source3": {"name": "Source 3", "type": "file", "enabled": True, "priority": 3},
        },
        "execution": {"batch_size": 10000, "max_workers": 4, "timeout_minutes": 120, "retry_on_failure": True, "max_retries": 3},
    }
    config_path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
    return {"config_path": str(config_path)}


# ── Layout management endpoints ─────────────────────────────────────────────

@app.post("/api/layouts/{layout_type}")
async def upload_layout(layout_type: str, file: UploadFile = File(...)) -> Dict[str, Any]:
    if layout_type not in ("input", "output"):
        raise HTTPException(status_code=400, detail="layout_type must be 'input' or 'output'")
    dest = LAYOUT_DIR / f"{layout_type}_layout_{_sanitize_filename(file.filename)}"
    # Remove any previously stored layout of this type
    for old in LAYOUT_DIR.glob(f"{layout_type}_layout_*"):
        old.unlink(missing_ok=True)
    await _save_upload(file, dest)
    LAYOUT_STORE[layout_type] = {"filename": file.filename, "path": str(dest)}
    return {"layout_type": layout_type, "filename": file.filename, "path": str(dest)}


@app.delete("/api/layouts/{layout_type}")
async def clear_layout(layout_type: str) -> Dict[str, Any]:
    if layout_type not in ("input", "output"):
        raise HTTPException(status_code=400, detail="layout_type must be 'input' or 'output'")
    for old in LAYOUT_DIR.glob(f"{layout_type}_layout_*"):
        old.unlink(missing_ok=True)
    LAYOUT_STORE.pop(layout_type, None)
    return {"cleared": layout_type}


@app.get("/api/layouts/status")
async def layouts_status() -> Dict[str, Any]:
    return {
        "input":  LAYOUT_STORE.get("input"),
        "output": LAYOUT_STORE.get("output"),
    }


@app.get("/api/layouts/fields")
async def layout_fields() -> Dict[str, Any]:
    """Return per-source field lists parsed from the uploaded input layout file."""
    input_info = LAYOUT_STORE.get("input")
    if not input_info:
        return {"source1": [], "source2": [], "source3": []}
    layout_path = Path(input_info["path"])
    if not layout_path.exists():
        return {"source1": [], "source2": [], "source3": []}
    return _parse_input_layout_fields(layout_path)


@app.get("/api/layouts/output-columns")
async def output_layout_columns() -> Dict[str, Any]:
    """
    Return the column list from the uploaded output layout file, plus the three
    system columns, with each column defaulting to selected=true.
    """
    system_cols = [
        {"name": "reconciliation_date", "label": "Reconciliation Date", "system": True},
        {"name": "match_flag",          "label": "Match Flag",           "system": True},
        {"name": "match_status_reason", "label": "Match Status and Reason", "system": True},
    ]
    output_info = LAYOUT_STORE.get("output")
    if not output_info:
        return {"columns": system_cols}
    layout_path = Path(output_info["path"])
    if not layout_path.exists():
        return {"columns": system_cols}
    layout_cols = [
        {"name": c, "label": c, "system": False}
        for c in _parse_output_layout(layout_path)
    ]
    return {"columns": layout_cols + system_cols}


# ── Job endpoints ────────────────────────────────────────────────────────────

@app.post("/api/jobs/run")
async def run_job(
    source1: UploadFile = File(None),
    source2: UploadFile = File(None),
    source3: UploadFile = File(None),
    layout_database: str = Form(""),
    selected_columns: str = Form(""),   # JSON-encoded list of column names from UI checkboxes
    groq_api_key: str = Form(""),       # Groq API key entered in the UI
) -> Dict[str, Any]:
    # Build a slot-keyed dict preserving source1/source2/source3 positions
    slot_uploads = {"source1": source1, "source2": source2, "source3": source3}
    present_slots = [k for k, v in slot_uploads.items() if v is not None]

    if len(present_slots) == 0:
        raise HTTPException(status_code=400, detail="Please upload at least two source files")
    if len(present_slots) == 1:
        raise HTTPException(status_code=400, detail="Please upload at least two source files")

    config_path = CONFIG_DIR / "workbench_client.yaml"
    if not config_path.exists():
        raise HTTPException(status_code=400, detail="Save the configuration before running the job")

    job_id = uuid.uuid4().hex
    job_dir = UPLOAD_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    # Save each uploaded file under its correct slot name
    saved: Dict[str, Path] = {}
    for slot, upload in slot_uploads.items():
        if upload is not None:
            saved[slot] = await _save_upload(upload, job_dir / f"{slot}_{_sanitize_filename(upload.filename)}")

    # Track whether source3 was genuinely uploaded
    has_source3 = "source3" in saved
    # Always populate source3 slot in config (engine requires it); use source2 as dummy
    if not has_source3:
        saved["source3"] = saved.get("source2", saved["source1"])

    # Save layout database notes if provided
    if layout_database:
        (job_dir / "layout_database.txt").write_text(layout_database, encoding="utf-8")

    config_data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    config_data["data_sources"]["source1"]["file_path"] = str(saved["source1"])
    config_data["data_sources"]["source2"]["file_path"] = str(saved["source2"])
    config_data["data_sources"]["source3"]["file_path"] = str(saved["source3"])
    runtime_config_path = CONFIG_DIR / f"workbench_client_{job_id}.yaml"
    runtime_config_path.write_text(yaml.safe_dump(config_data, sort_keys=False), encoding="utf-8")

    # Parse column selection from JSON string sent by the UI
    cols: List[str] | None = None
    if selected_columns:
        try:
            cols = json.loads(selected_columns)
        except Exception:
            cols = None

    # Inject Groq credentials into the environment for this process so LLMClient
    # picks them up via from_env(). These are set before _run_job and are safe
    # because FastAPI handles one request at a time in the async loop.
    if groq_api_key:
        os.environ["GROQ_API_KEY"]  = groq_api_key
        os.environ["LLM_PROVIDER"]  = "groq"

    try:
        result = await _run_job(runtime_config_path, selected_columns=cols, has_source3=has_source3)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    JOB_STORE[job_id] = result
    return {"job_id": job_id, "matched": result["matched"], "total": result["total"]}


@app.get("/api/jobs/download/{job_id}")
async def download_output(job_id: str):
    job = JOB_STORE.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    output_path = Path(job["output_file"])
    if not output_path.exists():
        raise HTTPException(status_code=404, detail="Output file not found")
    return FileResponse(
        output_path,
        filename=output_path.name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.HOST, port=settings.PORT)
