# Unbounded Matching Keys Guide

## Overview

The Data Reconciliation Platform supports **UNLIMITED number of matching keys**. There is no hardcoded limit - you can define as many matching keys as your business logic requires.

## Key Concepts

### What are Matching Keys?

Matching keys are fields used to identify the same record across three different data sources. The platform allows you to define:

- **1 matching key** (simple scenario)
- **3-5 matching keys** (common scenario)
- **10+ matching keys** (complex scenario)
- **50+ matching keys** (very complex scenario)
- **ANY number** - there is NO LIMIT!

### Why Multiple Matching Keys?

Different scenarios require different numbers of matching keys:

#### Simple Scenario (1 key)
```yaml
matching_keys:
  - field_group: "transaction_id"
    match_type: "exact"
    is_primary: true
```
**Use case**: When you have a unique identifier across all sources

#### Moderate Scenario (3-5 keys)
```yaml
matching_keys:
  - field_group: "transaction_id"
  - field_group: "customer_id"
  - field_group: "transaction_date"
  - field_group: "amount"
```
**Use case**: When no single field is unique, but combination identifies records

#### Complex Scenario (10+ keys)
```yaml
matching_keys:
  - field_group: "transaction_id"
  - field_group: "customer_id"
  - field_group: "account_number"
  - field_group: "transaction_date"
  - field_group: "branch_code"
  - field_group: "product_code"
  - field_group: "merchant_id"
  - field_group: "terminal_id"
  - field_group: "authorization_code"
  - field_group: "batch_number"
  # ... add as many as needed
```
**Use case**: Complex business scenarios with multiple identifying attributes

## Implementation Details

### Data Structure

The configuration loader uses Python lists, which are **dynamically sized**:

```python
class ClientConfiguration(BaseModel):
    matching_keys: List[MatchingKeyConfig]  # List has no size limit
    comparison_fields: List[ComparisonFieldConfig]  # Also unlimited
```

### How It Works

1. **YAML Configuration**: Define any number of keys
```yaml
matching_keys:
  - field_group: "key1"
    # ... config
  - field_group: "key2"
    # ... config
  - field_group: "key3"
    # ... config
  # Add as many as needed - NO LIMIT!
```

2. **Configuration Loader**: Reads all keys dynamically
```python
config = loader.load_config("client_id")
# config.matching_keys contains ALL keys you defined
# No matter if it's 1, 10, or 100 keys
```

3. **Matching Engine**: Processes all keys
```python
matching_engine = MatchingEngine(field_mappings)
# Automatically handles all matching keys
# Performance scales with number of keys
```

## Real-World Examples

### Example 1: Financial Services (12 Keys)

```yaml
client:
  name: "Complex Financial Institution"
  id: "client_financial_complex"

matching_keys:
  # Primary identifier
  - field_group: "transaction_id"
    source1_field: "txn_id"
    source2_field: "transaction_id"
    source3_field: "trans_id"
    match_type: "exact"
    is_primary: true
  
  # Customer identifiers
  - field_group: "customer_id"
    source1_field: "cust_id"
    source2_field: "customer_id"
    source3_field: "customer_number"
    match_type: "exact"
  
  - field_group: "account_number"
    source1_field: "account_no"
    source2_field: "account_number"
    source3_field: "acct_num"
    match_type: "exact"
  
  # Temporal identifiers
  - field_group: "transaction_date"
    source1_field: "txn_date"
    source2_field: "transaction_date"
    source3_field: "trans_date"
    match_type: "date"
  
  - field_group: "posting_date"
    source1_field: "post_date"
    source2_field: "posting_date"
    source3_field: "posted_date"
    match_type: "date"
  
  # Location identifiers
  - field_group: "branch_code"
    source1_field: "branch"
    source2_field: "branch_code"
    source3_field: "branch_id"
    match_type: "exact"
  
  - field_group: "region_code"
    source1_field: "region"
    source2_field: "region_code"
    source3_field: "region_id"
    match_type: "exact"
  
  # Product identifiers
  - field_group: "product_code"
    source1_field: "product"
    source2_field: "product_code"
    source3_field: "prod_code"
    match_type: "exact"
  
  - field_group: "product_category"
    source1_field: "category"
    source2_field: "product_category"
    source3_field: "prod_category"
    match_type: "categorical"
  
  # Transaction identifiers
  - field_group: "reference_number"
    source1_field: "ref_no"
    source2_field: "reference_number"
    source3_field: "reference"
    match_type: "fuzzy"
    similarity_threshold: 0.90
  
  - field_group: "authorization_code"
    source1_field: "auth_code"
    source2_field: "authorization_code"
    source3_field: "auth_number"
    match_type: "exact"
  
  - field_group: "batch_number"
    source1_field: "batch_no"
    source2_field: "batch_number"
    source3_field: "batch_id"
    match_type: "exact"

matching_strategy:
  strategy_mode: "hierarchical"
  min_confidence_score: 0.85
```

