"""
Matching Agent — converts config into field mappings and creates the matching engine.
"""
from src.core.client_config_loader import ClientConfiguration
from src.core.matching_engine import MatchingEngine
from src.models.reconciliation import FieldMapping, MatchType


class MatchingAgent:
    """
    Responsible for translating client configuration into deterministic
    matching components.

    Args:
        llm: Optional LLMClient passed to the MatchingEngine for semantic matching.
    """

    def __init__(self, llm=None):
        self.llm = llm

    def build_field_mappings(self, client_config: ClientConfiguration) -> list[FieldMapping]:
        field_mappings: list[FieldMapping] = []

        for key in client_config.matching_keys:
            field_mappings.append(
                FieldMapping(
                    field_group=key.field_group,
                    source1_field=key.source1_field,
                    source2_field=key.source2_field,
                    source3_field=key.source3_field,
                    match_type=MatchType(key.match_type),
                    tolerance=key.tolerance,
                    similarity_threshold=key.similarity_threshold,
                    is_key=True,
                    key_priority=1 if key.is_primary else 2,
                    composite_key_fields=key.composite_key_fields,
                )
            )

        for field in client_config.comparison_fields:
            field_mappings.append(
                FieldMapping(
                    field_group=field.field_group,
                    source1_field=field.source1_field,
                    source2_field=field.source2_field,
                    source3_field=field.source3_field,
                    match_type=MatchType(field.match_type),
                    tolerance=field.tolerance,
                    similarity_threshold=field.similarity_threshold,
                )
            )

        return field_mappings

    def build_engine(self, client_config: ClientConfiguration) -> tuple[MatchingEngine, list[FieldMapping]]:
        field_mappings = self.build_field_mappings(client_config)
        engine = MatchingEngine(
            field_mappings,
            strategy_mode=client_config.matching_strategy.strategy_mode,
            llm=self.llm,
        )
        return engine, field_mappings
