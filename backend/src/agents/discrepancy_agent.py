"""
Discrepancy Agent — classifies and summarizes mismatch patterns.
"""
from collections import Counter
from typing import Any, Dict, List, Optional

from src.models.reconciliation import MatchResult


class DiscrepancyAgent:
    """
    Reviews deterministic match results and adds lightweight
    classification and pattern insight.
    """

    def classify_result(
        self,
        result: MatchResult,
        source_names: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        if result.is_match:
            return {
                "is_match": True,
                "category": "matched",
                "reason": "All compared fields matched across sources.",
                "fields": [],
            }

        names = source_names or {}
        missing_sources = []
        if not result.source1_present:
            missing_sources.append(names.get("source1", "source1"))
        if not result.source2_present:
            missing_sources.append(names.get("source2", "source2"))
        if result.source3_present is False:
            missing_sources.append(names.get("source3", "source3"))

        if missing_sources:
            return {
                "is_match": False,
                "category": "missing_record",
                "reason": f"Record missing from: {', '.join(missing_sources)}",
                "fields": [],
            }

        fields = [disc["field"] for disc in result.discrepancies]
        if len(fields) == 1:
            category = f"single_field_mismatch:{fields[0]}"
            reason = f"Mismatch detected in field: {fields[0]}"
        else:
            category = "multi_field_mismatch"
            reason = f"Mismatch detected in multiple fields: {', '.join(fields)}"

        return {
            "is_match": False,
            "category": category,
            "reason": reason,
            "fields": fields,
        }

    def summarize_results(
        self,
        results: List[MatchResult],
        source_names: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        category_counts = Counter()
        field_counts = Counter()

        for result in results:
            classification = self.classify_result(result, source_names=source_names)
            category_counts[classification["category"]] += 1
            for field in classification["fields"]:
                field_counts[field] += 1

        return {
            "categories": dict(category_counts),
            "top_fields": dict(field_counts.most_common(5)),
        }
