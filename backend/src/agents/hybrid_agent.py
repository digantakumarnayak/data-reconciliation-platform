"""
HybridAgent — LLM-powered Phase 2 matching for the Hybrid reconciliation strategy.

Phase 1 (rule-based) runs first and produces matched results plus pools of
unmatched records.  HybridAgent receives those pools and asks an LLM to
identify any remaining matches, including one-to-many and many-to-one
aggregation relationships that deterministic rules cannot handle.

When no LLM is configured (llm=None) or the LLM call fails, every record in
the unmatched pools is emitted as a solo row — identical to the existing
rule-based fallback behaviour.
"""
import json
import logging
from typing import Any, Dict, List, Optional

from src.models.reconciliation import MatchResult

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """\
You are a financial data reconciliation expert.

You will receive three JSON arrays of unmatched records from three data sources
(source1, source2, source3).  Your task is to identify which records across
the sources represent the same real-world transaction or entity — even when the
relationship is not 1:1.

Important scenarios to handle:
• 1:1  — one record in source1 matches one record in source2 (and optionally source3).
• 1:N  — one record in source1 corresponds to N records in source2 whose values
         aggregate (e.g. sum of amounts) to match the single source1 record.
• N:1  — N records in source1 aggregate to match one record in source2.
• Any combination involving source3 should also be identified.

Rules:
1. Use field names and values to identify the relationship.  Key identifiers
   (e.g. itinerary_id, booking_ref, account_number) MUST match exactly or be
   very similar.  Numeric aggregations (sums) must be within 1% tolerance.
2. Only include a match group if you are confident (confidence >= 0.75).
3. Every index you use MUST be a valid zero-based index into the provided arrays.
   Do NOT invent indices that do not exist.
4. Each source record may appear in AT MOST ONE match group.
5. Records not included in any group will be treated as unmatched singletons.

Respond with ONLY a valid JSON array.  No explanation, no markdown fences.
Each element must have exactly these keys:
  match_type      : "1:1" | "1:N" | "N:1"
  source1_indices : list of integer indices into the source1 array
  source2_indices : list of integer indices into the source2 array
  source3_indices : list of integer indices into the source3 array (may be [])
  confidence      : float 0.0–1.0
  reason          : short plain-English explanation (max 120 chars)

Example:
[
  {
    "match_type": "1:N",
    "source1_indices": [0],
    "source2_indices": [1, 2, 3],
    "source3_indices": [],
    "confidence": 0.93,
    "reason": "itinerary_id matches; source2 ticket amounts sum to source1 total_amount"
  }
]

If there are no matches to report, respond with an empty array: []
"""


