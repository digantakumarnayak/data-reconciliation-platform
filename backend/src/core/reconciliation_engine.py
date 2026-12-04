"""
Core three-way reconciliation engine
"""
from typing import Any, Dict, List, Optional, Tuple, Union
from datetime import datetime
import logging
from uuid import UUID
import asyncio

from src.models.reconciliation import (
    ReconciliationJob,
    Discrepancy,
    DiscrepancyType,
    MatchResult,
    FieldMapping,
    ReconciliationRule,
    Severity,
    ResolutionStatus
)
from src.adapters.base_adapter import BaseDataAdapter
from src.core.matching_engine import MatchingEngine
from src.core.rule_engine import RuleEngine

logger = logging.getLogger(__name__)


class ReconciliationEngine:
    """
    Core engine for performing three-way data reconciliation
    """
    
    def __init__(
        self,
        source1_adapter: BaseDataAdapter,
        source2_adapter: BaseDataAdapter,
        source3_adapter: BaseDataAdapter,
        field_mappings: List[FieldMapping],
        rules: List[ReconciliationRule]
    ):
        self.source1_adapter = source1_adapter
        self.source2_adapter = source2_adapter
        self.source3_adapter = source3_adapter
        self.field_mappings = field_mappings
        self.rules = rules
        
        # Initialize sub-engines
        self.matching_engine = MatchingEngine(field_mappings)
        self.rule_engine = RuleEngine(rules)
        
        # Statistics
        self.stats = {
            "total_records_source1": 0,
            "total_records_source2": 0,
            "total_records_source3": 0,
            "matched_records": 0,
            "discrepancies_found": 0,
            "processing_time": 0.0
        }
    
    async def reconcile(
        self,
        job: ReconciliationJob,
        batch_size: int = 1000,
        filters: Optional[Dict[str, Any]] = None
    ) -> Tuple[List[MatchResult], List[Discrepancy]]:
        """
        Perform three-way reconciliation
        
        Args:
            job: Reconciliation job configuration
            batch_size: Number of records to process per batch
            filters: Optional filters to apply to data sources
            
        Returns:
            Tuple of (match_results, discrepancies)
        """
        start_time = datetime.utcnow()
        logger.info(f"Starting reconciliation job: {job.name}")
        
        try:
            # Connect to all sources
            await self._connect_sources()
            
            # Build key index from all sources
            logger.info("Building key index from all sources...")
            key_index = await self._build_key_index(filters)
            
            # Process records in batches
            logger.info(f"Processing {len(key_index)} unique keys...")
            match_results = []
            discrepancies = []
            
            keys_list = list(key_index.keys())
            total_batches = (len(keys_list) + batch_size - 1) // batch_size
            
            for batch_num in range(total_batches):
                start_idx = batch_num * batch_size
                end_idx = min(start_idx + batch_size, len(keys_list))
                batch_keys = keys_list[start_idx:end_idx]
                
                logger.info(f"Processing batch {batch_num + 1}/{total_batches}")
                
                batch_results, batch_discrepancies = await self._process_batch(
                    batch_keys,
                    key_index,
                    job.id
                )
                
                match_results.extend(batch_results)
                discrepancies.extend(batch_discrepancies)
            
            # Update statistics
            self.stats["matched_records"] = sum(
                1 for r in match_results if r.is_match
            )
            self.stats["discrepancies_found"] = len(discrepancies)
            
            end_time = datetime.utcnow()
            self.stats["processing_time"] = (end_time - start_time).total_seconds()
            
            logger.info(
                f"Reconciliation complete. Matched: {self.stats['matched_records']}, "
                f"Discrepancies: {self.stats['discrepancies_found']}, "
                f"Time: {self.stats['processing_time']:.2f}s"
            )
            
            return match_results, discrepancies
            
        except Exception as e:
            logger.error(f"Error during reconciliation: {e}", exc_info=True)
            raise
        finally:
            await self._disconnect_sources()
    
    async def _connect_sources(self) -> None:
        """Connect to all data sources"""
        await asyncio.gather(
            self.source1_adapter.connect(),
            self.source2_adapter.connect(),
            self.source3_adapter.connect()
        )
    
    async def _disconnect_sources(self) -> None:
        """Disconnect from all data sources"""
        await asyncio.gather(
            self.source1_adapter.disconnect(),
            self.source2_adapter.disconnect(),
            self.source3_adapter.disconnect()
        )
    
    async def _build_key_index(
        self,
        filters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Dict[str, Any]]:
        """
        Build an index of all unique keys across all sources
        
        Returns:
            Dictionary mapping key tuples to source data
        """
        key_index = {}
        
        # Fetch data from all sources concurrently
        source1_data, source2_data, source3_data = await asyncio.gather(
            self._fetch_all_data(self.source1_adapter, filters),
            self._fetch_all_data(self.source2_adapter, filters),
            self._fetch_all_data(self.source3_adapter, filters)
        )
        
        self.stats["total_records_source1"] = len(source1_data)
        self.stats["total_records_source2"] = len(source2_data)
        self.stats["total_records_source3"] = len(source3_data)
        
        # Index source 1 data
        for record in source1_data:
            key = self._extract_key(record, "source1")
            if key not in key_index:
                key_index[key] = {}
            key_index[key]["source1"] = record
        
        # Index source 2 data
        for record in source2_data:
            key = self._extract_key(record, "source2")
            if key not in key_index:
                key_index[key] = {}
            key_index[key]["source2"] = record
        
        # Index source 3 data
        for record in source3_data:
            key = self._extract_key(record, "source3")
            if key not in key_index:
                key_index[key] = {}
            key_index[key]["source3"] = record
        
        return key_index
    
    async def _fetch_all_data(
        self,
        adapter: BaseDataAdapter,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Fetch all data from a source"""
        all_data = []
        
        async for batch in adapter.fetch_data_stream(filters=filters):
            all_data.extend(batch)
        
        return all_data
    
    def _extract_key(self, record: Dict[str, Any], source: str) -> str:
        """
        Extract key values from a record based on field mappings
        
        Args:
            record: Data record
            source: Source identifier (source1, source2, source3)
            
        Returns:
            String representation of key values
        """
        key_values = []
        
        for mapping in self.field_mappings:
            if not mapping.is_key:
                continue
            
            field_name = getattr(mapping, f"{source}_field")
            value = record.get(field_name)
            
            # Normalize key value
            if value is not None:
                key_values.append(str(value))
            else:
                key_values.append("NULL")
        
        return "|".join(key_values)
    
    async def _process_batch(
        self,
        keys: List[str],
        key_index: Dict[str, Dict[str, Any]],
        job_id: UUID
    ) -> Tuple[List[MatchResult], List[Discrepancy]]:
        """
        Process a batch of keys
        
        Returns:
            Tuple of (match_results, discrepancies)
        """
        match_results = []
        discrepancies = []
        
        for key in keys:
            source_data = key_index[key]
            
            # Get records from each source
            source1_record = source_data.get("source1")
            source2_record = source_data.get("source2")
            source3_record = source_data.get("source3")
            
            # Perform matching
            match_result = await self.matching_engine.match_records(
                source1_record,
                source2_record,
                source3_record
            )
            
            match_results.append(match_result)
            
            # Check for discrepancies
            if not match_result.is_match or match_result.discrepancies:
                batch_discrepancies = await self._identify_discrepancies(
                    match_result,
                    job_id
                )
                discrepancies.extend(batch_discrepancies)
        
        return match_results, discrepancies
    
    async def _identify_discrepancies(
        self,
        match_result: MatchResult,
        job_id: UUID
    ) -> List[Discrepancy]:
        """
        Identify and classify discrepancies from match result
        
        Returns:
            List of discrepancy records
        """
        discrepancies = []
        s1_name = getattr(self.source1_config, "name", "source1")
        s2_name = getattr(self.source2_config, "name", "source2")
        s3_name = getattr(self.source3_config, "name", "source3") if hasattr(self, "source3_config") and self.source3_config else "source3"

        # Check for missing records dynamically based on configured source names
        if not match_result.source1_present:
            discrepancies.append(
                self._create_discrepancy(
                    job_id,
                    DiscrepancyType.missing_for_source(s1_name),
                    match_result,
                    f"Record missing in {s1_name}",
                    source_name=s1_name,
                )
            )

        if not match_result.source2_present:
            discrepancies.append(
                self._create_discrepancy(
                    job_id,
                    DiscrepancyType.missing_for_source(s2_name),
                    match_result,
                    f"Record missing in {s2_name}",
                    source_name=s2_name,
                )
            )

        if match_result.source3_present is False:
            discrepancies.append(
                self._create_discrepancy(
                    job_id,
                    DiscrepancyType.missing_for_source(s3_name),
                    match_result,
                    f"Record missing in {s3_name}",
                    source_name=s3_name,
                )
            )
        
        # Check for value mismatches
        for field_discrepancy in match_result.discrepancies:
            discrepancies.append(
                self._create_discrepancy(
                    job_id,
                    DiscrepancyType.VALUE_MISMATCH,
                    match_result,
                    f"Value mismatch in field: {field_discrepancy.get('field')}",
                    mismatched_fields=[field_discrepancy]
                )
            )
        
        # Apply business rules
        for discrepancy in discrepancies:
            rule_result = await self.rule_engine.evaluate(
                discrepancy,
                match_result
            )
            
            if rule_result:
                discrepancy.severity = rule_result.get("severity", Severity.MEDIUM)
                discrepancy.rule_triggered = rule_result.get("rule_name")
                
                # Check if auto-resolution is possible
                if rule_result.get("auto_resolve"):
                    discrepancy.resolution_status = ResolutionStatus.AUTO_RESOLVED
                    discrepancy.resolution_action = rule_result.get("resolution_logic")
        
        return discrepancies
    
    def _create_discrepancy(
        self,
        job_id: UUID,
        discrepancy_type: Union[DiscrepancyType, str],
        match_result: MatchResult,
        description: str,
        mismatched_fields: Optional[List[Dict[str, Any]]] = None,
        source_name: Optional[str] = None,
    ) -> Discrepancy:
        """Create a discrepancy record"""
        type_str = discrepancy_type.value if isinstance(discrepancy_type, DiscrepancyType) else str(discrepancy_type)
        return Discrepancy(
            reconciliation_job_id=job_id,
            type=discrepancy_type,
            severity=Severity.HIGH if "missing" in type_str else Severity.MEDIUM,
            category=type_str,
            description=description,
            source_name=source_name,
            key_values=match_result.key_values,
            source1_data=match_result.source1_data,
            source2_data=match_result.source2_data,
            source3_data=match_result.source3_data,
            mismatched_fields=mismatched_fields or [],
            confidence_score=match_result.confidence_score
        )
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get reconciliation statistics"""
        return self.stats.copy()

# Made with Bob
