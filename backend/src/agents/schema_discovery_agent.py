"""
Schema Discovery Agent — uses the LLM to infer matching keys, comparison fields,
match types, and tolerances directly from source data headers and sample rows.

Triggered when a client YAML has:
    matching_strategy:
      auto_discover: true

The agent:
  1. Reads column headers and up to SAMPLE_ROWS rows from each source file.
  2. Sends a structured prompt to the LLM asking it to identify:
       - Which columns are the same logical field across sources (matching keys)
       - Which columns contain comparable values (comparison fields)
       - The appropriate match_type for each field
       - Tolerances / thresholds where relevant
       - The best strategy_mode (hierarchical / composite / fuzzy)
  3. Parses the LLM JSON response into MatchingKeyConfig and ComparisonFieldConfig
     objects and injects them into the ClientConfiguration.
  4. Saves the enriched configuration to a YAML file next to the original so it
     can be reviewed and reused without re-running discovery.
"""
import csv
import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

from src.core.client_config_loader import (
    ClientConfiguration,
    ComparisonFieldConfig,
    MatchingKeyConfig,
    MatchingStrategyConfig,
)

logger = logging.getLogger(__name__)

# Number of sample rows to send to the LLM per source — keep small for token efficiency
SAMPLE_ROWS = 5
# Number of rows to read for local scoring (duplicate counting, cardinality).
# Larger than SAMPLE_ROWS so grouping IDs (e.g. account_number that repeats
# across transactions) can be distinguished from record IDs (transaction_id).
_SCORING_ROWS = 30

def _build_system_prompt(source_names: List[str]) -> str:
    """
    Build a discovery system prompt dynamically from the actual source names.
    Works for any number of sources (2, 3, or more).
    """
    n = len(source_names)
    src_refs = " and ".join(f"source{i+1}" for i in range(n))
    src_label = f"{n} source files" if n != 2 else "TWO source files"
    all_sources_phrase = f"all {n} sources" if n > 2 else "both sources"

    # Build the source field list for the output format example
    def _field_lines(indent: str, col_label: str) -> str:
        return "\n".join(
            f'{indent}"source{i+1}_field": "<exact col name from {name}>,"'
            for i, name in enumerate(source_names)
        )

    src_field_block_key = "\n".join(
        f'      "source{i+1}_field": "<exact col name from {name}>",'
        for i, name in enumerate(source_names)
    )
    src_field_block_cmp = src_field_block_key

    composite_src_fields = ", ".join(
        f'"source{i+1}_field": "<col s{i+1}>"' for i in range(n)
    )
    composite_fields_array = "\n".join(
        f'    {{"source{i+1}_field": "<date col s{i+1}>"' +
        (", " if i < n - 1 else "") + "}"
        for i in range(n)
    )

    return f"""\
You are an expert data engineer specialising in data reconciliation.
You will be given the column headers and sample rows from {src_label}
({src_refs}) that represent the same business entities stored in different systems.
Each source may use completely different column names and internal reference IDs.
The domain could be anything — finance, HR, healthcare, inventory, logistics, etc.
Do NOT assume any specific domain; base all decisions solely on the data provided.

════════════════════════════════════════════════════════════
TASK
════════════════════════════════════════════════════════════
Analyse the schemas and return a JSON object describing:
  1. matching_keys     — how to identify the SAME record across {all_sources_phrase}
  2. comparison_fields — which value columns to compare once records are matched
  3. strategy_mode     — the best overall matching approach

════════════════════════════════════════════════════════════
STRATEGY SELECTION RULES  (choose exactly one)
════════════════════════════════════════════════════════════
hierarchical — Use when a single shared identifier exists across {all_sources_phrase},
               even if the column is named differently in each.
               The SAME value appears in {all_sources_phrase} for the same record.
               To confirm: look at the actual sample values — if the same value
               (e.g. "REC-001") appears in the corresponding column of {all_sources_phrase}
               for the same logical record, this is a shared identifier.
               There may also be a secondary key fallback for additional context.

composite    — Use when NO single field value is shared across {all_sources_phrase},
               but a COMBINATION of fields together uniquely identifies a record.
               Each source has its own internally-generated reference that does NOT
               appear in the other sources.
               In this case list the component fields under composite_key_fields.

fuzzy        — Use when a key field EXISTS in {all_sources_phrase} but values are stored
               SLIGHTLY DIFFERENTLY due to formatting or encoding differences
               (e.g. "alice@corp.com" vs "alice@corp.co.uk").
               The values are semantically the same but not string-identical.

════════════════════════════════════════════════════════════
MATCHING KEY RULES
════════════════════════════════════════════════════════════
- ONLY include columns whose VALUES appear in {all_sources_phrase} for the same record.
- EXCLUDE internally-generated reference columns that are unique to each source
  system — their values will differ across sources for the same logical record
  and will NEVER match.
- For composite strategy: list the component fields under composite_key_fields.
  The composite_key_fields array contains one entry per component field,
  each with {", ".join(f"source{i+1}_field" for i in range(n))}.
- Mark is_primary: true for the strongest single-field key (hierarchical only).
- Mark is_primary: false for composite keys and secondary fallback keys.

UNIQUENESS CHECK: before marking any field is_primary: true, inspect the sample
values — every row should have a distinct value in that column (no two rows share
the same value). If multiple candidates qualify, prefer the one with the most
distinct values across the sample rows (highest cardinality).

════════════════════════════════════════════════════════════
MATCH TYPE SELECTION  (for both matching_keys and comparison_fields)
════════════════════════════════════════════════════════════
exact       — Identifier or code columns — values are expected to be identical strings
fuzzy       — Name or label columns where values may differ slightly in formatting
              (abbreviations, suffixes, punctuation). Set similarity_threshold (0.0-1.0).
              Use 0.85 for names/labels, 0.70 for identifiers with structural differences.
numeric     — Columns containing numeric values (quantities, scores, measurements).
              Set tolerance to the acceptable difference (e.g. 0.01 for near-equal values).
date        — Date or timestamp columns. Parsed and compared with a 24-hour tolerance.
categorical — Columns where the same concept is expressed with different labels across
              systems (e.g. "yes"/"Y"/"true", "open"/"OPEN"/"pending"/"IN_PROGRESS").
              Do NOT use exact for status or type columns — always use categorical.
semantic    — Free-text columns (notes, descriptions, remarks) where the meaning may
              be the same even when the wording is completely different.

════════════════════════════════════════════════════════════
SEVERITY LEVELS  (for comparison_fields only)
════════════════════════════════════════════════════════════
critical — Numeric value columns that must agree within tolerance
high     — Date columns and identifier columns used in reporting
medium   — Status, category, or classification columns
low      — Name, description, or free-text columns

════════════════════════════════════════════════════════════
OUTPUT FORMAT
════════════════════════════════════════════════════════════
Return ONLY a valid JSON object — no markdown fences, no explanation, no prose.
All field names must exactly match column names from the provided schemas.
Use ONLY the source fields that exist: {", ".join(f"source{i+1}_field" for i in range(n))}.
Do NOT include source fields beyond source{n}_field.

{{
  "strategy_mode": "hierarchical",
  "matching_keys": [
    {{
      "field_group": "<logical name>",
{src_field_block_key}
      "match_type": "exact",
      "is_primary": true,
      "similarity_threshold": null,
      "tolerance": null,
      "composite_key_fields": null,
      "description": "<brief description>"
    }}
  ],
  "comparison_fields": [
    {{
      "field_group": "<logical name>",
{src_field_block_cmp}
      "match_type": "numeric",
      "tolerance": 0.01,
      "similarity_threshold": null,
      "severity": "critical",
      "description": "<brief description>"
    }}
  ]
}}
"""


