"""
Data models for reconciliation operations
"""
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field
from uuid import UUID, uuid4


class SourceType(str, Enum):
    """Data source types"""
    DATABASE = "database"
    API = "api"
    FILE = "file"
    CLOUD_STORAGE = "cloud_storage"
    STREAM = "stream"


class MatchType(str, Enum):
    """Field matching types"""
    EXACT = "exact"
    FUZZY = "fuzzy"
    NUMERIC = "numeric"
    DATE = "date"
    CATEGORICAL = "categorical"
    SEMANTIC = "semantic"


class DiscrepancyType(str, Enum):
    """
    Types of discrepancies.
    Supports generic/dynamic discrepancy classification across arbitrary
    data sources configured in client YAML files.
    """
    MISSING_RECORD = "missing_record"
    MISSING_IN_SOURCE = "missing_in_source"
    VALUE_MISMATCH = "value_mismatch"
    DUPLICATE = "duplicate"
    SCHEMA_INCONSISTENCY = "schema_inconsistency"
    BUSINESS_RULE_VIOLATION = "business_rule_violation"

    # Backward-compatible aliases for legacy setups
    MISSING_IN_SOURCE1 = "missing_in_source1"
    MISSING_IN_SOURCE2 = "missing_in_source2"
    MISSING_IN_SOURCE3 = "missing_in_source3"

    @classmethod
    def missing_for_source(cls, source_name: str) -> str:
        """
        Dynamically create a discrepancy type identifier for any source name from YAML.
        e.g. 'Core Banking' -> 'missing_in_core_banking'
             'Payment Gateway' -> 'missing_in_payment_gateway'
             'source1' -> 'missing_in_source1'
        """
        clean_name = source_name.strip().lower().replace(" ", "_").replace("-", "_")
        return f"missing_in_{clean_name}"


class Severity(str, Enum):
    """Discrepancy severity levels"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ReconciliationStatus(str, Enum):
    """Reconciliation job status"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ResolutionStatus(str, Enum):
    """Discrepancy resolution status"""
    UNRESOLVED = "unresolved"
    AUTO_RESOLVED = "auto_resolved"
    MANUALLY_RESOLVED = "manually_resolved"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"


# Request/Response Models

class DataSourceConfig(BaseModel):
    """Configuration for a data source"""
    name: str
    type: SourceType
    enabled: bool = True
    connection: Dict[str, Any]
    key_fields: List[str]
    compare_fields: List[Dict[str, Any]]
    validation: Optional[List[Dict[str, Any]]] = None


class FieldMapping(BaseModel):
    """Field mapping between sources"""
    field_group: str
    source1_field: str
    source2_field: str
    source3_field: Optional[str] = None
    match_type: MatchType
    tolerance: Optional[float] = None
    similarity_threshold: Optional[float] = None
    is_key: bool = False
    key_priority: int = 0
    # composite key: list of (source1_field, source2_field, source3_field) tuples
    # that together form a single compound lookup key at priority level 3
    composite_key_fields: Optional[List[Dict[str, Optional[str]]]] = None


class ReconciliationRule(BaseModel):
    """Reconciliation rule definition"""
    name: str
    description: str
    type: str
    enabled: bool = True
    condition: str
    severity: Severity
    category: str
    auto_resolve: bool = False
    resolution_logic: Optional[str] = None
    notification_required: bool = False


class ReconciliationJobCreate(BaseModel):
    """Create reconciliation job request"""
    name: str
    description: Optional[str] = None
    source1_config: DataSourceConfig
    source2_config: DataSourceConfig
    source3_config: DataSourceConfig
    field_mappings: List[FieldMapping]
    rules: List[ReconciliationRule]
    execution_mode: str = "incremental"  # full or incremental
    lookback_days: Optional[int] = 7
    batch_size: int = 10000
    scheduled: bool = False
    schedule_cron: Optional[str] = None


class ReconciliationJob(BaseModel):
    """Reconciliation job"""
    id: UUID = Field(default_factory=uuid4)
    name: str
    description: Optional[str] = None
    status: ReconciliationStatus = ReconciliationStatus.PENDING
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_by: str
    
    # Configuration
    source1_config: DataSourceConfig
    source2_config: DataSourceConfig
    source3_config: DataSourceConfig
    field_mappings: List[FieldMapping]
    rules: List[ReconciliationRule]
    
    # Execution details
    execution_mode: str
    lookback_days: Optional[int] = None
    batch_size: int
    
    # Results
    total_records_source1: int = 0
    total_records_source2: int = 0
    total_records_source3: int = 0
    matched_records: int = 0
    discrepancies_found: int = 0
    auto_resolved: int = 0
    pending_resolution: int = 0
    
    # Metrics
    match_rate: float = 0.0
    processing_time_seconds: Optional[float] = None
    error_message: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "name": "Daily Transaction Reconciliation",
                "status": "completed",
                "matched_records": 9500,
                "discrepancies_found": 500,
                "match_rate": 0.95
            }
        }


