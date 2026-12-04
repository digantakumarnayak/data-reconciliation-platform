"""
Reporting Agent — prints reconciliation results, summary, and exports Excel reports.
"""
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from src.models.reconciliation import MatchResult


class ReportingAgent:
    """
    Responsible for all output formatting and reconciliation reporting.
    Separates presentation from reconciliation logic.
    """

    def print_header(self, client_name: str, count1: int, count2: int, count3: int | None = None) -> None:
        print("=" * 70)
        print("  Testing Reconciliation with Config  [AGENTIC]")
        print("=" * 70)
        print(f"[ReportingAgent] Config: {client_name}")
        print(f"[ReportingAgent] Source 1 records: {count1}")
        print(f"[ReportingAgent] Source 2 records: {count2}")
        if count3 is not None:
            print(f"[ReportingAgent] Source 3 records: {count3}")
        print("\nReconciling Records...")
        print("=" * 70)

    def print_record_result(
        self,
        index: int,
        result: MatchResult,
        used_secondary: bool = False,
        used_composite: bool = False,
        composite_is_primary: bool = False,
        used_fuzzy_key: bool = False,
    ) -> None:
        print(f"\nRecord {index}:")
        print(f"   Key: {result.key_values}")
        print(f"   Match: {'Yes' if result.is_match else 'No'}")
        print(f"   Confidence: {result.confidence_score:.2%}")
        if used_secondary:
            print("   Matched using secondary key fallback")
        if used_composite:
            if composite_is_primary:
                print("   Matched using composite key")
            else:
                print("   Matched using composite key fallback")
        if used_fuzzy_key:
            print("   Matched using fuzzy key")
        if result.discrepancies:
            print(f"   Discrepancies found: {len(result.discrepancies)}")
            for disc in result.discrepancies:
                print(f"      - Field: {disc['field']}")
                print(f"        Source1: {disc['source1_value']}")
                print(f"        Source2: {disc['source2_value']}")
                if "source3_value" in disc and disc.get("source3_field") is not None:
                    print(f"        Source3: {disc['source3_value']}")

    def print_summary(self, results: list[MatchResult]) -> None:
        matched = sum(1 for r in results if r.is_match)
        total = len(results)
        match_rate = matched / total if total > 0 else 0.0

        print("\n" + "=" * 70)
        print("  RECONCILIATION SUMMARY  [ReportingAgent]")
        print("=" * 70)
        print(f"\nTotal records : {total}")
        print(f"Matched       : {matched}")
        print(f"Discrepancies : {total - matched}")
        print(f"Match rate    : {match_rate:.2%}")

    def export_excel(
        self,
        results: list[MatchResult],
        client_config: Any,
        output_dir: Path | str = "output",
        discrepancy_summary: Optional[Dict[str, Any]] = None,
        recommendations: Optional[List[str]] = None,
    ) -> Path:
        """
        Export reconciliation results, summary and resolution recommendations
        into a styled Excel (.xlsx) file.
        Filename format: <STRATEGY>_reconciliation_<TIMESTAMP>.xlsx
        (e.g., FUZZY_reconciliation_20260826120220.xlsx)
        """
        import pandas as pd
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.utils import get_column_letter

        out_dir = Path(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        strategy = getattr(getattr(client_config, "matching_strategy", None), "strategy_mode", "reconciliation")
        strategy_prefix = str(strategy).upper() if strategy else "RECONCILIATION"
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        output_path = out_dir / f"{strategy_prefix}_reconciliation_{timestamp}.xlsx"

        # Determine all source columns across records
        s1_cols: List[str] = []
        s2_cols: List[str] = []
        s3_cols: List[str] = []
        has_s3 = False

        for r in results:
            if r.source1_data:
                for k in r.source1_data.keys():
                    if k not in s1_cols:
                        s1_cols.append(k)
            if r.source2_data:
                for k in r.source2_data.keys():
                    if k not in s2_cols:
                        s2_cols.append(k)
            if r.source3_data:
                has_s3 = True
                for k in r.source3_data.keys():
                    if k not in s3_cols:
                        s3_cols.append(k)
            if r.source3_present is not None:
                has_s3 = True

        today_date_str = datetime.now().strftime("%Y-%m-%d")
        rows: List[Dict[str, Any]] = []
        for i, r in enumerate(results, 1):
            row: Dict[str, Any] = {
                "Record #": i,
                "reconciliation_date": today_date_str,
                "Match Flag": "Y" if r.is_match else "N",
                "Confidence Score": f"{r.confidence_score:.2%}",
                "Match Status": "Matched" if r.is_match else (
                    "Missing Record" if (not r.source1_present or not r.source2_present or (has_s3 and not r.source3_present)) else "Value Mismatch"
                ),
                "Key Values": ", ".join(f"{k}={v}" for k, v in r.key_values.items()) if isinstance(r.key_values, dict) else str(r.key_values),
            }

            # Source 1 data
            s1_data = r.source1_data or {}
            for col in s1_cols:
                row[f"Source1_{col}"] = s1_data.get(col, "")

            # Source 2 data
            s2_data = r.source2_data or {}
            for col in s2_cols:
                row[f"Source2_{col}"] = s2_data.get(col, "")

            # Source 3 data (if applicable)
            if has_s3:
                s3_data = r.source3_data or {}
                for col in s3_cols:
                    row[f"Source3_{col}"] = s3_data.get(col, "")

            # Discrepancy details
            if r.discrepancies:
                disc_strs = []
                for d in r.discrepancies:
                    field = d.get("field", "")
                    v1 = d.get("source1_value", "")
                    v2 = d.get("source2_value", "")
                    v3 = d.get("source3_value", "")
                    if has_s3 and v3:
                        disc_strs.append(f"{field}: (S1={v1}, S2={v2}, S3={v3})")
                    else:
                        disc_strs.append(f"{field}: (S1={v1} vs S2={v2})")
                row["Discrepancy Details"] = "; ".join(disc_strs)
            else:
                row["Discrepancy Details"] = "None"

            rows.append(row)

        df_results = pd.DataFrame(rows)

        # Summary DataFrame
        matched = sum(1 for r in results if r.is_match)
        total = len(results)
        match_rate = (matched / total * 100.0) if total > 0 else 0.0

        summary_data = [
            {"Metric": "Client Name", "Value": getattr(getattr(client_config, "client", None), "name", "Reconciliation Client")},
            {"Metric": "Strategy Mode", "Value": strategy_prefix},
            {"Metric": "Execution Date & Time", "Value": datetime.now().strftime("%Y-%m-%d %H:%M:%S")},
            {"Metric": "Total Records", "Value": total},
            {"Metric": "Matched Records", "Value": matched},
            {"Metric": "Discrepant Records", "Value": total - matched},
            {"Metric": "Match Rate", "Value": f"{match_rate:.2f}%"},
        ]
        if discrepancy_summary:
            categories = discrepancy_summary.get("categories", {})
            for cat, count in categories.items():
                summary_data.append({"Metric": f"Category: {cat}", "Value": count})
            top_fields = discrepancy_summary.get("top_fields", {})
            for fld, count in top_fields.items():
                summary_data.append({"Metric": f"Discrepancy Field: {fld}", "Value": count})

        df_summary = pd.DataFrame(summary_data)

        # Resolution recommendations: "[field] (N records) — advice" -> columns
        rec_rows: List[Dict[str, Any]] = []
        rec_pattern = re.compile(r"^\[(?P<area>[^\]]+)\]\s*(?:\((?P<count>\d+) records\)\s*—\s*)?(?P<text>.*)$", re.DOTALL)
        for i, rec in enumerate(recommendations or [], 1):
            m = rec_pattern.match(rec.strip())
            rec_rows.append({
                "#": i,
                "Field / Category": m.group("area") if m else "",
                "Records Affected": int(m.group("count")) if m and m.group("count") else "",
                "Recommendation": m.group("text").strip() if m else rec.strip(),
            })
        df_recs = pd.DataFrame(rec_rows, columns=["#", "Field / Category", "Records Affected", "Recommendation"])

        # Write to Excel with styling
        with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
            df_results.to_excel(writer, sheet_name="Reconciliation_Results", index=False)
            df_summary.to_excel(writer, sheet_name="Summary", index=False)
            if recommendations is not None:
                df_recs.to_excel(writer, sheet_name="Resolution_Recommendations", index=False)

            # Style Reconciliation_Results sheet
            ws_res = writer.sheets["Reconciliation_Results"]
            header_fill = PatternFill(start_color="0F62FE", end_color="0F62FE", fill_type="solid")
            header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
            thin_border = Border(
                left=Side(style="thin", color="E0E0E0"),
                right=Side(style="thin", color="E0E0E0"),
                top=Side(style="thin", color="E0E0E0"),
                bottom=Side(style="thin", color="E0E0E0"),
            )
            green_fill = PatternFill(start_color="E6F4EA", end_color="E6F4EA", fill_type="solid")
            red_fill = PatternFill(start_color="FCE8E6", end_color="FCE8E6", fill_type="solid")
            green_font = Font(name="Calibri", size=11, bold=True, color="137333")
            red_font = Font(name="Calibri", size=11, bold=True, color="C5221F")

            # Style headers
            for cell in ws_res[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

            # Style data rows
            match_flag_col_idx = None
            for col_idx, col_name in enumerate(df_results.columns, 1):
                if col_name == "Match Flag":
                    match_flag_col_idx = col_idx
                    break

            for row_idx in range(2, len(df_results) + 2):
                is_match_val = ws_res.cell(row=row_idx, column=match_flag_col_idx).value if match_flag_col_idx else None
                row_fill = green_fill if is_match_val == "Y" else red_fill
                row_font = green_font if is_match_val == "Y" else red_font

                for cell in ws_res[row_idx]:
                    cell.border = thin_border
                    if cell.column == match_flag_col_idx:
                        cell.fill = row_fill
                        cell.font = row_font
                        cell.alignment = Alignment(horizontal="center")

            # Auto-fit column widths
            for col in ws_res.columns:
                max_len = max((len(str(c.value or "")) for c in col), default=10)
                col_letter = get_column_letter(col[0].column)
                ws_res.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 45)

            # Style Summary sheet
            ws_sum = writer.sheets["Summary"]
            for cell in ws_sum[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")

            for row in ws_sum.iter_rows(min_row=2, max_row=len(df_summary) + 1, min_col=1, max_col=2):
                for cell in row:
                    cell.border = thin_border
                row[0].font = Font(name="Calibri", size=11, bold=True)

            for col in ws_sum.columns:
                max_len = max((len(str(c.value or "")) for c in col), default=15)
                col_letter = get_column_letter(col[0].column)
                ws_sum.column_dimensions[col_letter].width = min(max(max_len + 4, 18), 50)

            # Style Resolution_Recommendations sheet
            if recommendations is not None:
                ws_rec = writer.sheets["Resolution_Recommendations"]
                for cell in ws_rec[1]:
                    cell.fill = header_fill
                    cell.font = header_font
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                for row in ws_rec.iter_rows(min_row=2, max_row=len(df_recs) + 1):
                    for cell in row:
                        cell.border = thin_border
                        cell.alignment = Alignment(vertical="top", wrap_text=True)
                for letter, width in (("A", 6), ("B", 28), ("C", 18), ("D", 100)):
                    ws_rec.column_dimensions[letter].width = width

        print(f"\n[ReportingAgent] Exported Excel report -> {output_path}")
        return output_path
