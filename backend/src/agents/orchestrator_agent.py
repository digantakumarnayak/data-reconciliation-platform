"""
Orchestrator Agent — coordinates config, matching, reporting,
discrepancy analysis, and resolution agents.
"""
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.agents.config_agent import ConfigAgent
from src.agents.discrepancy_agent import DiscrepancyAgent
from src.agents.matching_agent import MatchingAgent
from src.agents.reporting_agent import ReportingAgent
from src.agents.resolution_agent import ResolutionAgent, build_rule_advice_from_config
from src.agents.schema_discovery_agent import SchemaDiscoveryAgent
from src.core.client_config_loader import ClientConfiguration
from src.core.matching_engine import MatchingEngine
from src.models.reconciliation import FieldMapping, MatchResult


class OrchestratorAgent:
    """
    Coordinates the full agentic reconciliation workflow.
    This is the main entry point for the agent-based architecture.

    Args:
        llm: Optional LLMClient. Passed to agents that support LLM-backed
             reasoning. When None, all agents use deterministic fallbacks.
             Required when auto_discover=True in the client config.
    """

    def __init__(
        self,
        llm=None,                                    # LLMClient | None
        project_root: Path | None = None,
        config_agent: ConfigAgent | None = None,
        matching_agent: MatchingAgent | None = None,
        reporting_agent: ReportingAgent | None = None,
        discrepancy_agent: DiscrepancyAgent | None = None,
        resolution_agent: ResolutionAgent | None = None,
    ):
        self.llm = llm
        self.project_root = project_root or Path(".")
        self.config_agent = config_agent or ConfigAgent()
        self.matching_agent = matching_agent or MatchingAgent(llm=llm)
        self.reporting_agent = reporting_agent or ReportingAgent()
        self.discrepancy_agent = discrepancy_agent or DiscrepancyAgent()
        self.resolution_agent = resolution_agent or ResolutionAgent(llm=llm)
        # rule_advice is populated lazily in load_config() once we know the source schema

    # --- Config ---
    def load_config(self, config_path: str | Path) -> ClientConfiguration:
        client_config = self.config_agent.run(config_path)
        # Rebuild rule advice whenever a new config is loaded so recommendations
        # always match the actual column names / match settings of the source files.
        self.resolution_agent._rule_advice = build_rule_advice_from_config(client_config)
        return client_config

    # --- Auto-discovery ---
    async def discover_and_enrich_config(
        self,
        client_config: ClientConfiguration,
        config_path: str | Path,
    ) -> ClientConfiguration:
        """
        Run SchemaDiscoveryAgent to infer matching_keys and comparison_fields
        from the source data files.  Returns the enriched ClientConfiguration.
        Requires self.llm to be set.
        """
        agent = SchemaDiscoveryAgent(llm=self.llm, project_root=self.project_root)
        enriched = await agent.discover(client_config, Path(config_path))
        # Rebuild rule advice now that comparison_fields are known from auto-discovery.
        self.resolution_agent._rule_advice = build_rule_advice_from_config(enriched)
        return enriched

    # --- Matching ---
    def build_matching_components(
        self,
        client_config: ClientConfiguration,
    ) -> tuple[MatchingEngine, list[FieldMapping]]:
        return self.matching_agent.build_engine(client_config)

    # --- Reporting ---
    def report_header(self, client_name: str, count1: int, count2: int, count3: int | None = None) -> None:
        self.reporting_agent.print_header(client_name, count1, count2, count3)

    def report_record(
        self,
        index: int,
        result: MatchResult,
        used_secondary: bool = False,
        used_composite: bool = False,
        composite_is_primary: bool = False,
        used_fuzzy_key: bool = False,
    ) -> None:
        self.reporting_agent.print_record_result(
            index, result, used_secondary, used_composite, composite_is_primary, used_fuzzy_key
        )

    def report_summary(self, results: List[MatchResult]) -> None:
        self.reporting_agent.print_summary(results)

    def export_excel_report(
        self,
        results: List[MatchResult],
        client_config: Any,
        output_dir: Path | str = "output",
        discrepancy_summary: Optional[Dict[str, Any]] = None,
        recommendations: Optional[List[str]] = None,
    ) -> Path:
        return self.reporting_agent.export_excel(
            results,
            client_config,
            output_dir=output_dir,
            discrepancy_summary=discrepancy_summary,
            recommendations=recommendations,
        )

    # --- Discrepancy Analysis ---
    def analyze_discrepancies(
        self,
        results: List[MatchResult],
        source_names: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        summary = self.discrepancy_agent.summarize_results(results, source_names=source_names)
        return summary

    # --- Resolution Recommendations ---
    async def recommend_resolutions(self, summary: Dict[str, Any]) -> List[str]:
        return await self.resolution_agent.print_recommendations(summary)
