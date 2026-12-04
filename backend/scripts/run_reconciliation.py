#!/usr/bin/env python3
"""
Unified agentic reconciliation runner.

Loads any client YAML config and reconciles the three configured CSV sources.
The matching strategy (hierarchical / composite) is read from the config file —
no code change is needed to switch between clients.

Usage (run from project root):
    python backend/scripts/run_reconciliation.py config/my_client.yaml
    python backend/scripts/run_reconciliation.py config/composite_client.yaml
    python backend/scripts/run_reconciliation.py config/fuzzy_client.yaml

To enable LLM-backed recommendations (requires Ollama running locally):
    set LLM_PROVIDER=ollama
    python backend/scripts/run_reconciliation.py config/my_client.yaml
"""
import argparse
import asyncio
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# Add backend/src to path regardless of where the script is invoked from
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.adapters.csv_adapter import CSVAdapter
from src.agents.hybrid_agent import HybridAgent
from src.agents.orchestrator_agent import OrchestratorAgent
from src.core.matching_engine import MatchingEngine
from src.llm.llm_client import LLMClient
from src.models.reconciliation import DataSourceConfig, SourceType


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_single_lookup(records, field_name):
    """O(1) lookup by a single field value (primary / secondary key)."""
    lookup = {}
    for record in records:
        value = record.get(field_name)
        if value is not None:
            lookup[str(value)] = record
    return lookup


# ---------------------------------------------------------------------------
# Reconciliation loops — one per strategy_mode
# ---------------------------------------------------------------------------

