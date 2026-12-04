"""
Client-specific configuration loader
Loads and validates client YAML configurations for matching keys and field mappings
"""
import yaml
from pathlib import Path
from typing import Dict, List, Any, Optional
from pydantic import BaseModel, Field, validator
import logging

from src.models.reconciliation import FieldMapping, MatchType, ReconciliationRule, Severity

logger = logging.getLogger(__name__)


class ClientInfo(BaseModel):
    """Client metadata"""
    name: str
    id: str
    description: str
    version: str = "1.0.0"


class MatchingKeyConfig(BaseModel):
    """Configuration for a matching key"""
    field_group: str
    source1_field: str
    source2_field: str
    source3_field: Optional[str] = None
    match_type: str
    is_primary: bool = False
    similarity_threshold: Optional[float] = None
    tolerance: Optional[float] = None
    description: Optional[str] = None
    # composite key: list of field triplets that together form a compound key
    # used as the 3rd-level fallback when primary and secondary keys both fail
    # Example:
    #   composite_key_fields:
    #     - {source1_field: transaction_id, source2_field: txn_id, source3_field: trans_id}
    #     - {source1_field: account_number, source2_field: acct_num, source3_field: account_ref}
    composite_key_fields: Optional[List[Dict[str, Optional[str]]]] = None
    
    @validator('match_type')
    def validate_match_type(cls, v):
        valid_types = [mt.value for mt in MatchType]
        if v not in valid_types:
            raise ValueError(f"Invalid match_type: {v}. Must be one of {valid_types}")
        return v


class ComparisonFieldConfig(BaseModel):
    """Configuration for a comparison field"""
    field_group: str
    source1_field: str
    source2_field: str
    source3_field: Optional[str] = None
    match_type: str
    tolerance: Optional[float] = None
    similarity_threshold: Optional[float] = None
    description: Optional[str] = None
    severity: str = "medium"
    
    @validator('match_type')
    def validate_match_type(cls, v):
        valid_types = [mt.value for mt in MatchType]
        if v not in valid_types:
            raise ValueError(f"Invalid match_type: {v}. Must be one of {valid_types}")
        return v
    
    @validator('severity')
    def validate_severity(cls, v):
        valid_severities = [s.value for s in Severity]
        if v not in valid_severities:
            raise ValueError(f"Invalid severity: {v}. Must be one of {valid_severities}")
        return v


class MatchingStrategyConfig(BaseModel):
    """Matching strategy configuration"""
    strategy_mode: str = "hierarchical"  # hierarchical, composite, weighted, fuzzy
    min_confidence_score: float = 0.85
    allow_partial_matches: bool = False
    fuzzy_matching: Optional[Dict[str, Any]] = None
    # When True the SchemaDiscoveryAgent will use the LLM to infer matching_keys,
    # comparison_fields, match types and tolerances from the source data headers
    # and sample rows. matching_keys and comparison_fields may be empty in the YAML.
    auto_discover: bool = False

    @validator('strategy_mode')
    def validate_strategy_mode(cls, v):
        valid_modes = ["hierarchical", "composite", "weighted", "fuzzy", "hybrid", "llm"]
        if v not in valid_modes:
            raise ValueError(f"Invalid strategy_mode: {v}. Must be one of {valid_modes}")
        return v
    
    @validator('min_confidence_score')
    def validate_confidence_score(cls, v):
        if not 0.0 <= v <= 1.0:
            raise ValueError("min_confidence_score must be between 0.0 and 1.0")
        return v


class BusinessRuleConfig(BaseModel):
    """Business rule configuration"""
    name: str
    description: str
    type: str
    enabled: bool = True
    condition: str
    severity: str
    category: str
    auto_resolve: bool = False
    resolution_logic: Optional[str] = None
    notification_required: bool = False


class DataSourceConfig(BaseModel):
    """Data source configuration"""
    name: str
    type: str
    file_path: Optional[str] = None
    enabled: bool = True
    priority: int = 1


class ExecutionConfig(BaseModel):
    """Execution configuration"""
    batch_size: int = 10000
    max_workers: int = 4
    timeout_minutes: int = 120
    retry_on_failure: bool = True
    max_retries: int = 3


class ClientConfiguration(BaseModel):
    """Complete client configuration"""
    client: ClientInfo
    # Both lists are optional when auto_discover=True — the SchemaDiscoveryAgent
    # will populate them at runtime before the reconciliation pipeline runs.
    matching_keys: List[MatchingKeyConfig] = []
    comparison_fields: List[ComparisonFieldConfig] = []
    matching_strategy: MatchingStrategyConfig
    business_rules: List[BusinessRuleConfig] = []
    data_sources: Dict[str, DataSourceConfig] = {}
    execution: ExecutionConfig = Field(default_factory=ExecutionConfig)
    notifications: Optional[Dict[str, Any]] = None


