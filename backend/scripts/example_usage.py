"""
Example usage of client-specific configurations
Demonstrates how to load and use different client configurations
"""
import asyncio
import logging
from pathlib import Path

from src.core.client_config_loader import get_config_loader
from src.core.matching_engine import MatchingEngine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def example_load_configuration():
    """Example: Load a client configuration"""
    logger.info("=" * 60)
    logger.info("Example 1: Loading Client Configuration")
    logger.info("=" * 60)
    
    # Get the configuration loader
    loader = get_config_loader(config_dir="./config")
    
    # Load configuration for a specific client
    config = loader.load_config("example.client")
    
    logger.info(f"Loaded configuration for: {config.client.name}")
    logger.info(f"Client ID: {config.client.id}")
    logger.info(f"Description: {config.client.description}")
    logger.info(f"Number of matching keys: {len(config.matching_keys)}")
    logger.info(f"Number of comparison fields: {len(config.comparison_fields)}")
    logger.info(f"Matching strategy: {config.matching_strategy.strategy_mode}")
    
    return config


async def example_list_configurations():
    """Example: List all available configurations"""
    logger.info("\n" + "=" * 60)
    logger.info("Example 2: Listing Available Configurations")
    logger.info("=" * 60)
    
    loader = get_config_loader(config_dir="./config")
    
    configs = loader.list_available_configs()
    
    logger.info(f"Found {len(configs)} client configurations:")
    for config_info in configs:
        logger.info(f"\n  ID: {config_info['id']}")
        logger.info(f"  Name: {config_info['name']}")
        logger.info(f"  Description: {config_info['description']}")
        logger.info(f"  File: {config_info['file']}")


async def example_convert_to_field_mappings():
    """Example: Convert configuration to field mappings"""
    logger.info("\n" + "=" * 60)
    logger.info("Example 3: Converting to Field Mappings")
    logger.info("=" * 60)
    
    loader = get_config_loader(config_dir="./config")
    config = loader.load_config("example.client")
    
    # Convert to FieldMapping objects
    field_mappings = loader.convert_to_field_mappings(config)
    
    logger.info(f"Created {len(field_mappings)} field mappings:")
    
    # Show matching keys
    key_mappings = [m for m in field_mappings if m.is_key]
    logger.info(f"\nMatching Keys ({len(key_mappings)}):")
    for mapping in key_mappings:
        logger.info(f"  - {mapping.field_group}: {mapping.match_type.value}")
        logger.info(f"    Source 1: {mapping.source1_field}")
        logger.info(f"    Source 2: {mapping.source2_field}")
        logger.info(f"    Source 3: {mapping.source3_field}")
    
    # Show comparison fields
    compare_mappings = [m for m in field_mappings if not m.is_key]
    logger.info(f"\nComparison Fields ({len(compare_mappings)}):")
    for mapping in compare_mappings:
        logger.info(f"  - {mapping.field_group}: {mapping.match_type.value}")
        if mapping.tolerance:
            logger.info(f"    Tolerance: {mapping.tolerance}")
        if mapping.similarity_threshold:
            logger.info(f"    Similarity: {mapping.similarity_threshold}")
    
    return field_mappings


async def example_use_matching_engine():
    """Example: Use matching engine with client configuration"""
    logger.info("\n" + "=" * 60)
    logger.info("Example 4: Using Matching Engine")
    logger.info("=" * 60)
    
    # Load configuration
    loader = get_config_loader(config_dir="./config")
    config = loader.load_config("example.client")
    field_mappings = loader.convert_to_field_mappings(config)
    
    # Create matching engine
    matching_engine = MatchingEngine(field_mappings)
    
    # Sample records from three sources
    source1_record = {
        "txn_id": "TXN123",
        "amount": 100.00,
        "currency_code": "USD",
        "status": "completed",
        "merchant": "Amazon"
    }
    
    source2_record = {
        "transaction_id": "TXN123",
        "transaction_amount": 100.00,
        "currency": "USD",
        "transaction_status": "completed",
        "merchant_name": "Amazon.com"
    }
    
    source3_record = {
        "trans_id": "TXN123",
        "amt": 100.00,
        "curr": "USD",
        "status_code": "completed",
        "merchant_desc": "Amazon"
    }
    
    # Match records
    result = await matching_engine.match_records(
        source1_record,
        source2_record,
        source3_record
    )
    
    logger.info(f"\nMatch Result:")
    logger.info(f"  Is Match: {result.is_match}")
    logger.info(f"  Confidence Score: {result.confidence_score:.2f}")
    logger.info(f"  Key Values: {result.key_values}")
    logger.info(f"  Discrepancies: {len(result.discrepancies)}")
    
    if result.discrepancies:
        logger.info("\n  Discrepancy Details:")
        for disc in result.discrepancies:
            logger.info(f"    - Field: {disc['field']}")
            logger.info(f"      Source 1: {disc['source1_value']}")
            logger.info(f"      Source 2: {disc['source2_value']}")
            logger.info(f"      Source 3: {disc['source3_value']}")