### Example 2: Healthcare (15+ Keys)

```yaml
client:
  name: "Healthcare Provider Network"
  id: "client_healthcare_001"

matching_keys:
  # Patient identifiers
  - field_group: "patient_id"
    match_type: "exact"
    is_primary: true
  
  - field_group: "medical_record_number"
    match_type: "exact"
  
  - field_group: "social_security_number"
    match_type: "exact"
  
  - field_group: "insurance_id"
    match_type: "exact"
  
  # Appointment identifiers
  - field_group: "appointment_id"
    match_type: "exact"
  
  - field_group: "appointment_date"
    match_type: "date"
  
  - field_group: "appointment_time"
    match_type: "exact"
  
  # Provider identifiers
  - field_group: "provider_id"
    match_type: "exact"
  
  - field_group: "facility_id"
    match_type: "exact"
  
  - field_group: "department_code"
    match_type: "exact"
  
  # Service identifiers
  - field_group: "procedure_code"
    match_type: "exact"
  
  - field_group: "diagnosis_code"
    match_type: "exact"
  
  - field_group: "service_date"
    match_type: "date"
  
  # Billing identifiers
  - field_group: "claim_number"
    match_type: "exact"
  
  - field_group: "invoice_number"
    match_type: "exact"
  
  # Add more as needed...
```

### Example 3: Supply Chain (20+ Keys)

```yaml
client:
  name: "Global Supply Chain"
  id: "client_supply_chain_001"

matching_keys:
  # Order identifiers
  - field_group: "order_id"
    match_type: "exact"
    is_primary: true
  
  - field_group: "purchase_order_number"
    match_type: "exact"
  
  - field_group: "sales_order_number"
    match_type: "exact"
  
  # Product identifiers
  - field_group: "sku"
    match_type: "exact"
  
  - field_group: "upc"
    match_type: "exact"
  
  - field_group: "product_id"
    match_type: "exact"
  
  - field_group: "manufacturer_part_number"
    match_type: "fuzzy"
    similarity_threshold: 0.90
  
  # Location identifiers
  - field_group: "warehouse_id"
    match_type: "exact"
  
  - field_group: "bin_location"
    match_type: "exact"
  
  - field_group: "shipping_address_id"
    match_type: "exact"
  
  # Shipment identifiers
  - field_group: "shipment_id"
    match_type: "exact"
  
  - field_group: "tracking_number"
    match_type: "exact"
  
  - field_group: "carrier_code"
    match_type: "exact"
  
  - field_group: "container_number"
    match_type: "exact"
  
  # Temporal identifiers
  - field_group: "order_date"
    match_type: "date"
  
  - field_group: "ship_date"
    match_type: "date"
  
  - field_group: "delivery_date"
    match_type: "date"
  
  # Vendor identifiers
  - field_group: "vendor_id"
    match_type: "exact"
  
  - field_group: "supplier_code"
    match_type: "exact"
  
  # Batch identifiers
  - field_group: "lot_number"
    match_type: "exact"
  
  - field_group: "serial_number"
    match_type: "exact"
  
  # Add 50+ more if needed - NO LIMIT!
```

## Matching Strategies with Many Keys

### Hierarchical Strategy (Recommended for Many Keys)

Try keys in order of priority:

```yaml
matching_strategy:
  strategy_mode: "hierarchical"
  
# Process:
# 1. Try primary key first (transaction_id)
# 2. If no match, try secondary keys (customer_id + date)
# 3. If no match, try tertiary keys (account + branch + product)
# 4. Continue through all defined keys
```

**Advantages:**
- Fast when primary key matches
- Falls back to other keys when needed
- Efficient with many keys

### Composite Strategy (All Keys Must Match)

