# Client Configuration Guide

## Overview

The Data Reconciliation Platform supports **client-specific configurations** that allow each client or process to define their own matching keys, field mappings, and business rules. This makes the platform truly generic and adaptable to different reconciliation scenarios.

## Why Client-Specific Configurations?

Different clients and processes have different requirements:

- **Financial Services**: Match on transaction IDs and amounts
- **Retail**: Match on store ID, terminal ID, and receipt numbers
- **Healthcare**: Match on patient IDs and appointment dates
- **Supply Chain**: Match on order numbers and SKUs

Each scenario requires different **matching keys** (fields used to identify the same record across sources) and **comparison fields** (fields to validate once records are matched).

## Configuration File Structure

Client configurations are stored as YAML files in the `config/` directory.

### Basic Structure

```yaml
client:
  name: "Your Client Name"
  id: "client_unique_id"
  description: "Description of the reconciliation process"
  version: "1.0.0"

matching_keys:
  - field_group: "primary_key"
    source1_field: "field_name_in_source1"
    source2_field: "field_name_in_source2"
    source3_field: "field_name_in_source3"
    match_type: "exact"
    is_primary: true

comparison_fields:
  - field_group: "amount"
    source1_field: "amount"
    source2_field: "transaction_amount"
    source3_field: "amt"
    match_type: "numeric"
    tolerance: 0.01
    severity: "critical"

matching_strategy:
  strategy_mode: "hierarchical"
  min_confidence_score: 0.85
  allow_partial_matches: false

business_rules:
  - name: "rule_name"
    description: "Rule description"
    type: "validation"
    enabled: true
    condition: "amount > 10000"
    severity: "high"
    category: "compliance"
    auto_resolve: false

data_sources:
  source1:
    name: "Source 1 Name"
    type: "database"
    enabled: true
    priority: 1

execution:
  batch_size: 10000
  max_workers: 4
  timeout_minutes: 120
```

## Configuration Sections

### 1. Client Information

```yaml
client:
  name: "Example Financial Services Client"
  id: "client_001"
  description: "Transaction reconciliation for financial services"
  version: "1.0.0"
```

- **name**: Human-readable client name
- **id**: Unique identifier for the client
- **description**: Brief description of the reconciliation process
- **version**: Configuration version for tracking changes

### 2. Matching Keys

Matching keys define which fields are used to identify the same record across three data sources.

```yaml
matching_keys:
  - field_group: "transaction_id"
    source1_field: "txn_id"
    source2_field: "transaction_id"
    source3_field: "trans_id"
    match_type: "exact"
    is_primary: true
    description: "Unique transaction identifier"
```

**Parameters:**
- **field_group**: Logical name for the field group
- **source1_field**: Field name in source 1
- **source2_field**: Field name in source 2
- **source3_field**: Field name in source 3
- **match_type**: Type of matching (see Match Types below)
- **is_primary**: Whether this is a primary matching key
- **similarity_threshold**: For fuzzy matching (0.0-1.0)
- **tolerance**: For numeric matching
- **description**: Human-readable description

### 3. Comparison Fields

Once records are matched, these fields are compared for discrepancies.

```yaml
comparison_fields:
  - field_group: "amount"
    source1_field: "amount"
    source2_field: "transaction_amount"
    source3_field: "amt"
    match_type: "numeric"
    tolerance: 0.01
    description: "Transaction amount"
    severity: "critical"
```

**Parameters:**
- Same as matching keys, plus:
- **severity**: Importance level (critical, high, medium, low)

### 4. Match Types

The platform supports multiple matching strategies:

#### Exact Match
```yaml
match_type: "exact"
```
- Performs exact string comparison
- Case-sensitive by default
- Best for: IDs, codes, status values

#### Fuzzy Match
```yaml
match_type: "fuzzy"
similarity_threshold: 0.85
```
- Uses Levenshtein distance algorithm
- Threshold: 0.0 (no match) to 1.0 (exact match)
- Best for: Names, descriptions, addresses