async def _run_hierarchical(orchestrator, matching_engine, field_mappings,
                             data1, data2, data3, has_source3: bool = True):
    """
    Hierarchical strategy:
      Level 1 — primary key (single field, exact)
      Level 2 — secondary key (single field, exact) fallback
      Level 3 — composite key (multi-field join) fallback
    """
    primary_key_mapping = next(
        (m for m in field_mappings if m.is_key and m.key_priority == 1), None
    )
    secondary_key_mapping = next(
        (m for m in field_mappings if m.is_key and m.key_priority == 2
         and not m.composite_key_fields), None
    )
    composite_key_mapping = next(
        (m for m in field_mappings if m.is_key and m.composite_key_fields), None
    )

    primary_lookup2   = _build_single_lookup(data2, primary_key_mapping.source2_field)   if (primary_key_mapping and primary_key_mapping.source2_field) else {}
    primary_lookup3   = _build_single_lookup(data3, primary_key_mapping.source3_field)   if (primary_key_mapping and primary_key_mapping.source3_field and data3) else {}
    secondary_lookup2 = _build_single_lookup(data2, secondary_key_mapping.source2_field) if (secondary_key_mapping and secondary_key_mapping.source2_field) else {}
    secondary_lookup3 = _build_single_lookup(data3, secondary_key_mapping.source3_field) if (secondary_key_mapping and secondary_key_mapping.source3_field and data3) else {}

    if composite_key_mapping and composite_key_mapping.composite_key_fields:
        ck_fields = composite_key_mapping.composite_key_fields
        s2_ck = [f["source2_field"] for f in ck_fields if "source2_field" in f and f["source2_field"]]
        composite_lookup2 = MatchingEngine.build_composite_lookup(data2, s2_ck) if s2_ck else {}
        s3_ck = [f["source3_field"] for f in ck_fields if "source3_field" in f and f["source3_field"]]
        composite_lookup3 = MatchingEngine.build_composite_lookup(data3, s3_ck) if (s3_ck and data3) else {}
    else:
        composite_lookup2 = {}
        composite_lookup3 = {}

    results = []
    matched_s2_ids: set = set()
    matched_s3_ids: set = set()

    for i, record1 in enumerate(data1):
        record2 = None
        record3 = None
        matched_with_secondary_key = False
        matched_with_composite_key = False

        # Level 1 — primary key
        if primary_key_mapping:
            pk = record1.get(primary_key_mapping.source1_field)
            if pk is not None:
                pk_str = str(pk)
                c2 = primary_lookup2.get(pk_str)
                if c2 is not None and id(c2) not in matched_s2_ids:
                    record2 = c2
                if data3:
                    c3 = primary_lookup3.get(pk_str)
                    if c3 is not None and id(c3) not in matched_s3_ids:
                        record3 = c3

        # Level 2 — secondary key fallback
        needs_fallback = (record2 is None) or (bool(data3) and record3 is None)
        if needs_fallback and secondary_key_mapping:
            sk = record1.get(secondary_key_mapping.source1_field)
            if sk is not None:
                sk_str = str(sk)
                if record2 is None:
                    c2 = secondary_lookup2.get(sk_str)
                    if c2 is not None and id(c2) not in matched_s2_ids:
                        record2 = c2
                        matched_with_secondary_key = True
                if data3 and record3 is None:
                    c3 = secondary_lookup3.get(sk_str)
                    if c3 is not None and id(c3) not in matched_s3_ids:
                        record3 = c3
                        matched_with_secondary_key = True

        # Level 3 — composite key fallback
        needs_fallback = (record2 is None) or (bool(data3) and record3 is None)
        if needs_fallback and composite_key_mapping and composite_key_mapping.composite_key_fields:
            ck_fields = composite_key_mapping.composite_key_fields
            ck_parts = [str(record1.get(f.get("source1_field", ""), "")) for f in ck_fields]
            ck_str = "|".join(ck_parts)
            if any(ck_parts):
                if record2 is None:
                    candidates2 = composite_lookup2.get(ck_str, [])
                    while candidates2:
                        cand = candidates2.pop(0)
                        if id(cand) not in matched_s2_ids:
                            record2 = cand
                            matched_with_composite_key = True
                            break
                if data3 and record3 is None:
                    candidates3 = composite_lookup3.get(ck_str, [])
                    while candidates3:
                        cand = candidates3.pop(0)
                        if id(cand) not in matched_s3_ids:
                            record3 = cand
                            matched_with_composite_key = True
                            break

        if record2 is not None:
            matched_s2_ids.add(id(record2))
        if record3 is not None:
            matched_s3_ids.add(id(record3))

        if not has_source3:
            record3 = None
        result = await matching_engine.match_records(record1, record2, record3)
        results.append(result)
        orchestrator.report_record(i + 1, result, matched_with_secondary_key, matched_with_composite_key)

    # Emit source2 records that were never matched by any source1 record
    for rec2 in data2:
        if id(rec2) not in matched_s2_ids:
            matched_s2_ids.add(id(rec2))
            rec3 = None
            if has_source3 and data3:
                # Try to pair with an unconsumed source3 counterpart
                if primary_key_mapping and primary_key_mapping.source2_field and primary_key_mapping.source3_field:
                    k2 = rec2.get(primary_key_mapping.source2_field)
                    if k2 is not None:
                        c3 = primary_lookup3.get(str(k2))
                        if c3 is not None and id(c3) not in matched_s3_ids:
                            rec3 = c3
                            matched_s3_ids.add(id(c3))
                if rec3 is None and secondary_key_mapping and secondary_key_mapping.source2_field and secondary_key_mapping.source3_field:
                    k2 = rec2.get(secondary_key_mapping.source2_field)
                    if k2 is not None:
                        c3 = secondary_lookup3.get(str(k2))
                        if c3 is not None and id(c3) not in matched_s3_ids:
                            rec3 = c3
                            matched_s3_ids.add(id(c3))

            result = await matching_engine.match_records(None, rec2, rec3)
            results.append(result)

    # Emit source3 records that were never matched at all
    if has_source3 and data3:
        for rec3 in data3:
            if id(rec3) not in matched_s3_ids:
                matched_s3_ids.add(id(rec3))
                result = await matching_engine.match_records(None, None, rec3)
                results.append(result)

    return results