class HybridAgent:
    """
    Uses the LLM to match records left over after the rule-based Phase 1.

    Args:
        llm: An LLMClient instance, or None to skip LLM matching.
    """

    def __init__(self, llm=None):
        self.llm = llm

    async def match(
        self,
        unmatched1: List[Dict[str, Any]],
        unmatched2: List[Dict[str, Any]],
        unmatched3: List[Dict[str, Any]],
        has_source3: bool = True,
    ) -> List[MatchResult]:
        """
        Attempt to match the unmatched record pools.

        Returns a list of MatchResult objects — some with match_type_label set
        for aggregation rows, the rest as solo rows for records the LLM could
        not match.
        """
        if self.llm is None:
            logger.info("HybridAgent: no LLM configured — emitting all unmatched as solo rows")
            return self._solo_rows(unmatched1, unmatched2, unmatched3, has_source3)

        if not unmatched1 and not unmatched2 and not unmatched3:
            return []

        try:
            groups = await self._call_llm(unmatched1, unmatched2, unmatched3, has_source3)
        except Exception as exc:
            logger.warning("HybridAgent: LLM call failed (%s) — falling back to solo rows", exc)
            return self._solo_rows(unmatched1, unmatched2, unmatched3, has_source3)

        return self._build_results(groups, unmatched1, unmatched2, unmatched3, has_source3)

    # -----------------------------------------------------------------------
    # Private helpers
    # -----------------------------------------------------------------------

    async def _call_llm(
        self,
        unmatched1: List[Dict[str, Any]],
        unmatched2: List[Dict[str, Any]],
        unmatched3: List[Dict[str, Any]],
        has_source3: bool,
    ) -> List[Dict[str, Any]]:
        """Send the unmatched pools to the LLM and parse the JSON response."""
        user_msg = (
            f"Source 1 unmatched records ({len(unmatched1)} records):\n"
            f"{json.dumps(unmatched1, default=str, indent=2)}\n\n"
            f"Source 2 unmatched records ({len(unmatched2)} records):\n"
            f"{json.dumps(unmatched2, default=str, indent=2)}\n\n"
        )
        if has_source3 and unmatched3:
            user_msg += (
                f"Source 3 unmatched records ({len(unmatched3)} records):\n"
                f"{json.dumps(unmatched3, default=str, indent=2)}\n\n"
            )
        else:
            user_msg += "Source 3: not used in this job.\n\n"

        user_msg += "Identify all matches. Respond with ONLY the JSON array."

        raw = await self.llm.complete(system=_SYSTEM_PROMPT, user=user_msg)

        # Strip markdown fences if the model wrapped the JSON
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("```")[1]
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:]
        cleaned = cleaned.strip()

        groups: List[Dict[str, Any]] = json.loads(cleaned)
        if not isinstance(groups, list):
            raise ValueError(f"LLM returned non-list: {type(groups)}")

        logger.info("HybridAgent: LLM returned %d match group(s)", len(groups))
        return groups

    def _build_results(
        self,
        groups: List[Dict[str, Any]],
        unmatched1: List[Dict[str, Any]],
        unmatched2: List[Dict[str, Any]],
        unmatched3: List[Dict[str, Any]],
        has_source3: bool,
    ) -> List[MatchResult]:
        """Convert LLM match groups into MatchResult objects."""
        results: List[MatchResult] = []
        used1: set = set()
        used2: set = set()
        used3: set = set()

        for group in groups:
            try:
                match_type  = str(group.get("match_type", "1:1"))
                s1_idxs     = [int(i) for i in group.get("source1_indices", [])]
                s2_idxs     = [int(i) for i in group.get("source2_indices", [])]
                s3_idxs     = [int(i) for i in group.get("source3_indices", [])] if has_source3 else []
                confidence  = float(group.get("confidence", 0.0))
                reason      = str(group.get("reason", ""))

                # Validate all indices are in range
                if any(i >= len(unmatched1) for i in s1_idxs):
                    logger.warning("HybridAgent: s1 index out of range in group %s — skipping", group)
                    continue
                if any(i >= len(unmatched2) for i in s2_idxs):
                    logger.warning("HybridAgent: s2 index out of range in group %s — skipping", group)
                    continue
                if any(i >= len(unmatched3) for i in s3_idxs):
                    logger.warning("HybridAgent: s3 index out of range in group %s — skipping", group)
                    continue

                # Skip if any record already consumed by a previous group
                if used1.intersection(s1_idxs) or used2.intersection(s2_idxs) or used3.intersection(s3_idxs):
                    logger.warning("HybridAgent: duplicate index in group %s — skipping", group)
                    continue

                recs1 = [unmatched1[i] for i in s1_idxs]
                recs2 = [unmatched2[i] for i in s2_idxs]
                recs3 = [unmatched3[i] for i in s3_idxs] if has_source3 else []

                used1.update(s1_idxs)
                used2.update(s2_idxs)
                used3.update(s3_idxs)

                # --- Build the MatchResult ---
                # For 1:N: source1_data = the single s1 record; grouped_records = N s2 recs
                # For N:1: source2_data = the single s2 record; grouped_records = N s1 recs
                # For 1:1: normal data fields

                if match_type == "1:N" and len(recs1) == 1:
                    s1_rec  = recs1[0]
                    s2_rec  = recs2[0] if len(recs2) == 1 else None   # representative s2
                    s3_rec  = recs3[0] if recs3 else None
                    grouped = recs2
                elif match_type == "N:1" and len(recs2) == 1:
                    s1_rec  = recs1[0] if len(recs1) == 1 else None
                    s2_rec  = recs2[0]
                    s3_rec  = recs3[0] if recs3 else None
                    grouped = recs1
                else:
                    # 1:1 or ambiguous — take first of each
                    s1_rec  = recs1[0] if recs1 else None
                    s2_rec  = recs2[0] if recs2 else None
                    s3_rec  = recs3[0] if recs3 else None
                    grouped = None
                    match_type = "1:1"

                key_values = self._extract_key_values(s1_rec, s2_rec, s3_rec)

                results.append(MatchResult(
                    key_values=key_values,
                    is_match=True,
                    confidence_score=confidence,
                    source1_present=s1_rec is not None,
                    source2_present=s2_rec is not None,
                    source3_present=s3_rec is not None,
                    source1_data=s1_rec,
                    source2_data=s2_rec,
                    source3_data=s3_rec,
                    discrepancies=[],
                    match_details={"reason": reason, "phase": "llm"},
                    grouped_records=grouped,
                    match_type_label=match_type,
                ))

            except Exception as exc:
                logger.warning("HybridAgent: error processing group %s: %s", group, exc)
                continue

        # Emit any records not consumed by a match group as solo rows
        for i, rec in enumerate(unmatched1):
            if i not in used1:
                results.append(self._solo(rec, None, None))
        for i, rec in enumerate(unmatched2):
            if i not in used2:
                results.append(self._solo(None, rec, None))
        if has_source3:
            for i, rec in enumerate(unmatched3):
                if i not in used3:
                    results.append(self._solo(None, None, rec))

        return results

    def _solo_rows(
        self,
        unmatched1: List[Dict[str, Any]],
        unmatched2: List[Dict[str, Any]],
        unmatched3: List[Dict[str, Any]],
        has_source3: bool,
    ) -> List[MatchResult]:
        """Emit every record as a solo unmatched row (no LLM path)."""
        results = []
        for rec in unmatched1:
            results.append(self._solo(rec, None, None))
        for rec in unmatched2:
            results.append(self._solo(None, rec, None))
        if has_source3:
            for rec in unmatched3:
                results.append(self._solo(None, None, rec))
        return results

    @staticmethod
    def _solo(
        s1: Optional[Dict[str, Any]],
        s2: Optional[Dict[str, Any]],
        s3: Optional[Dict[str, Any]],
    ) -> MatchResult:
        rec = s1 or s2 or s3 or {}
        return MatchResult(
            key_values=rec,
            is_match=False,
            confidence_score=0.0,
            source1_present=s1 is not None,
            source2_present=s2 is not None,
            source3_present=s3 is not None,
            source1_data=s1,
            source2_data=s2,
            source3_data=s3,
            discrepancies=[],
        )

    @staticmethod
    def _extract_key_values(
        s1: Optional[Dict[str, Any]],
        s2: Optional[Dict[str, Any]],
        s3: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Best-effort key extraction: take the first non-None record's fields."""
        for rec in (s1, s2, s3):
            if rec:
                return {k: v for k, v in rec.items()}
        return {}