#### Numeric Match
```yaml
match_type: "numeric"
tolerance: 0.01
```
- Compares numeric values with tolerance
- Tolerance: absolute difference allowed
- Best for: Amounts, quantities, measurements

#### Date Match
```yaml
match_type: "date"
```
- Compares dates with 24-hour tolerance
- Handles multiple date formats
- Best for: Transaction dates, timestamps

#### Categorical Match
```yaml
match_type: "categorical"
```
- Case-insensitive comparison
- Best for: Status codes, categories, types

### 5. Matching Strategy

Defines how multiple matching keys are used together.

```yaml
matching_strategy:
  strategy_mode: "hierarchical"
  min_confidence_score: 0.85
  allow_partial_matches: false
  fuzzy_matching:
    algorithm: "levenshtein"
    case_sensitive: false
    ignore_whitespace: true
```

**Strategy Modes:**

- **hierarchical**: Try primary keys first, then secondary keys
- **composite**: All keys must match
- **weighted**: Calculate weighted score across all keys

### 6. Business Rules

Define client-specific validation and resolution rules.

```yaml
business_rules:
  - name: "amount_threshold_check"
    description: "Flag transactions above threshold"
    type: "validation"
    enabled: true
    condition: "amount > 10000"
    severity: "high"
    category: "compliance"
    auto_resolve: false
    notification_required: true
```

**Rule Types:**
- **validation**: Check data quality
- **consistency**: Ensure data consistency
- **resolution**: Auto-resolve discrepancies

### 7. Data Sources

Configure the three data sources.

```yaml
data_sources:
  source1:
    name: "Core Banking System"
    type: "database"
    enabled: true
    priority: 1
  source2:
    name: "Payment Gateway"
    type: "api"
    enabled: true
    priority: 2
  source3:
    name: "Accounting System"
    type: "database"
    enabled: true
    priority: 3
```

**Priority**: Used for conflict resolution (1 = highest priority)

### 8. Execution Settings

```yaml
execution:
  batch_size: 10000
  max_workers: 4
  timeout_minutes: 120
  retry_on_failure: true
  max_retries: 3
```

## Example Configurations

### Example 1: Financial Services

```yaml
client:
  name: "Financial Services Client"
  id: "client_financial_001"

matching_keys:
  - field_group: "transaction_id"
    source1_field: "txn_id"
    source2_field: "transaction_id"
    source3_field: "trans_id"
    match_type: "exact"
    is_primary: true

comparison_fields:
  - field_group: "amount"
    source1_field: "amount"
    source2_field: "transaction_amount"
    source3_field: "amt"
    match_type: "numeric"
    tolerance: 0.01
    severity: "critical"

matching_strategy:
  strategy_mode: "hierarchical"
  min_confidence_score: 0.85
```

### Example 2: Retail POS

```yaml
client:
  name: "Retail Chain Client"
  id: "client_retail_001"

matching_keys:
  - field_group: "receipt_number"
    source1_field: "receipt_no"
    source2_field: "receipt_number"
    source3_field: "receipt_id"
    match_type: "exact"
    is_primary: true
  
  - field_group: "store_id"
    source1_field: "store"
    source2_field: "store_id"
    source3_field: "location_id"
    match_type: "exact"
    is_primary: true

matching_strategy:
  strategy_mode: "composite"  # All keys must match
  min_confidence_score: 0.95
```

## Using Configurations in Code

### Loading a Configuration

```python
from src.core.client_config_loader import get_config_loader

# Get the config loader
loader = get_config_loader(config_dir="./config")

# Load configuration by client ID
config = loader.load_config("client_001")

# Or load from specific path
config = loader.load_config_from_path("./config/my_client.yaml")
```

### Converting to Field Mappings

```python
# Convert to FieldMapping objects for MatchingEngine
field_mappings = loader.convert_to_field_mappings(config)

# Convert to ReconciliationRule objects
rules = loader.convert_to_reconciliation_rules(config)
```

### Using with Reconciliation Engine