async def _run_composite(orchestrator, matching_engine, field_mappings,
                          data1, data2, data3, has_source3: bool = True):
    """
    Composite-only strategy:
      Matches exclusively via composite key (multi-field join).
      Primary / secondary single-field lookups are skipped entirely.
    """
    composite_key_mapping = next(
        (m for m in field_mappings if m.is_key and m.composite_key_fields), None
    )

    if composite_key_mapping and composite_key_mapping.composite_key_fields:
        ck_fields = composite_key_mapping.composite_key_fields
        s2_ck = [f["source2_field"] for f in ck_fields if "source2_field" in f and f["source2_field"]]
        composite_lookup2 = MatchingEngine.build_composite_lookup(data2, s2_ck) if s2_ck else {}
        s3_ck = [f["source3_field"] for f in ck_fields if "source3_field" in f and f["source3_field"]]
        composite_lookup3 = MatchingEngine.build_composite_lookup(data3, s3_ck) if (s3_ck and data3) else {}
    else:
        composite_lookup2 = {}
        composite_lookup3 = {}

    results = []

    for i, record1 in enumerate(data1):
        record2 = None
        record3 = None

        if composite_key_mapping and composite_key_mapping.composite_key_fields:
            ck_fields = composite_key_mapping.composite_key_fields
            ck_parts = [str(record1.get(f.get("source1_field", ""), "")) for f in ck_fields]
            ck_str = "|".join(ck_parts)
            if any(ck_parts):
                candidates2 = composite_lookup2.get(ck_str, [])
                if candidates2:
                    record2 = candidates2.pop(0)
                if data3:
                    candidates3 = composite_lookup3.get(ck_str, [])
                    if candidates3:
                        record3 = candidates3.pop(0)

        if not has_source3:
            record3 = None
        result = await matching_engine.match_records(record1, record2, record3)
        results.append(result)
        orchestrator.report_record(
            i + 1, result, used_secondary=False, used_composite=True, composite_is_primary=True
        )

    return results


async def _run_fuzzy(orchestrator, matching_engine, field_mappings,
                     data1, data2, data3, has_source3: bool = True):
    """
    Fuzzy key strategy.

    The goal is: records that represent the same real-world entity across any
    combination of sources must end up in the SAME output row.

    Strategy
    --------
    Pass 1 — source1-anchored:
      For each s1 record, find the best-matching s2 and s3 candidates
      independently.  When a candidate is found it is removed from the pool.
      Crucially, if s2 is found but s3 is NOT found via s1's key, we also try
      matching s3 against s2's key — because s2↔s3 similarity may be higher
      than s1↔s3 (e.g. "john.doe" vs "johndoe" scores differently than
      "john.doe@co.uk" vs "johndoe@acme.com").

    Pass 2 — s2 ↔ s3 leftovers:
      Any s2 record not consumed in Pass 1 is fuzzy-matched against remaining
      s3 candidates.  Row has source1_present=False.

    Pass 3 — singletons:
      Any record still in either pool is emitted as a solo row.
    """
    fuzzy_key_mapping = next(
        (m for m in field_mappings if m.is_key and m.match_type.value == "fuzzy"), None
    )

    if fuzzy_key_mapping is None:
        raise ValueError("strategy_mode='fuzzy' requires at least one matching_key with match_type='fuzzy'")

    threshold = fuzzy_key_mapping.similarity_threshold or 0.70
    s1_field = fuzzy_key_mapping.source1_field
    s2_field = fuzzy_key_mapping.source2_field
    s3_field = fuzzy_key_mapping.source3_field

    candidates2 = list(data2)
    candidates3 = list(data3) if has_source3 else []

    results = []

    # ── Pass 1: source1-anchored ─────────────────────────────────────────────
    for i, record1 in enumerate(data1):
        record2 = None
        record3 = None

        key1 = record1.get(s1_field) if s1_field else None
        if key1 is not None:
            key1_str = str(key1)

            if s2_field:
                record2 = MatchingEngine.build_fuzzy_key_match(
                    value1=key1_str,
                    candidates=candidates2,
                    field_name=s2_field,
                    threshold=threshold,
                )

            if has_source3 and s3_field:
                # Try matching s3 using s1's key first
                record3 = MatchingEngine.build_fuzzy_key_match(
                    value1=key1_str,
                    candidates=candidates3,
                    field_name=s3_field,
                    threshold=threshold,
                )
                # If s1 didn't find s3 but s2 was found, try s3 via s2's key.
                # This handles cases where s1↔s3 similarity is below threshold
                # but s2↔s3 similarity is above it (e.g. different email formats).
                if record3 is None and record2 is not None:
                    key2_str = str(record2.get(s2_field, ""))
                    record3 = MatchingEngine.build_fuzzy_key_match(
                        value1=key2_str,
                        candidates=candidates3,
                        field_name=s3_field,
                        threshold=threshold,
                    )

        result = await matching_engine.match_records(record1, record2, record3)
        results.append(result)
        orchestrator.report_record(
            i + 1, result, used_secondary=False, used_composite=False, used_fuzzy_key=True
        )

    # ── Pass 2: match leftover s2 records against leftover s3 ────────────────
    if has_source3:
        candidates3_pool = list(candidates3)   # mutable pool for Pass 2 matching
        matched_s3_ids: set = set()            # ids of s3 records consumed in Pass 2

        for rec2 in list(candidates2):
            key_val2 = rec2.get(s2_field)
            rec3 = None
            if key_val2 is not None:
                rec3 = MatchingEngine.build_fuzzy_key_match(
                    value1=str(key_val2),
                    candidates=candidates3_pool,
                    field_name=s3_field,
                    threshold=threshold,
                )
            if rec3 is not None:
                matched_s3_ids.add(id(rec3))
            result = await matching_engine.match_records(None, rec2, rec3)
            results.append(result)

        # ── Pass 3: s3 records not consumed by Pass 1 or Pass 2 ──────────────
        for rec3 in candidates3:
            if id(rec3) not in matched_s3_ids:
                result = await matching_engine.match_records(None, None, rec3)
                results.append(result)
    else:
        # No source3 — emit leftover s2 records as solo rows
        for rec2 in candidates2:
            result = await matching_engine.match_records(None, rec2, None)
            results.append(result)

    return results