class ClientConfigLoader:
    """
    Loads and manages client-specific configurations
    """
    
    def __init__(self, config_dir: str = "./config"):
        self.config_dir = Path(config_dir)
        self._configs_cache: Dict[str, ClientConfiguration] = {}
    
    def load_config(self, client_id: str) -> ClientConfiguration:
        """
        Load configuration for a specific client
        
        Args:
            client_id: Client identifier or config filename (without .yaml)
            
        Returns:
            ClientConfiguration object
            
        Raises:
            FileNotFoundError: If config file doesn't exist
            ValueError: If config is invalid
        """
        # Check cache first
        if client_id in self._configs_cache:
            logger.info(f"Loading config for {client_id} from cache")
            return self._configs_cache[client_id]
        
        # Try different filename patterns
        possible_files = [
            self.config_dir / f"{client_id}.yaml",
            self.config_dir / f"client_{client_id}.yaml",
            self.config_dir / f"{client_id}.yml",
        ]
        
        config_file = None
        for file_path in possible_files:
            if file_path.exists():
                config_file = file_path
                break
        
        if not config_file:
            raise FileNotFoundError(
                f"Configuration file not found for client '{client_id}'. "
                f"Searched in: {[str(f) for f in possible_files]}"
            )
        
        logger.info(f"Loading configuration from {config_file}")
        
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config_data = yaml.safe_load(f)
            
            # Validate and parse configuration
            config = ClientConfiguration(**config_data)
            
            # Cache the configuration
            self._configs_cache[client_id] = config
            
            logger.info(
                f"Successfully loaded configuration for client '{config.client.name}' "
                f"(ID: {config.client.id})"
            )
            
            return config
            
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML in config file {config_file}: {e}")
        except Exception as e:
            raise ValueError(f"Error loading config file {config_file}: {e}")
    
    def load_config_from_path(self, config_path: str) -> ClientConfiguration:
        """
        Load configuration from a specific file path
        
        Args:
            config_path: Full path to configuration file
            
        Returns:
            ClientConfiguration object
        """
        config_file = Path(config_path)
        
        if not config_file.exists():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
        logger.info(f"Loading configuration from {config_file}")
        
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config_data = yaml.safe_load(f)
            
            config = ClientConfiguration(**config_data)
            
            # Cache using client ID
            self._configs_cache[config.client.id] = config
            
            return config
            
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML in config file {config_file}: {e}")
        except Exception as e:
            raise ValueError(f"Error loading config file {config_file}: {e}")
    
    def list_available_configs(self) -> List[Dict[str, str]]:
        """
        List all available client configurations
        
        Returns:
            List of dictionaries with client info
        """
        configs = []
        
        for config_file in self.config_dir.glob("*.yaml"):
            try:
                with open(config_file, 'r') as f:
                    config_data = yaml.safe_load(f)
                
                if 'client' in config_data:
                    configs.append({
                        'id': config_data['client'].get('id', 'unknown'),
                        'name': config_data['client'].get('name', 'Unknown'),
                        'description': config_data['client'].get('description', ''),
                        'file': str(config_file.name)
                    })
            except Exception as e:
                logger.warning(f"Could not read config file {config_file}: {e}")
        
        return configs
    
    def convert_to_field_mappings(
        self, 
        config: ClientConfiguration
    ) -> List[FieldMapping]:
        """
        Convert client configuration to FieldMapping objects
        
        Args:
            config: ClientConfiguration object
            
        Returns:
            List of FieldMapping objects for use with MatchingEngine
        """
        field_mappings = []
        
        # Add matching keys
        for key_config in config.matching_keys:
            field_mappings.append(FieldMapping(
                field_group=key_config.field_group,
                source1_field=key_config.source1_field,
                source2_field=key_config.source2_field,
                source3_field=key_config.source3_field,
                match_type=MatchType(key_config.match_type),
                tolerance=key_config.tolerance,
                similarity_threshold=key_config.similarity_threshold,
                is_key=True
            ))
        
        # Add comparison fields
        for field_config in config.comparison_fields:
            field_mappings.append(FieldMapping(
                field_group=field_config.field_group,
                source1_field=field_config.source1_field,
                source2_field=field_config.source2_field,
                source3_field=field_config.source3_field,
                match_type=MatchType(field_config.match_type),
                tolerance=field_config.tolerance,
                similarity_threshold=field_config.similarity_threshold,
                is_key=False
            ))
        
        return field_mappings
    
    def convert_to_reconciliation_rules(
        self,
        config: ClientConfiguration
    ) -> List[ReconciliationRule]:
        """
        Convert client configuration to ReconciliationRule objects
        
        Args:
            config: ClientConfiguration object
            
        Returns:
            List of ReconciliationRule objects
        """
        rules = []
        
        for rule_config in config.business_rules:
            rules.append(ReconciliationRule(
                name=rule_config.name,
                description=rule_config.description,
                type=rule_config.type,
                enabled=rule_config.enabled,
                condition=rule_config.condition,
                severity=Severity(rule_config.severity),
                category=rule_config.category,
                auto_resolve=rule_config.auto_resolve,
                resolution_logic=rule_config.resolution_logic,
                notification_required=rule_config.notification_required
            ))
        
        return rules
    
    def clear_cache(self):
        """Clear the configuration cache"""
        self._configs_cache.clear()
        logger.info("Configuration cache cleared")
    
    def reload_config(self, client_id: str) -> ClientConfiguration:
        """
        Reload configuration for a client (bypassing cache)
        
        Args:
            client_id: Client identifier
            
        Returns:
            ClientConfiguration object
        """
        if client_id in self._configs_cache:
            del self._configs_cache[client_id]
        
        return self.load_config(client_id)


# Global instance
_config_loader: Optional[ClientConfigLoader] = None


def get_config_loader(config_dir: str = "./config") -> ClientConfigLoader:
    """
    Get or create the global ClientConfigLoader instance
    
    Args:
        config_dir: Directory containing configuration files
        
    Returns:
        ClientConfigLoader instance
    """
    global _config_loader
    
    if _config_loader is None:
        _config_loader = ClientConfigLoader(config_dir)
    
    return _config_loader


# Made with Bob