def _read_sample(file_path: str, n: int = SAMPLE_ROWS) -> Tuple[List[str], List[Dict[str, str]]]:
    """Return (column_names, first-n-rows) from a CSV file.
    Opens with utf-8-sig to strip the BOM that Windows tools sometimes write.
    """
    with open(file_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        columns = reader.fieldnames or []
        rows = []
        for i, row in enumerate(reader):
            if i >= n:
                break
            rows.append(dict(row))
    return list(columns), rows


def _build_discovery_prompt(
    source_names: List[str],
    schemas: List[Tuple[List[str], List[Dict[str, str]]]],
) -> str:
    """Build the user prompt with schema + sample data for all configured sources.
    source_names contains only the real sources; padding ghosts are not in this list.
    """
    parts = []
    for name, (columns, rows) in zip(source_names, schemas):
        parts.append(f"--- {name} ---")
        parts.append(f"Columns: {columns}")
        parts.append("Sample rows:")
        for row in rows:
            parts.append(f"  {json.dumps(row)}")
    return "\n".join(parts)


# Keys that must be present at the top level of a valid discovery response
_REQUIRED_TOP_LEVEL_KEYS = {"matching_keys", "comparison_fields"}


def _is_valid_discovery_json(data: Dict[str, Any]) -> bool:
    """Return True if the parsed dict looks like a complete discovery response."""
    return bool(_REQUIRED_TOP_LEVEL_KEYS & set(data.keys()))


def _extract_fenced_blocks(text: str) -> List[Dict[str, Any]]:
    """
    Extract every fenced ```(json)? ... ``` block from text and return those
    that parse as valid JSON (object or array).
    """
    results = []
    search_from = 0
    while True:
        fence_start = text.find("```", search_from)
        if fence_start == -1:
            break
        inner = text[fence_start + 3:]
        if inner.startswith("json"):
            inner = inner[4:]
        elif inner.startswith("\n"):
            inner = inner[1:]
        fence_end = inner.find("```")
        if fence_end != -1:
            inner = inner[:fence_end]
        candidate = inner.strip()
        if candidate.startswith(("{", "[")):
            try:
                results.append(json.loads(candidate))
            except json.JSONDecodeError:
                pass
        search_from = fence_start + 3
    return results


def _parse_discovery_response(raw: str) -> Dict[str, Any]:
    """
    Parse the LLM JSON response.

    The LLM can produce its response in several formats; we try them in order:

    1. All fenced ```json ... ``` blocks that start with { — return the first
       that contains both 'matching_keys' and 'comparison_fields'.

    2. Split-array format — LLM emits separate fenced arrays under prose headers
       like "**Matching Keys**" / "**Comparison Fields**". Collect all fenced
       arrays, label them by the nearest preceding heading, and assemble into
       a single dict. Also extract strategy_mode from surrounding prose.

    3. The last top-level { ... } brace span (most likely to be the final summary).

    4. The first top-level { ... } brace span.

    5. Raw parse of the whole string.
    """
    import re
    text = raw.strip()

    # --- Pattern 1: fenced object blocks ---
    search_from = 0
    while True:
        fence_start = text.find("```", search_from)
        if fence_start == -1:
            break
        inner = text[fence_start + 3:]
        if inner.startswith("json"):
            inner = inner[4:]
        elif inner.startswith("\n"):
            inner = inner[1:]
        fence_end = inner.find("```")
        if fence_end != -1:
            inner = inner[:fence_end]
        candidate = inner.strip()
        if candidate.startswith("{"):
            try:
                data = json.loads(candidate)
                if _is_valid_discovery_json(data):
                    return data
            except json.JSONDecodeError:
                pass
        search_from = fence_start + 3

    # --- Pattern 2: split-array format ---
    # LLM emitted separate arrays under headings such as:
    #   **Matching Keys** / **Comparison Fields** / **Strategy Mode**
    # Collect all fenced JSON arrays, associate each with its nearest preceding
    # label, then assemble into one dict.
    all_blocks = _extract_fenced_blocks(text)
    arrays = [b for b in all_blocks if isinstance(b, list)]
    if len(arrays) >= 2:
        # Map each array to the nearest heading that precedes its fence position
        # by scanning for label keywords in the text before each block
        label_patterns = {
            "matching_keys":     re.compile(r"matching.?key", re.I),
            "comparison_fields": re.compile(r"comparison.?field", re.I),
        }
        assembled: Dict[str, Any] = {}

        # Walk through fenced blocks in order, tracking their position in text
        # so we can inspect the preceding prose for heading labels.
        mk_idx, cf_idx = None, None
        fence_positions = []
        pos = 0
        for block in all_blocks:
            if not isinstance(block, list):
                continue
            fence_pos = text.find("```", pos)
            fence_positions.append(fence_pos)
            pos = fence_pos + 3 if fence_pos != -1 else pos

        for i, (arr, fpos) in enumerate(zip(arrays, fence_positions)):
            if fpos == -1:
                continue
            preceding = text[max(0, fpos - 300):fpos].lower()
            if label_patterns["matching_keys"].search(preceding) and mk_idx is None:
                assembled["matching_keys"] = arr
                mk_idx = i
            elif label_patterns["comparison_fields"].search(preceding) and cf_idx is None:
                assembled["comparison_fields"] = arr
                cf_idx = i

        # Fallback assignment if heading detection didn't work
        if "matching_keys" not in assembled and arrays:
            assembled["matching_keys"] = arrays[0]
        if "comparison_fields" not in assembled and len(arrays) > 1:
            assembled["comparison_fields"] = arrays[1]

        # Extract strategy_mode from prose
        strategy_match = re.search(
            r'\b(hierarchical|composite|fuzzy)\b', text, re.I
        )
        if strategy_match:
            assembled["strategy_mode"] = strategy_match.group(1).lower()

        if _is_valid_discovery_json(assembled):
            return assembled

    # --- Pattern 3: last top-level { ... } span (final summary block) ---
    brace_end = text.rfind("}")
    if brace_end != -1:
        depth = 0
        for i in range(brace_end, -1, -1):
            if text[i] == "}":
                depth += 1
            elif text[i] == "{":
                depth -= 1
            if depth == 0:
                candidate = text[i:brace_end + 1]
                try:
                    data = json.loads(candidate)
                    if _is_valid_discovery_json(data):
                        return data
                except json.JSONDecodeError:
                    pass
                break

    # --- Pattern 4: first top-level { ... } span ---
    brace_start = text.find("{")
    if brace_start != -1 and brace_end is not None and brace_end > brace_start:
        candidate = text[brace_start:brace_end + 1]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    # --- Fallback: attempt to parse the whole string ---
    return json.loads(text)


def _build_matching_key_configs(raw_keys: List[Dict[str, Any]]) -> List[MatchingKeyConfig]:
    configs = []
    for k in raw_keys:
        try:
            configs.append(MatchingKeyConfig(
                field_group=k["field_group"],
                source1_field=k["source1_field"],
                source2_field=k["source2_field"],
                source3_field=k.get("source3_field"),  # optional — absent in 2-source configs
                match_type=k.get("match_type", "exact"),
                is_primary=bool(k.get("is_primary", False)),
                similarity_threshold=k.get("similarity_threshold"),
                tolerance=k.get("tolerance"),
                description=k.get("description"),
            ))
        except Exception as e:
            logger.warning("SchemaDiscoveryAgent: skipping malformed matching_key %s — %s", k, e)
    return configs


def _build_comparison_field_configs(raw_fields: List[Dict[str, Any]]) -> List[ComparisonFieldConfig]:
    configs = []
    for f in raw_fields:
        try:
            configs.append(ComparisonFieldConfig(
                field_group=f["field_group"],
                source1_field=f["source1_field"],
                source2_field=f["source2_field"],
                source3_field=f.get("source3_field"),  # optional — absent in 2-source configs
                match_type=f.get("match_type", "exact"),
                tolerance=f.get("tolerance"),
                similarity_threshold=f.get("similarity_threshold"),
                severity=f.get("severity", "medium"),
                description=f.get("description"),
            ))
        except Exception as e:
            logger.warning("SchemaDiscoveryAgent: skipping malformed comparison_field %s — %s", f, e)
    return configs


# Suffixes / substrings that commonly mark local per-system reference IDs
_LOCAL_ID_MARKERS = (
    "_id", "_ref", "_num", "voucher", "claim", "ledger", "gateway", "ref_",
    "invoice", "ticket", "receipt",
)

# Column name substrings that suggest an email field
_EMAIL_COL_MARKERS = ("email", "mail", "e_mail")

# Column name substrings that suggest a shared product/SKU code
_SKU_COL_MARKERS = ("sku", "product_code", "item_code", "barcode", "gtin", "upc", "ean",
                    "article_no", "product_id", "part_no", "part_number")

# Column name substrings that suggest a date field
_DATE_COL_MARKERS = ("date", "timestamp", "_time", "_day", "_when")

# Column name substrings that suggest a monetary amount field
_AMOUNT_COL_MARKERS = ("amount", "amt", "total", "sum", "price", "value", "cost", "fee")


def _looks_like_local_id(field_name: str) -> bool:
    """Return True if the field name looks like an auto-generated per-system ID."""
    name = field_name.lower()
    return any(marker in name for marker in _LOCAL_ID_MARKERS)


def _find_columns_by_markers(
    schemas: List[Tuple[List[str], List[Dict[str, str]]]],
    markers: tuple,
) -> Optional[Tuple[str, str, Optional[str]]]:
    """
    Scan column names across configured sources for a field matching any marker.
    Returns (src1_col, src2_col, src3_col) if found across all active sources, else None.
    """
    active_schemas = [s for s in schemas if s[1]] or schemas[:2]
    matches = []
    for columns, _rows in active_schemas:
        found = next(
            (c for c in columns if any(m in c.lower() for m in markers)),
            None,
        )
        matches.append(found)
    if all(matches):
        s1 = matches[0]
        s2 = matches[1] if len(matches) > 1 else matches[0]
        s3 = matches[2] if len(matches) > 2 else None
        return s1, s2, s3
    return None


def _values_overlap(
    key: "MatchingKeyConfig",
    schemas: List[Tuple[List[str], List[Dict[str, str]]]],
) -> bool:
    """
    Return True if the sample values for this key have ANY overlap across
    all active sources — meaning the field really is a shared identifier
    (e.g. REC-001 appears in all sources), not a per-system local ID.
    """
    cols = [c for c in [key.source1_field, key.source2_field, key.source3_field] if c is not None]
    value_sets = []
    for (col, (_, rows)) in zip(cols, schemas):
        vals = {str(row[col]) for row in rows if col in row and row[col]}
        value_sets.append(vals)
    if len(value_sets) < 2:
        return False
    if len(value_sets) == 2:
        return bool(value_sets[0] & value_sets[1])
    return bool(value_sets[0] & value_sets[1]) and bool(value_sets[0] & value_sets[2])


def _three_way_overlap_ratio(
    col_triple: Tuple[Any, ...],
    schemas: List[Tuple[List[str], List[Dict[str, str]]]],
) -> float:
    """
    Return the fraction of values that appear in ALL active sources simultaneously.
    """
    cols = [c for c in col_triple if c is not None]
    sets = []
    for col, (_, rows) in zip(cols, schemas):
        sets.append({str(row[col]) for row in rows if col in row and row[col]})
    if not sets:
        return 0.0
    union = set().union(*sets)
    if not union:
        return 0.0
    common = set.intersection(*sets)
    return len(common) / len(union)


_DATE_RE = re.compile(
    r'^\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2}(:\d{2})?)?$'
)


def _values_identical_across_sources(
    col_triple: Tuple[Any, ...],
    schemas: List[Tuple[List[str], List[Dict[str, str]]]],
) -> bool:
    """
    Return True if, for every row position, the value is identical across all active sources.
    """
    cols = [c for c in col_triple if c is not None]
    active_schemas = schemas[:len(cols)]
    row_count = min((len(rows) for _, rows in active_schemas), default=0)
    for i in range(row_count):
        vals = []
        for col, (_, rows) in zip(cols, active_schemas):
            v = rows[i].get(col, "") if i < len(rows) else ""
            vals.append(str(v))
        if not all(vals):
            continue
        if len(set(vals)) != 1:
            return False
    return True


def _infer_match_type(
    col_triple: Tuple[str, str, str],
    schemas: List[Tuple[List[str], List[Dict[str, str]]]],
) -> Tuple[str, Optional[float], Optional[float]]:
    """
    Infer the best match_type for a column group from its sample values.
    Returns (match_type, tolerance, similarity_threshold).

    Rules (purely data-driven, no column name assumptions):
    1. If all non-empty values parse as numbers  → numeric (tolerance=0.01)
    2. If all non-empty values parse as ISO dates → date
    3. If values are IDENTICAL row-by-row across all sources → exact
       (catches identifier columns like ACC101/ACC101/ACC101 that happen to
        have low cardinality but are not status/category fields)
    4. If distinct value count is low relative to row count (<=40%) → categorical
       (only reached when values differ across sources, i.e. a real enum field)
    5. Default → fuzzy (similarity_threshold=0.85)
    """
    all_values: List[str] = []
    for col, (_, rows) in zip(col_triple, schemas):
        all_values.extend(str(row[col]) for row in rows if col in row and row[col])

    if not all_values:
        return "exact", None, None

    # 1. Numeric?
    def _is_numeric(v: str) -> bool:
        try:
            float(v.replace(",", ""))
            return True
        except ValueError:
            return False

    if all(_is_numeric(v) for v in all_values):
        return "numeric", 0.01, None

    # 2. Date?
    if all(_DATE_RE.match(v) for v in all_values):
        return "date", None, None

    # 3. Exact row-by-row match across sources?
    if _values_identical_across_sources(col_triple, schemas):
        return "exact", None, None

    # 4. Categorical? (few distinct values AND values differ across sources,
    #    meaning it's a genuine enum with different representations per system)
    total_rows = sum(len(rows) for _, rows in schemas)
    distinct = len(set(all_values))
    if total_rows > 0 and distinct / total_rows <= 0.4:
        return "categorical", None, None

    # 5. Default: fuzzy
    return "fuzzy", None, 0.85


def _infer_severity(match_type: str) -> str:
    """Map match_type to a default severity level."""
    return {
        "numeric":     "critical",
        "date":        "high",
        "categorical": "medium",
        "exact":       "high",
        "fuzzy":       "low",
        "semantic":    "low",
    }.get(match_type, "medium")


def _key_cardinality(
    key: "MatchingKeyConfig",
    schemas: List[Tuple[List[str], List[Dict[str, str]]]],
) -> int:
    """Return the minimum number of distinct values this key has across all active sources."""
    cols = [c for c in [key.source1_field, key.source2_field, key.source3_field] if c is not None]
    counts = []
    for col, (_, rows) in zip(cols, schemas):
        distinct = len({str(row[col]) for row in rows if col in row and row[col]})
        counts.append(distinct)
    return min(counts) if counts else 0


def _correct_primary_key_choice(
    matching_keys: List[MatchingKeyConfig],
    comparison_fields: List[ComparisonFieldConfig],
    schemas: List[Tuple[List[str], List[Dict[str, str]]]],
) -> Optional[Tuple[List[MatchingKeyConfig], List[ComparisonFieldConfig]]]:
    """
    Detect and fix the 'ambiguous primary key' problem — where the LLM chose a
    lower-quality key as is_primary=true when a better candidate exists either
    among the other matching keys OR among the comparison fields.
    """
    if not matching_keys:
        return None

    primary_keys = [k for k in matching_keys if k.is_primary]
    if not primary_keys:
        return None

    def _is_numeric_metric_field(cols: Tuple[Any, ...]) -> bool:
        """
        Dynamically determine if a field is a numeric metric from actual source data
        (e.g. amounts, balances, quantities, floats/decimals) rather than an ID key.
        """
        active_cols = [c for c in cols if c is not None]
        if not active_cols:
            return False
        # Use data-driven type inference on actual sample row values
        triple = (
            cols[0] if len(cols) > 0 else None,
            cols[1] if len(cols) > 1 else None,
            cols[2] if len(cols) > 2 else None,
        )
        mtype, _, _ = _infer_match_type(triple, schemas)
        return mtype == "numeric"

    def _within_source_duplicates(cols: Tuple[Any, ...]) -> int:
        """Count total duplicate values within each individual source."""
        total = 0
        active_cols = [c for c in cols if c is not None]
        for col, (_, rows) in zip(active_cols, schemas):
            vals = [str(r[col]) for r in rows if col in r and r[col]]
            total += len(vals) - len(set(vals))
        return total

    def _mk_score(k: MatchingKeyConfig) -> Tuple[int, float, int]:
        card = _key_cardinality(k, schemas)
        ratio = _three_way_overlap_ratio(
            (k.source1_field, k.source2_field, k.source3_field), schemas
        )
        dupes = _within_source_duplicates(
            (k.source1_field, k.source2_field, k.source3_field)
        )
        return card, ratio, -dupes

    def _cf_score(f: ComparisonFieldConfig) -> Tuple[int, float, int]:
        """Score a comparison field the same way as a matching key."""
        cols = [c for c in (f.source1_field, f.source2_field, f.source3_field) if c is not None]
        active_schemas = schemas[:len(cols)]
        counts = [
            len({str(r[c]) for r in rows if c in r and r[c]})
            for c, (_, rows) in zip(cols, active_schemas)
        ]
        card = min(counts) if counts else 0
        ratio = _three_way_overlap_ratio((f.source1_field, f.source2_field, f.source3_field), schemas)
        dupes = _within_source_duplicates((f.source1_field, f.source2_field, f.source3_field))
        return card, ratio, -dupes

    def _cf_values_overlap(f: ComparisonFieldConfig) -> bool:
        cols = [c for c in (f.source1_field, f.source2_field, f.source3_field) if c is not None]
        sets = []
        for col, (_, rows) in zip(cols, schemas):
            sets.append({str(r[col]) for r in rows if col in r and r[col]})
        if len(sets) < 2:
            return False
        if len(sets) == 2:
            return bool(sets[0] & sets[1])
        return bool(sets[0] & sets[1]) and bool(sets[0] & sets[2])

    primary_score = min(_mk_score(k) for k in primary_keys)

    # --- Candidates from other matching keys (non-primary, non-composite) ---
    mk_candidates = [
        k for k in matching_keys
        if not k.is_primary
        and not k.composite_key_fields
        and _values_overlap(k, schemas)
        and _mk_score(k) > primary_score
    ]

    # --- Candidates from comparison fields ---
    # Promote when score strictly beats primary.
    # Also promote on a tie when the field has exact match_type and full overlap
    # ratio (1.0) — these are strong identifier fields that the LLM placed in
    # comparison_fields instead of matching_keys.
    def _is_strong_id_candidate(f: ComparisonFieldConfig) -> bool:
        """True if this comparison field looks like a record-level identifier
        that belongs in matching_keys — exact match type and full 3-way overlap."""
        if f.match_type != "exact":
            return False
        cols = (f.source1_field, f.source2_field, f.source3_field)
        return _three_way_overlap_ratio(cols, schemas) == 1.0

    cf_candidates = [
        f for f in comparison_fields
        if _cf_values_overlap(f)
        and (
            _cf_score(f) > primary_score
            or (
                _cf_score(f) == primary_score
                and _is_strong_id_candidate(f)
            )
        )
    ]

    # When multiple cf_candidates tie on score, prefer the one NOT already used
    # as the current primary's field_group — i.e. the genuinely new candidate.
    # Also prefer candidates that are NOT already represented in matching_keys
    # under a different field_group (avoid demoting the right key by mistake).
    current_primary_fields = {
        k.source1_field for k in primary_keys
    } | {k.source2_field for k in primary_keys} | {k.source3_field for k in primary_keys}
    cf_candidates_not_primary = [
        f for f in cf_candidates
        if f.source1_field not in current_primary_fields
        and f.source2_field not in current_primary_fields
        and f.source3_field not in current_primary_fields
    ]
    # Use non-primary candidates if available, otherwise all candidates
    if cf_candidates_not_primary:
        cf_candidates = cf_candidates_not_primary

    if not mk_candidates and not cf_candidates:
        return None

    # Pick the single best candidate across both pools
    best_mk = max(mk_candidates, key=_mk_score) if mk_candidates else None
    best_cf = max(cf_candidates, key=_cf_score) if cf_candidates else None

    # Compare the two pools' best to pick the overall winner
    if best_mk is not None and best_cf is not None:
        promote_from_cf = _cf_score(best_cf) > _mk_score(best_mk)
    elif best_cf is not None:
        promote_from_cf = True
    else:
        promote_from_cf = False

    # --- Build corrected lists ---
    new_matching_keys: List[MatchingKeyConfig] = []
    new_comparison_fields: List[ComparisonFieldConfig] = list(comparison_fields)

    if promote_from_cf:
        best = best_cf
        best_score = _cf_score(best)
        # Demote old primary keys in matching_keys
        for k in matching_keys:
            if _is_numeric_metric_field((k.source1_field, k.source2_field, k.source3_field)):
                # Numeric metric fields belong in comparison_fields, not as fallback matching keys
                triple = (k.source1_field, k.source2_field, k.source3_field)
                mtype, tol, sthresh = _infer_match_type(triple, schemas)
                new_comparison_fields.append(ComparisonFieldConfig(
                    field_group=k.field_group,
                    source1_field=k.source1_field,
                    source2_field=k.source2_field,
                    source3_field=k.source3_field,
                    match_type=mtype,
                    tolerance=tol,
                    similarity_threshold=sthresh,
                    severity=_infer_severity(mtype),
                    description=k.description or f"Auto-detected {k.field_group}",
                ))
            else:
                new_matching_keys.append(MatchingKeyConfig(
                    field_group=k.field_group,
                    source1_field=k.source1_field,
                    source2_field=k.source2_field,
                    source3_field=k.source3_field,
                    match_type=k.match_type,
                    is_primary=False,
                    similarity_threshold=k.similarity_threshold,
                    tolerance=k.tolerance,
                    composite_key_fields=k.composite_key_fields,
                    description=k.description,
                ))
        # Promote the comparison field → new primary matching key
        promoted_match_type = best.match_type if best.match_type in ("exact", "date", "fuzzy") else "exact"
        new_matching_keys.insert(0, MatchingKeyConfig(
            field_group=best.field_group,
            source1_field=best.source1_field,
            source2_field=best.source2_field,
            source3_field=best.source3_field,
            match_type=promoted_match_type,
            is_primary=True,
            description=best.description,
        ))
        # Remove promoted field from comparison_fields
        new_comparison_fields = [
            f for f in new_comparison_fields if f is not best
        ]
    else:
        best = best_mk
        best_score = _mk_score(best)
        for k in matching_keys:
            if k.is_primary:
                new_matching_keys.append(MatchingKeyConfig(
                    field_group=k.field_group,
                    source1_field=k.source1_field,
                    source2_field=k.source2_field,
                    source3_field=k.source3_field,
                    match_type=k.match_type,
                    is_primary=False,
                    similarity_threshold=k.similarity_threshold,
                    tolerance=k.tolerance,
                    composite_key_fields=k.composite_key_fields,
                    description=k.description,
                ))
            elif k is best:
                new_matching_keys.append(MatchingKeyConfig(
                    field_group=k.field_group,
                    source1_field=k.source1_field,
                    source2_field=k.source2_field,
                    source3_field=k.source3_field,
                    match_type=k.match_type,
                    is_primary=True,
                    similarity_threshold=k.similarity_threshold,
                    tolerance=k.tolerance,
                    composite_key_fields=k.composite_key_fields,
                    description=k.description,
                ))
            else:
                new_matching_keys.append(k)

    logger.info(
        "SchemaDiscoveryAgent: correcting primary key — '%s' (card=%d, ratio=%.2f) "
        "-> '%s' (card=%d, ratio=%.2f) [source: %s]",
        primary_keys[0].field_group, primary_score[0], primary_score[1],
        best.field_group, best_score[0], best_score[1],
        "comparison_fields" if promote_from_cf else "matching_keys",
    )

    return new_matching_keys, new_comparison_fields


def _fill_missing_comparison_fields(
    comparison_fields: List[ComparisonFieldConfig],
    matching_keys: List[MatchingKeyConfig],
    schemas: List[Tuple[List[str], List[Dict[str, str]]]],
) -> List[ComparisonFieldConfig]:
    """
    Scan all source schema columns and inject comparison fields that the LLM
    missed. A column group is eligible if:
      - The column exists in all three sources
      - Its values have at least pairwise overlap across sources (it's a shared field)
      - It is not already used as a matching key
      - It is not already present in the comparison_fields list
      - It is not an empty/constant column (cardinality > 0)

    match_type and severity are inferred from the sample values using
    _infer_match_type — no column name heuristics.
    """
    # Collect all column names already accounted for
    used_cols: set = set()
    for k in matching_keys:
        used_cols.update({k.source1_field, k.source2_field, k.source3_field})
    for f in comparison_fields:
        used_cols.update({f.source1_field, f.source2_field, f.source3_field})

    existing_groups = {
        (f.source1_field, f.source2_field, f.source3_field)
        for f in comparison_fields
    }

    col_sets = [set(cols) for cols, _ in schemas]
    added: List[ComparisonFieldConfig] = []

    # Build a map of values per column per source for overlap checks
    def _col_values(src_idx: int, col: str) -> set:
        _, rows = schemas[src_idx]
        return {str(r[col]) for r in rows if col in r and r[col]}

    def _fuzzy_overlap(vals_a: set, vals_b: set, threshold: float = 0.5) -> bool:
        """
        Return True if any value in vals_a has a normalised common-prefix
        similarity >= threshold with any value in vals_b.  This catches columns
        where values differ slightly across sources (e.g. "Amazon" vs "Amazon.com")
        without requiring an exact set intersection.
        """
        for a in vals_a:
            al = a.lower()
            for b in vals_b:
                bl = b.lower()
                # Use longest common prefix length as a lightweight similarity
                common = sum(1 for x, y in zip(al, bl) if x == y)
                denom = max(len(al), len(bl), 1)
                if common / denom >= threshold:
                    return True
        return False

    for c1 in col_sets[0]:
        if c1 in used_cols:
            continue
        s1_vals = _col_values(0, c1)
        if not s1_vals:
            continue

        has_s3 = len(schemas) > 2 and bool(schemas[2][1])
        for c2 in col_sets[1]:
            if c2 in used_cols:
                continue
            s2_vals = _col_values(1, c2)
            # Accept exact overlap OR fuzzy overlap (catches "Amazon" vs "Amazon.com")
            if not (s1_vals & s2_vals) and not _fuzzy_overlap(s1_vals, s2_vals):
                continue

            if not has_s3:
                triple = (c1, c2, None)
                if triple in existing_groups:
                    continue
                match_type, tolerance, sim_threshold = _infer_match_type(triple, schemas)
                severity = _infer_severity(match_type)
                added.append(ComparisonFieldConfig(
                    field_group=f"{c1}",
                    source1_field=c1,
                    source2_field=c2,
                    source3_field=None,
                    match_type=match_type,
                    tolerance=tolerance,
                    similarity_threshold=sim_threshold,
                    severity=severity,
                    description=f"Auto-detected: {c1} / {c2}",
                ))
                used_cols.update({c1, c2})
                existing_groups.add(triple)
                break

            for c3 in col_sets[2]:
                if c3 in used_cols:
                    continue
                s3_vals = _col_values(2, c3)
                if not (s1_vals & s3_vals) and not _fuzzy_overlap(s1_vals, s3_vals):
                    continue

                triple = (c1, c2, c3)
                if triple in existing_groups:
                    continue

                # Infer match type from sample values
                match_type, tolerance, sim_threshold = _infer_match_type(triple, schemas)
                severity = _infer_severity(match_type)

                added.append(ComparisonFieldConfig(
                    field_group=f"{c1}",
                    source1_field=c1,
                    source2_field=c2,
                    source3_field=c3,
                    match_type=match_type,
                    tolerance=tolerance,
                    similarity_threshold=sim_threshold,
                    severity=severity,
                    description=f"Auto-detected: {c1} / {c2} / {c3}",
                ))
                # Mark all three as used so we don't add them again
                used_cols.update({c1, c2, c3})
                existing_groups.add(triple)
                break  # found best c3 for this c2/c1 pair
            else:
                continue
            break  # found best c2 for this c1

    if added:
        logger.info(
            "SchemaDiscoveryAgent: filled %d missing comparison field(s): %s",
            len(added),
            [f.field_group for f in added],
        )

    return comparison_fields + added


def _validate_and_fix_matching_keys(
    matching_keys: List[MatchingKeyConfig],
    schemas: List[Tuple[List[str], List[Dict[str, str]]]],
) -> List[MatchingKeyConfig]:
    """
    Validate that every matching key's source column names actually exist in the
    corresponding source schemas.  The LLM sometimes hallucinates column names
    (e.g. emitting 'txn_id/txn_id/txn_id' for all three sources when the real
    columns are 'transaction_id/txn_id/trans_id').

    For each key:
    - If all three column names are valid → keep as-is.
    - If some column names are wrong → try to find the correct column in that
      source by looking for a column whose VALUES overlap with the valid source's
      values for this key.  Replace only the bad column names.
    - If unfixable (no overlapping column found) → drop the key and log a warning.

    Returns the cleaned list (may be shorter if some keys were unfixable).
    """
    col_sets = [set(cols) for cols, _ in schemas]
    fixed = []

    for k in matching_keys:
        src_cols = [k.source1_field, k.source2_field, k.source3_field]
        # source3_field is None in two-source mode — treat as always valid
        valid = [
            (c is not None) and (c in col_sets[i])
            if c is not None else True
            for i, c in enumerate(src_cols)
        ]

        if all(valid):
            fixed.append(k)
            continue

        # At least one column name is wrong — try to repair using value overlap
        # with the columns that ARE valid as the anchor
        anchor_values = []
        for i, (col, is_valid) in enumerate(zip(src_cols, valid)):
            if is_valid:
                _, rows = schemas[i]
                anchor_values.append({str(r[col]) for r in rows if col in r and r[col]})
            else:
                anchor_values.append(None)

        # We need at least one valid anchor to search from
        anchor_set = next((v for v in anchor_values if v is not None), None)
        if anchor_set is None:
            logger.warning(
                "SchemaDiscoveryAgent: dropping matching key '%s' — "
                "all column names are invalid (%s/%s/%s)",
                k.field_group, *src_cols,
            )
            continue

        repaired_cols = list(src_cols)
        repair_ok = True
        for i, (col, is_valid) in enumerate(zip(src_cols, valid)):
            if is_valid:
                continue
            # Search this source for a column whose values overlap with anchor
            _, rows = schemas[i]
            best_col = None
            for candidate in col_sets[i]:
                cand_vals = {str(r[candidate]) for r in rows if candidate in r and r[candidate]}
                if cand_vals & anchor_set:
                    best_col = candidate
                    break
            if best_col is None:
                repair_ok = False
                break
            repaired_cols[i] = best_col

        if not repair_ok:
            logger.warning(
                "SchemaDiscoveryAgent: dropping matching key '%s' — "
                "could not repair invalid column names (%s/%s/%s)",
                k.field_group, *src_cols,
            )
            continue

        logger.info(
            "SchemaDiscoveryAgent: repaired matching key '%s' columns: "
            "%s/%s/%s -> %s/%s/%s",
            k.field_group,
            src_cols[0], src_cols[1], src_cols[2],
            repaired_cols[0], repaired_cols[1], repaired_cols[2],
        )
        fixed.append(MatchingKeyConfig(
            field_group=k.field_group,
            source1_field=repaired_cols[0],
            source2_field=repaired_cols[1],
            source3_field=repaired_cols[2],
            match_type=k.match_type,
            is_primary=k.is_primary,
            similarity_threshold=k.similarity_threshold,
            tolerance=k.tolerance,
            composite_key_fields=k.composite_key_fields,
            description=k.description,
        ))

    return fixed


def _discover_fallback_matching_keys(
    schemas: List[Tuple[List[str], List[Dict[str, str]]]],
    comparison_fields: List[ComparisonFieldConfig],
) -> List[MatchingKeyConfig]:
    """
    Fallback when the LLM returns no valid matching keys or all keys were dropped.
    Inspects source schemas to find common/overlapping key candidate columns
    (e.g. date fields, ID fields, shared column names with overlapping values).
    """
    if len(schemas) < 2:
        return []

    is_three_way = len(schemas) >= 3 and bool(schemas[2][1])
    cols1, rows1 = schemas[0]
    cols2, rows2 = schemas[1]
    cols3, rows3 = schemas[2] if is_three_way else ([], [])

    candidates: List[Tuple[float, MatchingKeyConfig]] = []

    for c1 in cols1:
        vals1 = {str(r[c1]).strip() for r in rows1 if c1 in r and str(r[c1]).strip()}
        if not vals1:
            continue

        for c2 in cols2:
            vals2 = {str(r[c2]).strip() for r in rows2 if c2 in r and str(r[c2]).strip()}
            if not vals2:
                continue

            overlap_12 = len(vals1 & vals2) / max(len(vals1), len(vals2), 1)
            if overlap_12 <= 0.0:
                continue

            best_c3 = None
            overlap_123 = overlap_12
            if is_three_way:
                best_overlap_3 = 0.0
                for c3 in cols3:
                    vals3 = {str(r[c3]).strip() for r in rows3 if c3 in r and str(r[c3]).strip()}
                    if not vals3:
                        continue
                    o3 = len(vals1 & vals2 & vals3) / max(len(vals1), len(vals2), len(vals3), 1)
                    if o3 > best_overlap_3:
                        best_overlap_3 = o3
                        best_c3 = c3
                if best_overlap_3 <= 0.0:
                    continue
                overlap_123 = best_overlap_3

            # Score candidates: exact name match bonus, date/id bonus, overlap weight
            score = overlap_123 * 100.0
            name_lower1, name_lower2 = c1.lower(), c2.lower()
            if name_lower1 == name_lower2:
                score += 50.0
            if any(term in name_lower1 for term in ("date", "id", "code", "ref", "key", "num")):
                score += 30.0

            field_group = c1 if name_lower1 == name_lower2 else f"{c1}_{c2}"
            key_cfg = MatchingKeyConfig(
                field_group=field_group,
                source1_field=c1,
                source2_field=c2,
                source3_field=best_c3,
                match_type="exact",
                is_primary=True,
                description=f"Fallback discovered matching key from overlapping column values ({c1})",
            )
            candidates.append((score, key_cfg))

    if not candidates:
        return []

    candidates.sort(key=lambda x: x[0], reverse=True)
    return [candidates[0][1]]


def _correct_local_id_keys(
    matching_keys: List[MatchingKeyConfig],
    schemas: List[Tuple[List[str], List[Dict[str, str]]]],
) -> Optional[List[MatchingKeyConfig]]:
    """
    Detect the 'local ID trap' — where the LLM chose per-system reference IDs
    (e.g. expense_id / claim_ref / voucher_id) as matching keys.

    Detection criteria:
      - ALL matching keys use different field names across sources
      - AND all three field names look like local IDs
      - AND sample values do NOT overlap across sources
        (if values DO overlap, the field is a real shared key — keep it)

    Fix 1a (exact SKU): shared product/SKU code column found.
    Fix 1b (fuzzy):     email-like columns found in all three sources.
    Fix 2  (composite): date + amount columns found in all three sources.

    Returns a corrected list, or None if no correction is needed.
    """
    if not matching_keys:
        return None

    # Check if every key has all-different source field names that look like local IDs
    all_local = all(
        (
            (k.source1_field != k.source2_field)
            and (k.source3_field is None or (k.source1_field != k.source3_field and k.source2_field != k.source3_field))
        )
        and (
            _looks_like_local_id(k.source1_field)
            or _looks_like_local_id(k.source2_field)
            or (k.source3_field is not None and _looks_like_local_id(k.source3_field))
        )
        for k in matching_keys
    )

    if not all_local:
        return None

    # Even if names look like local IDs, verify values don't actually overlap.
    # If any key's values ARE shared across sources, the LLM was right — keep them.
    for k in matching_keys:
        if _values_overlap(k, schemas):
            logger.info(
                "SchemaDiscoveryAgent: key '%s' looks like a local ID by name but "
                "values overlap across sources — treating as real shared key, no correction",
                k.field_group,
            )
            return None

    logger.info(
        "SchemaDiscoveryAgent: all matching keys look like local IDs — "
        "checking for shared SKU/email/composite key columns..."
    )

    # Fix 1a: shared exact SKU / product-code key (hierarchical)
    sku_cols = _find_columns_by_markers(schemas, _SKU_COL_MARKERS)
    if sku_cols is not None:
        s1, s2, s3 = sku_cols
        logger.info(
            "SchemaDiscoveryAgent: replacing local-ID keys with exact SKU key "
            "%s / %s / %s", s1, s2, s3
        )
        return [MatchingKeyConfig(
            field_group="product_sku",
            source1_field=s1,
            source2_field=s2,
            source3_field=s3,
            match_type="exact",
            is_primary=True,
            description="Product SKU — auto-corrected from local-ID keys",
        )]

    # Fix 1b: fuzzy email key
    email_cols = _find_columns_by_markers(schemas, _EMAIL_COL_MARKERS)
    if email_cols is not None:
        src1_col, src2_col, src3_col = email_cols
        logger.info(
            "SchemaDiscoveryAgent: replacing local-ID keys with fuzzy email key "
            "%s / %s / %s", src1_col, src2_col, src3_col
        )
        corrected_key = MatchingKeyConfig(
            field_group="employee_email",
            source1_field=src1_col,
            source2_field=src2_col,
            source3_field=src3_col,
            match_type="fuzzy",
            is_primary=False,
            similarity_threshold=0.70,
            description="Fuzzy email key — auto-corrected from local-ID keys",
        )
        return [corrected_key]

    # Fix 2: composite date + amount key
    date_cols   = _find_columns_by_markers(schemas, _DATE_COL_MARKERS)
    amount_cols = _find_columns_by_markers(schemas, _AMOUNT_COL_MARKERS)
    if date_cols is not None and amount_cols is not None:
        s1_date, s2_date, s3_date = date_cols
        s1_amt,  s2_amt,  s3_amt  = amount_cols
        logger.info(
            "SchemaDiscoveryAgent: replacing local-ID keys with composite "
            "date+amount key (%s+%s / %s+%s / %s+%s)",
            s1_date, s1_amt, s2_date, s2_amt, s3_date, s3_amt,
        )
        composite_key = MatchingKeyConfig(
            field_group="composite_date_amount",
            source1_field=s1_date,   # placeholder top-level field (not used in composite mode)
            source2_field=s2_date,
            source3_field=s3_date,
            match_type="exact",
            is_primary=False,
            composite_key_fields=[
                {"source1_field": s1_date, "source2_field": s2_date, "source3_field": s3_date},
                {"source1_field": s1_amt,  "source2_field": s2_amt,  "source3_field": s3_amt},
            ],
            description="Composite date+amount key — auto-corrected from local-ID keys",
        )
        return [composite_key]

    logger.info("SchemaDiscoveryAgent: no SKU/email or date+amount columns found — keeping original keys")
    return None


def _validate_comparison_fields(
    comparison_fields: List[ComparisonFieldConfig],
    schemas: List[Tuple[List[str], List[Dict[str, str]]]],
) -> List[ComparisonFieldConfig]:
    """
    Drop any comparison field whose source column names don't exist in the
    actual source schemas.  This catches the case where the LLM hallucinated
    a column name (e.g. 'selling_price' for source1 when source1 only has
    'unit_price').

    A field is kept if ALL three source column names appear in the respective
    source's column list.
    """
    col_sets = [set(columns) for columns, _ in schemas]
    valid = []

    def _is_num_col(idx: int, col: Optional[str]) -> bool:
        if not col or idx >= len(schemas):
            return True
        _, rows = schemas[idx]
        vals = [str(r[col]).strip() for r in rows if col in r and str(r[col]).strip()]
        if not vals:
            return False
        for v in vals:
            try:
                float(v.replace(",", ""))
            except ValueError:
                return False
        return True

    for f in comparison_fields:
        # source3_field is None in two-source mode — skip that check
        s3_ok = (f.source3_field is None) or (f.source3_field in col_sets[2])
        if not (f.source1_field in col_sets[0] and f.source2_field in col_sets[1] and s3_ok):
            logger.info(
                "SchemaDiscoveryAgent: dropping comparison field '%s' — "
                "column not found in schemas (%s/%s/%s)",
                f.field_group, f.source1_field, f.source2_field, f.source3_field,
            )
            continue

        # Check type compatibility between sources (e.g. text status vs numeric amount)
        s1_num = _is_num_col(0, f.source1_field)
        s2_num = _is_num_col(1, f.source2_field)
        if s1_num != s2_num:
            logger.info(
                "SchemaDiscoveryAgent: dropping comparison field '%s' — "
                "incompatible types (%s is_num=%s vs %s is_num=%s)",
                f.field_group, f.source1_field, s1_num, f.source2_field, s2_num,
            )
            continue

        valid.append(f)
    return valid


def _save_discovered_config(
    original_path: Path,
    client_config: ClientConfiguration,
    discovered_strategy_mode: str,
) -> Path:
    """
    Serialise the enriched ClientConfiguration back to YAML and save it
    alongside the original config as <stem>_discovered.yaml.
    """
    output_path = original_path.parent / f"{original_path.stem}_discovered.yaml"

    def _key_to_dict(k: MatchingKeyConfig) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "field_group": k.field_group,
            "source1_field": k.source1_field,
            "source2_field": k.source2_field,
            "match_type": k.match_type,
            "is_primary": k.is_primary,
            "description": k.description or "",
        }
        if k.source3_field is not None:
            d["source3_field"] = k.source3_field
        if k.similarity_threshold is not None:
            d["similarity_threshold"] = k.similarity_threshold
        if k.tolerance is not None:
            d["tolerance"] = k.tolerance
        if k.composite_key_fields:
            d["composite_key_fields"] = k.composite_key_fields
        return d

    def _field_to_dict(f: ComparisonFieldConfig) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "field_group": f.field_group,
            "source1_field": f.source1_field,
            "source2_field": f.source2_field,
            "match_type": f.match_type,
            "severity": f.severity,
            "description": f.description or "",
        }
        if f.source3_field is not None:
            d["source3_field"] = f.source3_field
        if f.tolerance is not None:
            d["tolerance"] = f.tolerance
        if f.similarity_threshold is not None:
            d["similarity_threshold"] = f.similarity_threshold
        return d

    doc: Dict[str, Any] = {
        "client": {
            "name": client_config.client.name,
            "id": client_config.client.id,
            "description": client_config.client.description
                           + " [auto-discovered]",
            "version": client_config.client.version,
        },
        "matching_keys": [_key_to_dict(k) for k in client_config.matching_keys],
        "comparison_fields": [_field_to_dict(f) for f in client_config.comparison_fields],
        "matching_strategy": {
            "strategy_mode": discovered_strategy_mode,
            "min_confidence_score": client_config.matching_strategy.min_confidence_score,
            "allow_partial_matches": client_config.matching_strategy.allow_partial_matches,
            "auto_discover": False,   # already discovered — no need to re-run
        },
        "data_sources": {
            k: {
                "name": v.name,
                "type": v.type,
                "file_path": v.file_path,
                "enabled": v.enabled,
                "priority": v.priority,
            }
            for k, v in client_config.data_sources.items()
        },
    }

    with open(output_path, "w", encoding="utf-8") as f:
        yaml.dump(doc, f, default_flow_style=False, allow_unicode=True, sort_keys=False)

    return output_path