async def _run_hybrid(orchestrator, matching_engine, field_mappings,
                      data1, data2, data3, has_source3: bool = True, llm=None):
    """
    Hybrid strategy:
      Phase 1 — run the fuzzy strategy (or hierarchical when no fuzzy key is
                configured) to collect as many deterministic matches as possible.
      Phase 2 — pass the still-unmatched raw records to HybridAgent, which uses
                the LLM (if available) to identify 1:1, 1:N, and N:1 matches.
      Returns the combined result list (Phase 1 matched + Phase 2 LLM results).

    When llm=None, Phase 2 is skipped and unmatched records are emitted as solo
    rows (identical to the behaviour of _run_fuzzy / _run_hierarchical today).
    """
    from src.agents.hybrid_agent import HybridAgent  # local import avoids circular refs

    # --- Phase 1 -----------------------------------------------------------
    # Determine whether a fuzzy key exists; fall back to hierarchical if not.
    has_fuzzy_key = any(
        m.is_key and m.match_type.value == "fuzzy" for m in field_mappings
    )
    if has_fuzzy_key:
        phase1_results = await _run_fuzzy(
            orchestrator, matching_engine, field_mappings,
            data1, data2, data3, has_source3=has_source3,
        )
    else:
        phase1_results = await _run_hierarchical(
            orchestrator, matching_engine, field_mappings,
            data1, data2, data3, has_source3=has_source3,
        )

    # --- Separate matched from unmatched results ---------------------------
    matched_results = [r for r in phase1_results if r.is_match]

    # Collect the raw record dicts for records Phase 1 left unmatched.
    # A result is "unmatched" when it represents a solo row (only one source
    # present) regardless of is_match value.
    unmatched1 = [
        r.source1_data for r in phase1_results
        if r.source1_present and not r.source2_present and not r.source3_present
        and r.source1_data is not None
    ]
    unmatched2 = [
        r.source2_data for r in phase1_results
        if r.source2_present and not r.source1_present and not r.source3_present
        and r.source2_data is not None
    ]
    unmatched3 = [
        r.source3_data for r in phase1_results
        if r.source3_present and not r.source1_present and not r.source2_present
        and r.source3_data is not None
    ] if has_source3 else []

    # --- Phase 2 — LLM matching on the leftover pool ----------------------
    agent = HybridAgent(llm=llm)
    phase2_results = await agent.match(unmatched1, unmatched2, unmatched3, has_source3)

    return matched_results + phase2_results


# ---------------------------------------------------------------------------
# Aggregation Helper for Date-Bucketed / Multi-to-One Reconciliations
# ---------------------------------------------------------------------------