class Discrepancy(BaseModel):
    """Discrepancy record"""
    id: UUID = Field(default_factory=uuid4)
    reconciliation_job_id: UUID
    
    # Discrepancy details (supports DiscrepancyType enum or dynamic missing_in_<source> strings)
    type: Union[DiscrepancyType, str]
    severity: Severity
    category: str
    description: str
    source_name: Optional[str] = None
    
    # Record identifiers
    key_values: Dict[str, Any]
    
    # Source data
    source1_data: Optional[Dict[str, Any]] = None
    source2_data: Optional[Dict[str, Any]] = None
    source3_data: Optional[Dict[str, Any]] = None
    
    # Mismatched fields
    mismatched_fields: List[Dict[str, Any]] = []
    
    # Resolution
    resolution_status: ResolutionStatus = ResolutionStatus.UNRESOLVED
    resolution_action: Optional[str] = None
    resolution_data: Optional[Dict[str, Any]] = None
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    
    # Metadata
    detected_at: datetime = Field(default_factory=datetime.utcnow)
    rule_triggered: Optional[str] = None
    confidence_score: Optional[float] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "type": "value_mismatch",
                "severity": "high",
                "description": "Amount mismatch between sources",
                "key_values": {"transaction_id": "TXN123"},
                "mismatched_fields": [
                    {
                        "field": "amount",
                        "source1_value": 100.00,
                        "source2_value": 100.50,
                        "difference": 0.50
                    }
                ]
            }
        }


class DiscrepancyResolution(BaseModel):
    """Discrepancy resolution request"""
    discrepancy_id: UUID
    resolution_action: str
    resolution_data: Optional[Dict[str, Any]] = None
    comments: Optional[str] = None
    resolved_by: str


class ReconciliationReport(BaseModel):
    """Reconciliation report"""
    job_id: UUID
    job_name: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Summary statistics
    total_records: int
    matched_records: int
    discrepancies: int
    match_rate: float
    
    # Discrepancy breakdown
    discrepancies_by_type: Dict[str, int]
    discrepancies_by_severity: Dict[str, int]
    
    # Resolution statistics
    auto_resolved: int
    manually_resolved: int
    pending_resolution: int
    
    # Performance metrics
    processing_time_seconds: float
    records_per_second: float
    
    # Top issues
    top_discrepancies: List[Discrepancy]


class MatchResult(BaseModel):
    """Result of matching records across sources"""
    key_values: Dict[str, Any]
    is_match: bool
    confidence_score: float
    
    source1_present: bool
    source2_present: bool
    source3_present: Optional[bool] = None
    
    source1_data: Optional[Dict[str, Any]] = None
    source2_data: Optional[Dict[str, Any]] = None
    source3_data: Optional[Dict[str, Any]] = None
    
    discrepancies: List[Dict[str, Any]] = []
    match_details: Dict[str, Any] = {}

    # Hybrid / LLM aggregation fields
    # For 1:N or N:1 matches, grouped_records holds the list of raw dicts for the
    # "many" side so _build_output_rows can comma-join their field values.
    grouped_records: Optional[List[Dict[str, Any]]] = None
    # "1:1" | "1:N" | "N:1" — set by HybridAgent; None for all rule-based rows
    match_type_label: Optional[str] = None


class ReconciliationMetrics(BaseModel):
    """Real-time reconciliation metrics"""
    job_id: UUID
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    records_processed: int
    records_matched: int
    discrepancies_found: int
    
    current_batch: int
    total_batches: int
    progress_percentage: float
    
    estimated_time_remaining_seconds: Optional[float] = None
    records_per_second: float


class AIAgentSuggestion(BaseModel):
    """AI agent suggestion for field mapping or resolution"""
    suggestion_type: str  # mapping, resolution, rule
    confidence: float
    reasoning: str
    suggested_action: Dict[str, Any]
    alternative_actions: List[Dict[str, Any]] = []

# Made with Bob