class SchemaDiscoveryAgent:
    """
    Uses the LLM to auto-discover matching keys and comparison fields from
    source data headers and sample rows.

    Args:
        llm: LLMClient — required (raises if None).
        project_root: Root path used to resolve relative file_path values in config.
    """

    def __init__(self, llm: Any, project_root: Path):
        if llm is None:
            raise ValueError(
                "SchemaDiscoveryAgent requires an LLM. "
                "Set LLM_PROVIDER=ollama (or watsonx / openai) before running auto-discovery."
            )
        self.llm = llm
        self.project_root = project_root

    async def discover(
        self,
        client_config: ClientConfiguration,
        config_path: Path,
    ) -> ClientConfiguration:
        """
        Inspect source files, ask the LLM to infer the schema mapping,
        inject results into client_config, and save a discovered YAML.

        Returns the enriched ClientConfiguration (mutated in place).
        """
        print("[SchemaDiscoveryAgent] Starting auto-discovery - sampling source files...")

        # Collect all enabled sources in declaration order (source1, source2, source3, ...)
        sources = client_config.data_sources
        source_keys = sorted(
            [k for k, v in sources.items() if v.enabled],
            key=lambda k: int(k.replace("source", "") or 0)
        )
        source_names = []
        # llm_schemas: 5-row sample sent to the LLM (token-efficient)
        # scoring_schemas: 30-row sample used for local scoring only
        schemas: List[Tuple[List[str], List[Dict[str, str]]]] = []
        scoring_schemas: List[Tuple[List[str], List[Dict[str, str]]]] = []

        for key in source_keys:
            src = sources[key]
            file_path = str(self.project_root / (src.file_path or ""))
            columns, rows = _read_sample(file_path, SAMPLE_ROWS)
            _, scoring_rows = _read_sample(file_path, _SCORING_ROWS)
            source_names.append(src.name)
            schemas.append((columns, rows))
            scoring_schemas.append((columns, scoring_rows))
            print(f"[SchemaDiscoveryAgent]   {src.name}: {len(columns)} columns, "
                  f"{len(rows)} sample rows (scoring: {len(scoring_rows)} rows)")

        # Pad schemas to at least 3 entries so all helper functions that index
        # schemas[2] work safely when fewer than 3 sources are configured.
        while len(schemas) < 3:
            ghost_cols = schemas[0][0]
            schemas.append((ghost_cols, []))
            scoring_schemas.append((ghost_cols, []))

        # Build and send prompt — system prompt is tailored to the actual source count
        system_prompt = _build_system_prompt(source_names)
        user_prompt = _build_discovery_prompt(source_names, schemas)
        print("[SchemaDiscoveryAgent] Sending schema to LLM for analysis...")

        raw = await self.llm.complete(system=system_prompt, user=user_prompt)

        # Parse response
        try:
            data = _parse_discovery_response(raw)
        except json.JSONDecodeError as e:
            raise ValueError(
                f"SchemaDiscoveryAgent: LLM returned non-JSON response.\n"
                f"Raw response:\n{raw}\nError: {e}"
            )

        matching_keys = _build_matching_key_configs(data.get("matching_keys", []))
        comparison_fields = _build_comparison_field_configs(data.get("comparison_fields", []))

        # ---------------------------------------------------------------
        # Post-processing correction 0a: validate and repair matching key
        # column names.  The LLM sometimes hallucinates column names (e.g.
        # 'txn_id/txn_id/txn_id' instead of 'transaction_id/txn_id/trans_id').
        # Repaired keys get the correct column names; unrepairable ones are
        # dropped.  This must run first so all later corrections work on
        # valid column references.
        # ---------------------------------------------------------------
        before_mk = len(matching_keys)
        matching_keys = _validate_and_fix_matching_keys(matching_keys, schemas)
        fixed_count = before_mk - len(matching_keys)
        repaired_count = sum(
            1 for k in matching_keys
            if k.description and "repaired" in (k.description or "").lower()
        )
        if before_mk != len(matching_keys):
            print(f"[SchemaDiscoveryAgent] Validated matching keys: "
                  f"{before_mk} -> {len(matching_keys)} (dropped {fixed_count} invalid)")

        if not matching_keys:
            matching_keys = _discover_fallback_matching_keys(scoring_schemas, comparison_fields)
            if matching_keys:
                print(f"[SchemaDiscoveryAgent] Discovered fallback matching key: '{matching_keys[0].field_group}'")

        # ---------------------------------------------------------------
        # Post-processing correction 0b: drop comparison fields whose column
        # names don't exist in the actual source schemas (LLM hallucination).
        # ---------------------------------------------------------------
        before = len(comparison_fields)
        comparison_fields = _validate_comparison_fields(comparison_fields, schemas)
        dropped = before - len(comparison_fields)
        if dropped:
            print(f"[SchemaDiscoveryAgent] Dropped {dropped} comparison field(s) "
                  f"with non-existent column names")

        # ---------------------------------------------------------------
        # Post-processing correction 1: fill missing comparison fields
        # Run BEFORE primary key correction so that any field the LLM missed
        # (e.g. transaction_id placed in comparison_fields or omitted entirely)
        # is present when the primary key correction evaluates candidates.
        # Uses scoring_schemas (30 rows) for better overlap detection.
        # ---------------------------------------------------------------
        before_fill = len(comparison_fields)
        comparison_fields = _fill_missing_comparison_fields(
            comparison_fields, matching_keys, scoring_schemas
        )
        filled = len(comparison_fields) - before_fill
        if filled:
            print(f"[SchemaDiscoveryAgent] Filled {filled} missing comparison field(s) "
                  f"from schema scan")

        # ---------------------------------------------------------------
        # Post-processing correction 2: ambiguous primary key
        # Uses scoring_schemas (30 rows) so duplicate counts reliably
        # distinguish record-level IDs from grouping IDs.
        # ---------------------------------------------------------------
        pk_result = _correct_primary_key_choice(matching_keys, comparison_fields, scoring_schemas)
        if pk_result is not None:
            old_primary = next((k for k in matching_keys if k.is_primary), None)
            matching_keys, comparison_fields = pk_result
            new_primary = next((k for k in matching_keys if k.is_primary), None)
            print(
                f"[SchemaDiscoveryAgent] Corrected primary key: "
                f"'{old_primary.field_group if old_primary else '?'}' "
                f"-> '{new_primary.field_group if new_primary else '?'}'"
            )

        # ---------------------------------------------------------------
        # Post-processing correction 3: local ID trap
        # If the LLM picked per-system reference IDs as keys (e.g. expense_id
        # / claim_ref / voucher_id) instead of the shared email field, detect
        # and replace with a fuzzy email key.
        # ---------------------------------------------------------------
        corrected = _correct_local_id_keys(matching_keys, schemas)
        if corrected is not None:
            if corrected[0].match_type == "fuzzy":
                correction_type = "fuzzy email key"
            elif corrected[0].is_primary:
                correction_type = "exact SKU/product-code key"
            else:
                correction_type = "composite date+amount key"
            print(f"[SchemaDiscoveryAgent] Corrected: replaced local-ID keys with {correction_type}")
            matching_keys = corrected

        if not matching_keys:
            matching_keys = _discover_fallback_matching_keys(scoring_schemas, comparison_fields)
            if matching_keys:
                print(f"[SchemaDiscoveryAgent] Discovered fallback matching key: '{matching_keys[0].field_group}'")

        if not matching_keys:
            raise ValueError(
                f"SchemaDiscoveryAgent: LLM did not return any valid matching_keys.\n"
                f"Raw LLM response:\n{raw}\n"
                f"Parsed data keys: {list(data.keys())}\n"
                f"Raw matching_keys from LLM: {data.get('matching_keys', [])}"
            )

        # ---------------------------------------------------------------
        # Post-processing correction 4: strategy validation
        # If the LLM says "composite" but the key has is_primary=True and no
        # composite_key_fields, it really means hierarchical — correct it.
        # If a fuzzy key was detected/injected, force strategy=fuzzy.
        # ---------------------------------------------------------------
        discovered_strategy = data.get("strategy_mode",
                                       client_config.matching_strategy.strategy_mode)
        has_primary = any(k.is_primary for k in matching_keys)
        has_composite = any(k.composite_key_fields for k in matching_keys)
        has_fuzzy_key = any(k.match_type == "fuzzy" for k in matching_keys)

        if has_composite:
            # A composite key was discovered or injected — force composite strategy
            discovered_strategy = "composite"
        elif discovered_strategy == "composite" and has_primary and not has_composite:
            # LLM said composite but key is really a primary — correct to hierarchical
            discovered_strategy = "hierarchical"
            logger.info("SchemaDiscoveryAgent: corrected strategy composite -> hierarchical "
                        "(primary key found, no composite_key_fields)")
        elif has_fuzzy_key and not has_primary:
            discovered_strategy = "fuzzy"

        # Inject into config
        client_config.matching_keys = matching_keys
        client_config.comparison_fields = comparison_fields
        client_config.matching_strategy = MatchingStrategyConfig(
            strategy_mode=discovered_strategy,
            min_confidence_score=client_config.matching_strategy.min_confidence_score,
            allow_partial_matches=client_config.matching_strategy.allow_partial_matches,
            auto_discover=False,
        )

        print(f"[SchemaDiscoveryAgent] Discovered strategy : {discovered_strategy}")
        print(f"[SchemaDiscoveryAgent] Matching keys       : {len(matching_keys)}")
        print(f"[SchemaDiscoveryAgent] Comparison fields   : {len(comparison_fields)}")
        for k in matching_keys:
            print(f"[SchemaDiscoveryAgent]   KEY  [{k.match_type}] {k.field_group} - "
                  f"{k.source1_field} / {k.source2_field} / {k.source3_field}")
        for f in comparison_fields:
            print(f"[SchemaDiscoveryAgent]   CMP  [{f.match_type}] {f.field_group} - "
                  f"{f.source1_field} / {f.source2_field} / {f.source3_field}")

        # Save enriched config for review / reuse
        saved_path = _save_discovered_config(config_path, client_config, discovered_strategy)
        print(f"[SchemaDiscoveryAgent] Discovered config saved -> {saved_path}")
        print("[SchemaDiscoveryAgent]   Review and use the saved YAML directly next time "
              "(auto_discover: false) to skip re-discovery.")

        return client_config
