"""
Config Agent — loads and validates the client YAML configuration.
"""
from pathlib import Path

from src.core.client_config_loader import ClientConfigLoader, ClientConfiguration


class ConfigAgent:
    """
    Responsible for loading and validating client-specific configuration.
    Acts as the single entry point for all config concerns.
    """

    def __init__(self, config_loader: ClientConfigLoader | None = None):
        self.config_loader = config_loader or ClientConfigLoader()

    def run(self, config_path: str | Path) -> ClientConfiguration:
        """
        Load and return the validated client configuration.

        Args:
            config_path: Full path to the client YAML config file.

        Returns:
            ClientConfiguration object.
        """
        config = self.config_loader.load_config_from_path(str(config_path))
        print(f"[ConfigAgent] Loaded config: {config.client.name} (v{config.client.version})")
        print(f"[ConfigAgent] Strategy: {config.matching_strategy.strategy_mode} | "
              f"Min confidence: {config.matching_strategy.min_confidence_score:.0%}")
        print(f"[ConfigAgent] Keys: {len(config.matching_keys)} | "
              f"Comparison fields: {len(config.comparison_fields)}")
        return config