def _maybe_aggregate_source_records(
    data: List[Dict[str, Any]],
    target_data: List[Dict[str, Any]],
    key_field: str,
    target_key_field: str,
) -> List[Dict[str, Any]]:
    """
    If data has multiple rows per key_field (e.g. raw transaction log) while target_data
    has 1 row per key_field (e.g. daily summary report), aggregate data by key_field.
    Computes sums for amount/numeric fields, row counts, and settled sums.
    """
    if not data or not key_field:
        return data

    keys = [str(r.get(key_field, "")).strip() for r in data if r.get(key_field)]
    if len(keys) == len(set(keys)):
        # Already unique keys, no aggregation needed
        return data

    target_keys = [str(r.get(target_key_field, "")).strip() for r in target_data if r.get(target_key_field)]
    if len(target_keys) != len(set(target_keys)):
        # Target also has duplicates, cannot simply roll up
        return data

    # Group data by key_field
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for r in data:
        k = str(r.get(key_field, "")).strip()
        if k:
            groups.setdefault(k, []).append(r)

    aggregated: List[Dict[str, Any]] = []
    for k, rows in groups.items():
        count = len(rows)
        amounts = []
        settled_amounts = []
        for r in rows:
            amt_val = None
            for f in ("amount", "txn_amount", "transaction_amount", "amt", "daily_total", "total_amount", "value"):
                if f in r and r[f] is not None and str(r[f]).strip():
                    try:
                        amt_val = float(str(r[f]).replace("$", "").replace(",", "").strip())
                        break
                    except ValueError:
                        pass
            if amt_val is not None:
                amounts.append(amt_val)
                status_val = str(r.get("status", "")).lower()
                if status_val in ("completed", "settled", "success", "paid"):
                    settled_amounts.append(amt_val)

        total_sum = sum(amounts) if amounts else 0.0
        settled_sum = sum(settled_amounts) if settled_amounts else 0.0

        agg_row: Dict[str, Any] = {key_field: k}
        agg_row["daily_total"] = f"{total_sum:.2f}"
        agg_row["amount"] = f"{total_sum:.2f}"
        agg_row["total_amount"] = f"{total_sum:.2f}"
        agg_row["transaction_count"] = str(count)
        agg_row["count"] = str(count)
        agg_row["settled_amount"] = f"{settled_sum:.2f}"

        # Copy any other common fields from first row
        for f, val in rows[0].items():
            if f not in agg_row:
                agg_row[f] = val

        aggregated.append(agg_row)

    print(f"[OrchestratorAgent] Auto-aggregated {len(data)} raw transaction records into {len(aggregated)} bucketed summary records by '{key_field}'")
    return aggregated


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main(config_path: Path):
    project_root = Path(__file__).resolve().parents[2]

    # --- LLM client (optional for normal runs, required for auto-discovery) ---
    llm = None
    if os.environ.get("LLM_PROVIDER"):
        llm = LLMClient.from_env()
        print(f"[OrchestratorAgent] LLM enabled: {llm}")
    else:
        print("[OrchestratorAgent] LLM disabled — using rule-based fallback. "
              "Set LLM_PROVIDER=ollama to enable.")

    orchestrator = OrchestratorAgent(llm=llm, project_root=project_root)

    # --- Config Agent: load and validate YAML ---
    client_config = orchestrator.load_config(config_path)

    # --- Auto-discovery: LLM infers matching keys + comparison fields ---
    if client_config.matching_strategy.auto_discover:
        if llm is None:
            raise RuntimeError(
                "auto_discover=true requires an LLM provider.\n"
                "Set LLM_PROVIDER=ollama (or watsonx / openai) and re-run."
            )
        await orchestrator.discover_and_enrich_config(client_config, config_path)

        # Discovery is complete — stop here and wait for human review.
        # The reconciliation must be run separately using the saved _discovered.yaml.
        discovered_path = config_path.parent / f"{config_path.stem}_discovered.yaml"
        print()
        print("=" * 70)
        print("  AUTO-DISCOVERY COMPLETE — ACTION REQUIRED")
        print("=" * 70)
        print()
        print(f"  Discovered config saved to:")
        print(f"    {discovered_path}")
        print()
        print("  Next steps:")
        print("  1. Review the discovered YAML and verify the field mappings.")
        print("  2. Edit if needed (match types, tolerances, add/remove fields).")
        print("  3. Once approved, run reconciliation with:")
        print(f"    python backend/scripts/run_reconciliation.py {discovered_path.relative_to(project_root)}")
        print()
        print("  NOTE: Reconciliation has NOT been run yet.")
        print("=" * 70)
        return

    strategy = client_config.matching_strategy.strategy_mode

    # --- Ingestion ---
    def make_adapter(source):
        return CSVAdapter(
            DataSourceConfig(
                name=source.name,
                type=SourceType.FILE,
                enabled=source.enabled,
                connection={},
                key_fields=[],
                compare_fields=[],
            ),
            str(project_root / (source.file_path or "")),
        )

    has_source3 = "source3" in client_config.data_sources and client_config.data_sources["source3"].enabled

    adapter1 = make_adapter(client_config.data_sources["source1"])
    adapter2 = make_adapter(client_config.data_sources["source2"])
    adapter3 = make_adapter(client_config.data_sources["source3"]) if has_source3 else None

    await adapter1.connect()
    await adapter2.connect()
    if adapter3:
        await adapter3.connect()

    data1 = await adapter1.fetch_data()
    data2 = await adapter2.fetch_data()
    data3 = await adapter3.fetch_data() if adapter3 else []

    orchestrator.report_header(
        client_config.client.name,
        len(data1),
        len(data2),
        len(data3) if has_source3 else None,
    )

    # --- Matching Agent: build engine + mappings ---
    matching_engine, field_mappings = orchestrator.build_matching_components(client_config)

    # Auto-aggregate data if reconciling M:1 transactions against summaries
    primary_key_mapping = next(
        (m for m in field_mappings if m.is_key and (m.key_priority == 1 or m.composite_key_fields)), None
    )
    if primary_key_mapping and primary_key_mapping.source1_field and primary_key_mapping.source2_field:
        data1 = _maybe_aggregate_source_records(
            data1, data2, primary_key_mapping.source1_field, primary_key_mapping.source2_field
        )

    # --- Dispatch to the correct reconciliation loop ---
    if strategy == "composite":
        results = await _run_composite(orchestrator, matching_engine, field_mappings, data1, data2, data3, has_source3=has_source3)
    elif strategy == "fuzzy":
        results = await _run_fuzzy(orchestrator, matching_engine, field_mappings, data1, data2, data3, has_source3=has_source3)
    elif strategy == "hybrid":
        results = await _run_hybrid(orchestrator, matching_engine, field_mappings, data1, data2, data3, has_source3=has_source3, llm=llm)
    else:
        # "hierarchical" (default) — also handles any future strategy gracefully
        results = await _run_hierarchical(orchestrator, matching_engine, field_mappings, data1, data2, data3, has_source3=has_source3)

    # --- Summary, discrepancy analysis, recommendations ---
    orchestrator.report_summary(results)

    source_names = {k: v.name for k, v in client_config.data_sources.items() if v.enabled}
    discrepancy_summary = orchestrator.analyze_discrepancies(results, source_names=source_names)
    print("\n[DiscrepancyAgent] Top discrepancy fields:", discrepancy_summary["top_fields"])
    print("[DiscrepancyAgent] Categories:", discrepancy_summary["categories"])

    recommendations = await orchestrator.recommend_resolutions(discrepancy_summary)

    # --- Excel Export ---
    output_excel_path = orchestrator.export_excel_report(
        results,
        client_config,
        output_dir=project_root / "output",
        discrepancy_summary=discrepancy_summary,
        recommendations=recommendations,
    )

    await adapter1.disconnect()
    await adapter2.disconnect()
    if adapter3:
        await adapter3.disconnect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run three-way data reconciliation for a given client config."
    )
    parser.add_argument(
        "config",
        help="Path to the client YAML config file (e.g. config/my_client.yaml)",
    )
    args = parser.parse_args()

    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = Path(__file__).resolve().parents[2] / config_path

    asyncio.run(main(config_path))