All keys must match:

```yaml
matching_strategy:
  strategy_mode: "composite"
  
# Process:
# ALL keys must match for a successful match
# More strict, but slower with many keys
```

**Use when:**
- No single unique identifier exists
- Need high confidence in matches
- Willing to trade performance for accuracy

### Weighted Strategy (Score-Based)

Calculate weighted score across all keys:

```yaml
matching_strategy:
  strategy_mode: "weighted"
  min_confidence_score: 0.85
  
# Process:
# 1. Calculate match score for each key
# 2. Weight by importance (primary keys weighted higher)
# 3. Average scores across all keys
# 4. Match if score >= min_confidence_score
```

**Advantages:**
- Handles partial matches
- Flexible with many keys
- Good for fuzzy scenarios

## Performance Considerations

### Impact of Number of Keys

| Number of Keys | Performance Impact | Recommendation |
|----------------|-------------------|----------------|
| 1-3 keys | Minimal | Any strategy works well |
| 4-10 keys | Low | Use hierarchical strategy |
| 11-20 keys | Moderate | Use hierarchical, optimize key order |
| 21-50 keys | Higher | Use hierarchical, consider indexing |
| 50+ keys | Significant | Use hierarchical, implement caching |

### Optimization Tips

1. **Order Keys by Selectivity**
```yaml
matching_keys:
  # Most selective first (unique identifiers)
  - field_group: "transaction_id"
    is_primary: true
  
  # Less selective later (common values)
  - field_group: "status"
    is_primary: false
```

2. **Use Appropriate Match Types**
```yaml
# Fast
- match_type: "exact"

# Moderate
- match_type: "numeric"
- match_type: "date"

# Slower (but necessary for some fields)
- match_type: "fuzzy"
```

3. **Set Realistic Thresholds**
```yaml
matching_strategy:
  min_confidence_score: 0.85  # Not too high, not too low
```

## Code Examples

### Loading Configuration with Many Keys

```python
from src.core.client_config_loader import get_config_loader

# Load configuration (works with any number of keys)
loader = get_config_loader()
config = loader.load_config("client_complex_001")

# Check how many keys are defined
print(f"Number of matching keys: {len(config.matching_keys)}")
print(f"Number of comparison fields: {len(config.comparison_fields)}")

# Convert to field mappings (handles all keys)
field_mappings = loader.convert_to_field_mappings(config)

# All keys are now ready to use
for mapping in field_mappings:
    if mapping.is_key:
        print(f"Matching key: {mapping.field_group}")
```

### Using with Matching Engine

```python
from src.core.matching_engine import MatchingEngine

# Create engine (automatically handles all keys)
matching_engine = MatchingEngine(field_mappings)

# Match records (uses all defined keys)
result = await matching_engine.match_records(
    source1_record,
    source2_record,
    source3_record
)

# Result includes all key values
print(f"Key values: {result.key_values}")
print(f"Confidence: {result.confidence_score}")
```

## Best Practices

### 1. Start Simple, Add as Needed
```yaml
# Start with essential keys
matching_keys:
  - field_group: "transaction_id"
    is_primary: true

# Add more keys as requirements evolve
# - field_group: "customer_id"
# - field_group: "date"
# etc.
```

### 2. Document Each Key
```yaml
matching_keys:
  - field_group: "transaction_id"
    description: "Unique transaction identifier from payment gateway"
    # Clear documentation helps maintenance
```

### 3. Use Meaningful Names
```yaml
# Good
- field_group: "customer_account_number"

# Avoid
- field_group: "key1"
```

### 4. Group Related Keys
```yaml
matching_keys:
  # Identity keys
  - field_group: "transaction_id"
  - field_group: "customer_id"
  
  # Temporal keys
  - field_group: "transaction_date"
  - field_group: "posting_date"
  
  # Location keys
  - field_group: "branch_code"
  - field_group: "region_code"
```

### 5. Test Incrementally
```python
# Test with 1 key first
# Then add more keys one at a time
# Verify each addition improves matching
```

## Summary

✅ **YES** - You can define unlimited matching keys
✅ **YES** - The system dynamically handles any number of keys
✅ **YES** - Performance scales reasonably with number of keys
✅ **YES** - All matching strategies support unlimited keys

The platform is designed to be **truly flexible** - define as many matching keys as your business logic requires!

## Made with Bob