"""
Matching engine for intelligent record comparison
"""
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta
import logging
from rapidfuzz import fuzz
import numpy as np

from src.models.reconciliation import MatchResult, FieldMapping, MatchType

logger = logging.getLogger(__name__)

_SEMANTIC_SYSTEM_PROMPT = (
    "You are a financial data reconciliation expert. "
    "You will be given three short text values from three different banking systems "
    "describing the same transaction field. "
    "Decide whether they all convey the same meaning, even if the wording differs. "
    "Reply with ONLY a JSON object in this exact format, no explanation: "
    '{"match": true, "score": 0.95, "reason": "brief explanation"}'
)


class MatchingEngine:
    """
    Engine for matching records across three data sources.
    Supports exact, fuzzy, numeric, date, categorical, and semantic matching.

    Args:
        field_mappings: List of FieldMapping objects.
        strategy_mode:  "hierarchical" (default) | "composite" | "weighted".
        llm:            Optional LLMClient for semantic match type.
                        If None, semantic fields fall back to fuzzy matching.
    """

    def __init__(
        self,
        field_mappings: List[FieldMapping],
        strategy_mode: str = "hierarchical",
        llm=None,                           # LLMClient | None
    ):
        self.field_mappings = field_mappings
        self.strategy_mode = strategy_mode
        self.llm = llm
        self.has_source3 = any(m.source3_field is not None for m in field_mappings)
        self.key_mappings = [m for m in field_mappings if m.is_key]
        self.primary_key_mappings   = [m for m in self.key_mappings if m.key_priority == 1]
        self.secondary_key_mappings = [m for m in self.key_mappings if m.key_priority == 2]
        # composite key mapping: the single FieldMapping that carries composite_key_fields
        self.composite_key_mapping  = next(
            (m for m in self.key_mappings if m.composite_key_fields), None
        )
        self.compare_mappings = [m for m in field_mappings if not m.is_key]
    
    async def match_records(
        self,
        source1_record: Optional[Dict[str, Any]],
        source2_record: Optional[Dict[str, Any]],
        source3_record: Optional[Dict[str, Any]] = None
    ) -> MatchResult:
        """
        Match records across data sources (2-way or 3-way)
        
        Args:
            source1_record: Record from primary source
            source2_record: Record from secondary source
            source3_record: Record from tertiary source (optional)
            
        Returns:
            MatchResult with comparison details
        """
        # Extract key values
        key_values = self._extract_key_values(
            source1_record,
            source2_record,
            source3_record
        )
        
        # Check presence in each source
        source1_present = source1_record is not None
        source2_present = source2_record is not None
        source3_present = (source3_record is not None) if self.has_source3 else None

        # If record missing from any expected source, it's not a complete match
        required_present = source1_present and source2_present and (source3_present if self.has_source3 else True)
        if not required_present:
            return MatchResult(
                key_values=key_values,
                is_match=False,
                confidence_score=0.0,
                source1_present=source1_present,
                source2_present=source2_present,
                source3_present=source3_present,
                source1_data=source1_record,
                source2_data=source2_record,
                source3_data=source3_record,
                discrepancies=[],
            )

        # Compare fields across whichever sources are present.
        # Pass None for the absent source — _compare_field / match helpers
        # already skip None values so a missing source never causes a false mismatch.
        discrepancies = []
        field_scores = []

        for mapping in self.compare_mappings:
            field_result = await self._compare_field(
                mapping,
                source1_record,
                source2_record,
                source3_record,
            )

            field_scores.append(field_result["score"])

            if not field_result["match"] and field_result.get("discrepancy"):
                discrepancies.append(field_result["discrepancy"])

        confidence_score = np.mean(field_scores) if field_scores else 1.0

        # is_match = all present sources agree on all compared fields AND
        # all expected sources are present (a partial set is never a full match).
        all_present = source1_present and source2_present and (source3_present if self.has_source3 else True)
        is_match = bool(len(discrepancies) == 0 and all_present)

        return MatchResult(
            key_values=key_values,
            is_match=is_match,
            confidence_score=float(confidence_score),
            source1_present=source1_present,
            source2_present=source2_present,
            source3_present=source3_present,
            source1_data=source1_record,
            source2_data=source2_record,
            source3_data=source3_record,
            discrepancies=discrepancies,
            match_details={
                "field_scores": field_scores,
                "total_fields_compared": len(self.compare_mappings),
            },
        )
    
    async def _compare_field(
        self,
        mapping: FieldMapping,
        source1_record: Dict[str, Any],
        source2_record: Dict[str, Any],
        source3_record: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Compare a single field across sources (2-way or 3-way)
        
        Returns:
            Dictionary with match result, score, and discrepancy details
        """
        # Extract field values — any record may be None (absent source)
        value1 = source1_record.get(mapping.source1_field) if source1_record is not None and mapping.source1_field else None
        value2 = source2_record.get(mapping.source2_field) if source2_record is not None and mapping.source2_field else None
        value3 = source3_record.get(mapping.source3_field) if source3_record is not None and mapping.source3_field else None
        
        # Handle null / blank values — treat all-empty as a match (nothing to compare)
        def _is_blank(v: Any) -> bool:
            return v is None or str(v).strip() == ""

        has_s3 = self.has_source3 and mapping.source3_field is not None
        if _is_blank(value1) and _is_blank(value2) and (not has_s3 or _is_blank(value3)):
            return {
                "match": True,
                "score": 1.0,
                "discrepancy": None
            }
        
        # Perform comparison based on match type
        if mapping.match_type == MatchType.EXACT:
            result = self._exact_match(value1, value2, value3 if has_s3 else None)
        
        elif mapping.match_type == MatchType.FUZZY:
            result = self._fuzzy_match(
                value1, value2, value3 if has_s3 else None,
                mapping.similarity_threshold or 0.85
            )
        
        elif mapping.match_type == MatchType.NUMERIC:
            result = self._numeric_match(
                value1, value2, value3 if has_s3 else None,
                mapping.tolerance or 0.01
            )
        
        elif mapping.match_type == MatchType.DATE:
            result = self._date_match(value1, value2, value3 if has_s3 else None)
        
        elif mapping.match_type == MatchType.CATEGORICAL:
            result = self._categorical_match(value1, value2, value3 if has_s3 else None)

        elif mapping.match_type == MatchType.SEMANTIC:
            result = await self._semantic_match(value1, value2, value3 if has_s3 else None)

        else:
            # Default to exact match
            result = self._exact_match(value1, value2, value3 if has_s3 else None)
        
        # Add field information to discrepancy
        if not result["match"]:
            disc = {
                "field": mapping.field_group,
                "source1_field": mapping.source1_field,
                "source2_field": mapping.source2_field,
                "source1_value": value1,
                "source2_value": value2,
                "match_type": mapping.match_type.value,
                "score": result["score"]
            }
            if has_s3:
                disc["source3_field"] = mapping.source3_field
                disc["source3_value"] = value3
            result["discrepancy"] = disc
        
        return result
    
    def _exact_match(
        self,
        value1: Any,
        value2: Any,
        value3: Any = None
    ) -> Dict[str, Any]:
        """Exact match comparison — None values (missing field) are skipped."""
        str1 = str(value1) if value1 is not None else None
        str2 = str(value2) if value2 is not None else None
        str3 = str(value3) if value3 is not None else None

        if not self.has_source3 or value3 is None:
            match = (str1 is not None and str2 is not None and str1 == str2)
        else:
            match = (str1 is not None and str2 is not None and str3 is not None and str1 == str2 == str3)

        score = 1.0 if match else 0.0

        return {"match": match, "score": score, "discrepancy": None}
    
    def _fuzzy_match(
        self,
        value1: Any,
        value2: Any,
        value3: Any = None,
        threshold: float = 0.85
    ) -> Dict[str, Any]:
        """Fuzzy string matching using Levenshtein distance"""
        str1 = str(value1) if value1 is not None else ""
        str2 = str(value2) if value2 is not None else ""
        
        if value3 is None and not self.has_source3:
            score_12 = fuzz.ratio(str1, str2) / 100.0
            match = score_12 >= threshold
            return {
                "match": match,
                "score": score_12,
                "discrepancy": None
            }

        str3 = str(value3) if value3 is not None else ""
        
        # Calculate pairwise similarity scores
        score_12 = fuzz.ratio(str1, str2) / 100.0
        score_13 = fuzz.ratio(str1, str3) / 100.0
        score_23 = fuzz.ratio(str2, str3) / 100.0
        
        # Average similarity
        avg_score = (score_12 + score_13 + score_23) / 3.0
        
        # All pairs must meet threshold
        match = (score_12 >= threshold and
                score_13 >= threshold and
                score_23 >= threshold)
        
        return {
            "match": match,
            "score": avg_score,
            "discrepancy": None
        }
    
    def _numeric_match(
        self,
        value1: Any,
        value2: Any,
        value3: Any = None,
        tolerance: float = 0.01
    ) -> Dict[str, Any]:
        """Numeric comparison with tolerance"""
        try:
            num1 = float(value1) if value1 is not None else None
            num2 = float(value2) if value2 is not None else None

            if num1 is None or num2 is None:
                return {
                    "match": False,
                    "score": 0.0,
                    "discrepancy": None
                }

            diff_12 = abs(num1 - num2)
            denom = (tolerance * 10) if tolerance > 0 else 1.0

            if value3 is None and not self.has_source3:
                match = diff_12 <= tolerance
                score = max(0.0, 1.0 - (diff_12 / denom))
                return {
                    "match": match,
                    "score": score,
                    "discrepancy": None
                }

            num3 = float(value3) if value3 is not None else None
            if num3 is None:
                return {
                    "match": False,
                    "score": 0.0,
                    "discrepancy": None
                }

            diff_13 = abs(num1 - num3)
            diff_23 = abs(num2 - num3)

            match = (diff_12 <= tolerance and
                    diff_13 <= tolerance and
                    diff_23 <= tolerance)

            max_diff = max(diff_12, diff_13, diff_23)
            score = max(0.0, 1.0 - (max_diff / denom))

            return {
                "match": match,
                "score": score,
                "discrepancy": None
            }
            
        except (ValueError, TypeError):
            return {
                "match": False,
                "score": 0.0,
                "discrepancy": None
            }
    
    def _date_match(
        self,
        value1: Any,
        value2: Any,
        value3: Any = None
    ) -> Dict[str, Any]:
        """Date comparison with tolerance"""
        try:
            # Convert to datetime objects
            date1 = self._parse_date(value1)
            date2 = self._parse_date(value2)
            
            if date1 is None or date2 is None:
                return {
                    "match": False,
                    "score": 0.0,
                    "discrepancy": None
                }
            
            # Check if dates are within 24 hours of each other
            tolerance = timedelta(hours=24)
            diff_12 = abs(date1 - date2)

            if value3 is None and not self.has_source3:
                match = diff_12 <= tolerance
                max_diff_hours = diff_12.total_seconds() / 3600
                score = max(0.0, 1.0 - (max_diff_hours / 24))
                return {
                    "match": match,
                    "score": score,
                    "discrepancy": None
                }

            date3 = self._parse_date(value3)
            if date3 is None:
                return {
                    "match": False,
                    "score": 0.0,
                    "discrepancy": None
                }
            
            diff_13 = abs(date1 - date3)
            diff_23 = abs(date2 - date3)
            
            match = (diff_12 <= tolerance and
                    diff_13 <= tolerance and
                    diff_23 <= tolerance)
            
            max_diff_hours = max(
                diff_12.total_seconds(),
                diff_13.total_seconds(),
                diff_23.total_seconds()
            ) / 3600
            
            score = max(0.0, 1.0 - (max_diff_hours / 24))
            
            return {
                "match": match,
                "score": score,
                "discrepancy": None
            }
            
        except Exception:
            return {
                "match": False,
                "score": 0.0,
                "discrepancy": None
            }
    
    async def _semantic_match(
        self,
        value1: Any,
        value2: Any,
        value3: Any = None,
    ) -> Dict[str, Any]:
        """
        Semantic matching using the LLM.

        Falls back to fuzzy matching if no LLM is configured or the call fails.
        """
        str1 = str(value1) if value1 is not None else ""
        str2 = str(value2) if value2 is not None else ""
        str3 = str(value3) if value3 is not None else ""

        if self.llm is None:
            logger.debug("_semantic_match: no LLM configured, falling back to fuzzy")
            return self._fuzzy_match(value1, value2, value3, threshold=0.60)

        if value3 is not None or self.has_source3:
            user_prompt = (
                f'Value from Core Banking:     "{str1}"\n'
                f'Value from Payment Gateway:  "{str2}"\n'
                f'Value from Accounting System: "{str3}"\n\n'
                "Do all three values convey the same meaning for this transaction field? "
                "Respond ONLY with the JSON object."
            )
        else:
            user_prompt = (
                f'Value from Source 1: "{str1}"\n'
                f'Value from Source 2: "{str2}"\n\n'
                "Do both values convey the same meaning for this transaction field? "
                "Respond ONLY with the JSON object."
            )

        try:
            import json
            raw = await self.llm.complete(system=_SEMANTIC_SYSTEM_PROMPT, user=user_prompt)
            # Strip markdown fences if model wrapped the JSON
            cleaned = raw.strip().strip("```json").strip("```").strip()
            data = json.loads(cleaned)
            match = bool(data.get("match", False))
            score = float(data.get("score", 0.0))
            reason = data.get("reason", "")
            logger.debug("_semantic_match: match=%s score=%.2f reason=%s", match, score, reason)
            return {
                "match": match,
                "score": score,
                "semantic_reason": reason,
                "discrepancy": None,
            }
        except Exception as exc:
            logger.warning("_semantic_match: LLM call failed (%s), falling back to fuzzy", exc)
            return self._fuzzy_match(value1, value2, value3, threshold=0.60)

    def _categorical_match(
        self,
        value1: Any,
        value2: Any,
        value3: Any = None
    ) -> Dict[str, Any]:
        """Categorical value matching (case-insensitive)"""
        str1 = str(value1).lower() if value1 is not None else None
        str2 = str(value2).lower() if value2 is not None else None
        
        if value3 is not None or (self.has_source3 and value3 is not None):
            str3 = str(value3).lower() if value3 is not None else None
            match = (str1 == str2 == str3)
        else:
            match = (str1 == str2)
        score = 1.0 if match else 0.0
        
        return {
            "match": match,
            "score": score,
            "discrepancy": None
        }
    
    def _parse_date(self, value: Any) -> Optional[datetime]:
        """Parse various date formats"""
        if value is None:
            return None
        
        if isinstance(value, datetime):
            return value
        
        try:
            # Try ISO format
            return datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        except Exception:
            pass
        
        try:
            # Try common formats
            from dateutil import parser
            return parser.parse(str(value))
        except Exception:
            return None
    
    def _extract_key_values(
        self,
        source1_record: Optional[Dict[str, Any]],
        source2_record: Optional[Dict[str, Any]],
        source3_record: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Extract key values based on strategy_mode:

        "hierarchical" (default):
          Level 1 — Primary key   (key_priority == 1, single field)
          Level 2 — Secondary key (key_priority == 2, single field)
          Level 3 — Composite key (multiple fields joined with '|') as fallback

        "composite":
          Skips primary/secondary entirely.
          Matches exclusively using composite_key_fields joined with '|'.
          Use when source systems have no shared single-field identifier.
        """
        # Composite-only strategy: skip primary/secondary, go straight to composite key
        if self.strategy_mode == "composite":
            if self.composite_key_mapping is not None:
                composite_value = self._build_composite_key_value(
                    self.composite_key_mapping,
                    source1_record,
                    source2_record,
                    source3_record,
                )
                if composite_value:
                    return {"composite_key": composite_value}
            return {}

        # Hierarchical strategy: primary → secondary → composite fallback
        # Level 1: primary key
        primary_key_values = self._extract_values_from_mappings(
            self.primary_key_mappings,
            source1_record,
            source2_record,
            source3_record,
        )
        if primary_key_values:
            return primary_key_values

        # Level 2: secondary key
        secondary_key_values = self._extract_values_from_mappings(
            self.secondary_key_mappings,
            source1_record,
            source2_record,
            source3_record,
        )
        if secondary_key_values:
            return secondary_key_values

        # Level 3: composite key fallback
        if self.composite_key_mapping is not None:
            composite_value = self._build_composite_key_value(
                self.composite_key_mapping,
                source1_record,
                source2_record,
                source3_record,
            )
            if composite_value:
                return {"composite_key": composite_value}

        return self._extract_values_from_mappings(
            self.key_mappings,
            source1_record,
            source2_record,
            source3_record,
        )

    def _build_composite_key_value(
        self,
        mapping: FieldMapping,
        source1_record: Optional[Dict[str, Any]],
        source2_record: Optional[Dict[str, Any]],
        source3_record: Optional[Dict[str, Any]],
    ) -> str:
        """
        Join all composite_key_fields into a single '|'-delimited string.

        Each entry in composite_key_fields is:
            {"source1_field": "txn_id", "source2_field": "txn_id", "source3_field": "trans_id"}

        Example result: "TXN001|ACC123"
        """
        if not mapping.composite_key_fields:
            return ""

        parts: List[str] = []
        for field_def in mapping.composite_key_fields:
            value = None
            if source1_record:
                value = source1_record.get(field_def.get("source1_field", ""))
            if value is None and source2_record:
                value = source2_record.get(field_def.get("source2_field", ""))
            if value is None and source3_record:
                value = source3_record.get(field_def.get("source3_field", ""))
            parts.append(str(value) if value is not None else "")

        composite = "|".join(parts)
        # Only treat it as valid if at least one part is non-empty
        return composite if any(parts) else ""

    @staticmethod
    def build_fuzzy_key_match(
        value1: str,
        candidates: List[Dict[str, Any]],
        field_name: str,
        threshold: float,
    ) -> Optional[Dict[str, Any]]:
        """
        Find the best-matching record from a candidate list using a weighted
        combination of character-level and token-level similarity.

        Scoring: 70 % ratio (strict character similarity) + 30 % token_set_ratio
        (handles dot/hyphen removal, e.g. "john.doe" vs "johndoe").

        Using token_set_ratio alone caused false positives: "fredrick.wilson@acme.com"
        and "sarah.wilson@acme.co.uk" both contain "wilson" so token_set_ratio scores
        them very high even though they are different people. The weighted blend gives
        ratio the dominant weight so the localpart must actually match.

        Args:
            value1:     The key value from source1.
            candidates: List of unmatched records from source2 or source3.
            field_name: The field in each candidate record to compare against.
            threshold:  Minimum similarity score (0.0 – 1.0) to accept a match.

        Returns:
            The best-matching record dict, or None.
        """
        best_record: Optional[Dict[str, Any]] = None
        best_score: float = -1.0
        best_idx: int = -1

        str1 = str(value1).lower().strip()

        def _localpart(email: str) -> str:
            """Return the part before '@', or the whole string if no '@' present."""
            return email.split("@")[0] if "@" in email else email

        lp1 = _localpart(str1)

        for idx, record in enumerate(candidates):
            str2 = str(record.get(field_name, "")).lower().strip()
            lp2  = _localpart(str2)

            # Score the local-part (before @) only — the domain is often identical
            # across sources and inflates the score for different people.
            # token_set_ratio handles dot/hyphen removal (john.doe vs johndoe).
            # ratio ensures the full local-part must actually align character-by-character.
            char_score  = fuzz.ratio(lp1, lp2) / 100.0
            token_score = fuzz.token_set_ratio(lp1, lp2) / 100.0
            score = 0.7 * char_score + 0.3 * token_score
            if score > best_score:
                best_score = score
                best_record = record
                best_idx = idx

        if best_score >= threshold and best_record is not None:
            # Remove the matched candidate so it cannot be reused
            candidates.pop(best_idx)
            return best_record
        return None

    @staticmethod
    def build_composite_lookup(
        records: List[Dict[str, Any]],
        field_names: List[str],
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Build a dict keyed by composite key string for O(1) lookup.

        Each key maps to a LIST of matching records to correctly handle
        duplicate composite keys (e.g. two transactions on the same date
        with the same amount).  The reconciliation loop pops from the front
        of the list so each source1 record consumes exactly one candidate.

        Args:
            records:     Raw list of record dicts from a source.
            field_names: Fields (in order) to join into the composite key.

        Returns:
            {"2026-05-01|150.00": [{record}, {record}, ...], ...}

        Usage in script:
            composite_lookup2 = MatchingEngine.build_composite_lookup(
                data2, ["payment_date", "payment_amount"]
            )
            candidates = composite_lookup2.get("2026-05-01|150.00", [])
            record2 = candidates.pop(0) if candidates else None
        """
        lookup: Dict[str, List[Dict[str, Any]]] = {}
        for record in records:
            parts = [str(record.get(f, "")) for f in field_names]
            key = "|".join(parts)
            if any(parts):
                lookup.setdefault(key, []).append(record)
        return lookup

    def _extract_values_from_mappings(
        self,
        mappings: List[FieldMapping],
        source1_record: Optional[Dict[str, Any]],
        source2_record: Optional[Dict[str, Any]],
        source3_record: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        key_values = {}

        for mapping in mappings:
            if source1_record:
                value = source1_record.get(mapping.source1_field)
                if value is not None:
                    key_values[mapping.field_group] = value
                    continue

            if source2_record:
                value = source2_record.get(mapping.source2_field)
                if value is not None:
                    key_values[mapping.field_group] = value
                    continue

            if source3_record:
                value = source3_record.get(mapping.source3_field)
                if value is not None:
                    key_values[mapping.field_group] = value

        return key_values

# Made with Bob