async def example_compare_configurations():
    """Example: Compare different client configurations"""
    logger.info("\n" + "=" * 60)
    logger.info("Example 5: Comparing Different Client Configurations")
    logger.info("=" * 60)
    
    loader = get_config_loader(config_dir="./config")
    
    # Load financial services config
    financial_config = loader.load_config("example.client")
    
    # Load retail config
    retail_config = loader.load_config("client_retail")
    
    logger.info("\nFinancial Services Configuration:")
    logger.info(f"  Client: {financial_config.client.name}")
    logger.info(f"  Matching Keys: {len(financial_config.matching_keys)}")
    logger.info(f"  Strategy: {financial_config.matching_strategy.strategy_mode}")
    logger.info(f"  Batch Size: {financial_config.execution.batch_size}")
    
    logger.info("\nRetail Configuration:")
    logger.info(f"  Client: {retail_config.client.name}")
    logger.info(f"  Matching Keys: {len(retail_config.matching_keys)}")
    logger.info(f"  Strategy: {retail_config.matching_strategy.strategy_mode}")
    logger.info(f"  Batch Size: {retail_config.execution.batch_size}")
    
    logger.info("\nKey Differences:")
    logger.info(f"  Financial uses {financial_config.matching_strategy.strategy_mode} strategy")
    logger.info(f"  Retail uses {retail_config.matching_strategy.strategy_mode} strategy")
    logger.info(f"  Financial has {len(financial_config.business_rules)} business rules")
    logger.info(f"  Retail has {len(retail_config.business_rules)} business rules")


async def example_business_rules():
    """Example: Working with business rules"""
    logger.info("\n" + "=" * 60)
    logger.info("Example 6: Business Rules Configuration")
    logger.info("=" * 60)
    
    loader = get_config_loader(config_dir="./config")
    config = loader.load_config("example.client")
    
    # Convert to ReconciliationRule objects
    rules = loader.convert_to_reconciliation_rules(config)
    
    logger.info(f"Loaded {len(rules)} business rules:")
    
    for rule in rules:
        logger.info(f"\n  Rule: {rule.name}")
        logger.info(f"    Type: {rule.type}")
        logger.info(f"    Severity: {rule.severity.value}")
        logger.info(f"    Category: {rule.category}")
        logger.info(f"    Enabled: {rule.enabled}")
        logger.info(f"    Auto-resolve: {rule.auto_resolve}")
        logger.info(f"    Condition: {rule.condition}")
        if rule.resolution_logic:
            logger.info(f"    Resolution: {rule.resolution_logic}")


async def main():
    """Run all examples"""
    try:
        # Example 1: Load configuration
        await example_load_configuration()
        
        # Example 2: List configurations
        await example_list_configurations()
        
        # Example 3: Convert to field mappings
        await example_convert_to_field_mappings()
        
        # Example 4: Use matching engine
        await example_use_matching_engine()
        
        # Example 5: Compare configurations
        await example_compare_configurations()
        
        # Example 6: Business rules
        await example_business_rules()
        
        logger.info("\n" + "=" * 60)
        logger.info("All examples completed successfully!")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"Error running examples: {e}", exc_info=True)


if __name__ == "__main__":
    asyncio.run(main())

# Made with Bob