```python
from src.core.reconciliation_engine import ReconciliationEngine
from src.core.client_config_loader import get_config_loader

# Load client configuration
loader = get_config_loader()
config = loader.load_config("client_001")

# Convert to engine objects
field_mappings = loader.convert_to_field_mappings(config)
rules = loader.convert_to_reconciliation_rules(config)

# Create reconciliation engine
engine = ReconciliationEngine(
    source1_adapter=source1_adapter,
    source2_adapter=source2_adapter,
    source3_adapter=source3_adapter,
    field_mappings=field_mappings,
    rules=rules
)

# Run reconciliation
results, discrepancies = await engine.reconcile(job)
```

### Listing Available Configurations

```python
# List all available client configurations
configs = loader.list_available_configs()

for config_info in configs:
    print(f"ID: {config_info['id']}")
    print(f"Name: {config_info['name']}")
    print(f"File: {config_info['file']}")
```

## Best Practices

### 1. Naming Conventions

- Use descriptive field_group names: `transaction_id`, `customer_name`, `order_date`
- Use consistent client IDs: `client_<domain>_<number>`
- Version your configurations: Update `version` when making changes

### 2. Matching Key Selection

- **Primary keys**: Use unique identifiers when available
- **Composite keys**: Combine multiple fields for better matching
- **Fallback keys**: Define secondary keys for records without primary keys

### 3. Match Type Selection

- Use `exact` for IDs and codes
- Use `fuzzy` for text fields that may have typos
- Use `numeric` with appropriate tolerance for amounts
- Use `date` for timestamps (handles timezone differences)

### 4. Tolerance Settings

- **Financial amounts**: 0.01 (one cent)
- **Quantities**: 0 (exact match)
- **Measurements**: Based on precision requirements
- **Fuzzy matching**: 0.85-0.95 (higher = stricter)

### 5. Business Rules

- Start with validation rules
- Add auto-resolution rules carefully
- Test rules thoroughly before enabling
- Document rule logic clearly

### 6. Performance Tuning

- Adjust `batch_size` based on data volume
- Increase `max_workers` for parallel processing
- Set appropriate `timeout_minutes`
- Monitor and optimize slow configurations

## Configuration Validation

The platform automatically validates configurations:

- **Required fields**: All mandatory fields must be present
- **Match types**: Must be valid (exact, fuzzy, numeric, date, categorical)
- **Severity levels**: Must be valid (critical, high, medium, low)
- **Thresholds**: Must be between 0.0 and 1.0
- **Strategy modes**: Must be valid (hierarchical, composite, weighted)

Validation errors will be reported when loading the configuration.

## Troubleshooting

### Configuration Not Found

```
FileNotFoundError: Configuration file not found for client 'client_001'
```

**Solution**: Ensure the file exists in the config directory with correct naming:
- `client_001.yaml`
- `client_client_001.yaml`

### Invalid YAML Syntax

```
ValueError: Invalid YAML in config file
```

**Solution**: Validate YAML syntax using an online validator or IDE plugin

### Invalid Match Type

```
ValueError: Invalid match_type: 'fuzzy_match'. Must be one of ['exact', 'fuzzy', 'numeric', 'date', 'categorical']
```

**Solution**: Use correct match type values from the supported list

### Missing Required Fields

```
ValidationError: field required
```

**Solution**: Ensure all required fields are present in the configuration

## Migration Guide

### From Hardcoded to Configurable

If you have hardcoded matching logic, follow these steps:

1. **Identify matching keys**: Determine which fields identify records
2. **Create YAML file**: Use the template above
3. **Define field mappings**: Map fields across three sources
4. **Set match types**: Choose appropriate matching strategies
5. **Test configuration**: Validate with sample data
6. **Deploy**: Replace hardcoded logic with config loader

## Support

For questions or issues with client configurations:

1. Check this guide for examples
2. Review existing configurations in `config/` directory
3. Validate YAML syntax
4. Check application logs for detailed error messages

## Made with Bob