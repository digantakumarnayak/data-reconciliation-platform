# Testing the Reconciliation Application with Three Sources

## 🎯 Overview

This guide shows you how to test the reconciliation application with your own three data sources. You'll learn how to:
- Configure matching keys
- Set up field mappings
- Prepare your data
- Run the reconciliation
- Interpret results

---

## 📋 Step 1: Understand Your Data Sources

Before configuring, identify:

### Source 1 (Primary)
- **System Name**: e.g., "Core Banking System"
- **Key Fields**: Fields that uniquely identify records (e.g., `transaction_id`, `account_number`)
- **Compare Fields**: Fields to reconcile (e.g., `amount`, `status`, `date`)

### Source 2 (Secondary)
- **System Name**: e.g., "Payment Gateway"
- **Key Fields**: May have different names (e.g., `txn_id`, `acct_num`)
- **Compare Fields**: Same data, different field names

### Source 3 (Tertiary)
- **System Name**: e.g., "Accounting System"
- **Key Fields**: Again, possibly different names (e.g., `trans_id`, `account_ref`)
- **Compare Fields**: Same data, different field names

---

## 📝 Step 2: Create Your Configuration File

Create a new file: `config/my_client.yaml`

```yaml
# Your Client Configuration
client:
  name: "My Company Reconciliation"
  id: "my_client_001"
  description: "Three-way reconciliation for [describe your use case]"
  version: "1.0.0"

# MATCHING KEYS - How to identify the same record across sources
matching_keys:
  # Primary Key - The main identifier
  - field_group: "transaction_id"
    source1_field: "txn_id"           # Field name in Source 1
    source2_field: "transaction_id"    # Field name in Source 2
    source3_field: "trans_id"          # Field name in Source 3
    match_type: "exact"                # Must match exactly
    is_primary: true                   # This is the primary key
    description: "Unique transaction identifier"
  
  # Secondary Key (Optional) - Backup matching strategy
  - field_group: "customer_account"
    source1_field: "account_number"
    source2_field: "acct_num"
    source3_field: "account_ref"
    match_type: "exact"
    is_primary: false
    description: "Customer account number"

# COMPARISON FIELDS - What to compare once records are matched
comparison_fields:
  # Amount Field
  - field_group: "amount"
    source1_field: "amount"
    source2_field: "transaction_amount"
    source3_field: "amt"
    match_type: "numeric"
    tolerance: 0.01                    # Allow 1 cent difference
    description: "Transaction amount"
    severity: "critical"               # How important is this field?
  
  # Date Field
  - field_group: "transaction_date"
    source1_field: "txn_date"
    source2_field: "transaction_date"
    source3_field: "trans_date"
    match_type: "date"
    description: "Transaction date"
    severity: "high"
  
  # Status Field
  - field_group: "status"
    source1_field: "status"
    source2_field: "transaction_status"
    source3_field: "status_code"
    match_type: "categorical"
    description: "Transaction status"
    severity: "medium"
  
  # Text Field with Fuzzy Matching
  - field_group: "merchant_name"
    source1_field: "merchant"
    source2_field: "merchant_name"
    source3_field: "merchant_desc"
    match_type: "fuzzy"
    similarity_threshold: 0.85         # 85% similarity required
    description: "Merchant name"
    severity: "low"

# MATCHING STRATEGY
matching_strategy:
  strategy_mode: "hierarchical"        # Try primary key first, then secondary
  min_confidence_score: 0.85           # Minimum 85% confidence to match
  allow_partial_matches: false         # Require all 3 sources
  
  fuzzy_matching:
    algorithm: "levenshtein"           # For fuzzy text matching
    case_sensitive: false
    ignore_whitespace: true
    ignore_special_chars: true

# DATA SOURCES
data_sources:
  source1:
    name: "Core Banking System"
    type: "database"
    enabled: true
    priority: 1                        # Highest priority for conflicts
    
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

# EXECUTION SETTINGS
execution:
  batch_size: 10000
  max_workers: 4
  timeout_minutes: 120
```

---

## 🗂️ Step 3: Prepare Your Test Data

### Option A: Using CSV Files (Easiest for Testing)

Create three CSV files with sample data:

**File: `test_data/source1.csv`**
```csv
txn_id,txn_date,amount,status,merchant,account_number
TXN001,2026-01-15,100.00,completed,Amazon,ACC123
TXN002,2026-01-16,250.50,completed,Walmart,ACC456
TXN003,2026-01-17,75.25,pending,Target,ACC789
```

**File: `test_data/source2.csv`**
```csv
transaction_id,transaction_date,transaction_amount,transaction_status,merchant_name,acct_num
TXN001,2026-01-15,100.00,SUCCESS,Amazon.com,ACC123
TXN002,2026-01-16,250.50,SUCCESS,Walmart Inc,ACC456
TXN003,2026-01-17,75.30,PENDING,Target Corp,ACC789
```
*Note: TXN003 has a 5-cent difference (75.25 vs 75.30)*

**File: `test_data/source3.csv`**
```csv
trans_id,trans_date,amt,status_code,merchant_desc,account_ref
TXN001,2026-01-15,100.00,COMPLETE,Amazon,ACC123
TXN002,2026-01-16,250.50,COMPLETE,Walmart,ACC456
TXN003,2026-01-17,75.25,PENDING,Target,ACC789
```

### Option B: Using Databases

If you have databases, update your configuration:

```yaml
data_sources:
  source1:
    name: "Core Banking System"
    type: "database"
    connection:
      driver: "postgresql"
      host: "localhost"
      port: 5432
      database: "banking_db"
      username: "user"
      password: "password"
      table: "transactions"
```

---

## 🚀 Step 4: Run the Test

### Method 1: Quick Test with Mock Data

The simplest way to test is using the built-in test script:

```bash
cd backend
python scripts/test_platform.py
```

This runs with embedded mock data and validates the core logic.

### Method 2: Test with Your CSV Files

Create a custom test script: `test_my_data.py`

```python
#!/usr/bin/env python3
import asyncio
import csv
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent / "backend"))

from src.models.reconciliation import (
    DataSourceConfig,
    FieldMapping,
    MatchType,
    SourceType
)
from src.core.matching_engine import MatchingEngine
from src.adapters.base_adapter import BaseDataAdapter


class CSVAdapter(BaseDataAdapter):
    """Simple CSV file adapter"""
    
    def __init__(self, config: DataSourceConfig, csv_file: str):
        super().__init__(config)
        self.csv_file = csv_file
        self.data = []
    
    async def connect(self) -> bool:
        with open(self.csv_file, 'r') as f:
            reader = csv.DictReader(f)
            self.data = list(reader)
        self._is_connected = True
        return True
    
    async def disconnect(self) -> None:
        self._is_connected = False
    
    async def fetch_data(self, filters=None, limit=None, offset=0):
        return self.data[offset:offset+limit] if limit else self.data
    
    async def get_record_count(self, filters=None):
        return len(self.data)


async def main():
    print("="*70)
    print("  Testing Reconciliation with Your Data")
    print("="*70)
    
    # Define field mappings based on your config
    field_mappings = [
        # Matching key
        FieldMapping(
            field_group="transaction_id",
            source1_field="txn_id",
            source2_field="transaction_id",
            source3_field="trans_id",
            match_type=MatchType.EXACT,
            is_key=True
        ),
        # Amount comparison
        FieldMapping(
            field_group="amount",
            source1_field="amount",
            source2_field="transaction_amount",
            source3_field="amt",
            match_type=MatchType.NUMERIC,
            tolerance=0.01
        ),
        # Status comparison
        FieldMapping(
            field_group="status",
            source1_field="status",
            source2_field="transaction_status",
            source3_field="status_code",
            match_type=MatchType.CATEGORICAL
        ),
        # Merchant fuzzy matching
        FieldMapping(
            field_group="merchant",
            source1_field="merchant",
            source2_field="merchant_name",
            source3_field="merchant_desc",
            match_type=MatchType.FUZZY,
            similarity_threshold=0.85
        )
    ]
    
    # Create adapters for your CSV files
    config1 = DataSourceConfig(
        name="Source 1",
        type=SourceType.FILE,
        enabled=True,
        connection={},
        key_fields=["txn_id"],
        compare_fields=[]
    )
    
    config2 = DataSourceConfig(
        name="Source 2",
        type=SourceType.FILE,
        enabled=True,
        connection={},
        key_fields=["transaction_id"],
        compare_fields=[]
    )
    
    config3 = DataSourceConfig(
        name="Source 3",
        type=SourceType.FILE,
        enabled=True,
        connection={},
        key_fields=["trans_id"],
        compare_fields=[]
    )
    
    # Load data
    adapter1 = CSVAdapter(config1, "test_data/source1.csv")
    adapter2 = CSVAdapter(config2, "test_data/source2.csv")
    adapter3 = CSVAdapter(config3, "test_data/source3.csv")
    
    await adapter1.connect()
    await adapter2.connect()
    await adapter3.connect()
    
    data1 = await adapter1.fetch_data()
    data2 = await adapter2.fetch_data()
    data3 = await adapter3.fetch_data()
    
    print(f"\n📊 Loaded Data:")
    print(f"   Source 1: {len(data1)} records")
    print(f"   Source 2: {len(data2)} records")
    print(f"   Source 3: {len(data3)} records")
    
    # Create matching engine
    matching_engine = MatchingEngine(field_mappings)
    
    # Reconcile records
    print(f"\n🔍 Reconciling Records...")
    print("="*70)
    
    results = []
    for i in range(min(len(data1), len(data2), len(data3))):
        result = await matching_engine.match_records(
            data1[i],
            data2[i],
            data3[i]
        )
        results.append(result)
        
        print(f"\n📊 Record {i+1}:")
        print(f"   Key: {result.key_values}")
        print(f"   Match: {'✅ Yes' if result.is_match else '❌ No'}")
        print(f"   Confidence: {result.confidence_score:.2%}")
        
        if result.discrepancies:
            print(f"   ⚠️  Discrepancies found: {len(result.discrepancies)}")
            for disc in result.discrepancies:
                print(f"      - Field: {disc['field']}")
                print(f"        Source1: {disc['source1_value']}")
                print(f"        Source2: {disc['source2_value']}")
                print(f"        Source3: {disc['source3_value']}")
    
    # Summary
    matched = sum(1 for r in results if r.is_match)
    total = len(results)
    match_rate = matched / total if total > 0 else 0
    
    print("\n" + "="*70)
    print("  RECONCILIATION SUMMARY")
    print("="*70)
    print(f"\n📈 Results:")
    print(f"   Total records: {total}")
    print(f"   ✅ Matched: {matched}")
    print(f"   ❌ Discrepancies: {total - matched}")
    print(f"   📊 Match rate: {match_rate:.2%}")
    
    if match_rate >= 0.8:
        print("\n✅ Reconciliation completed successfully!")
    else:
        print("\n⚠️  Low match rate - review discrepancies")
    
    # Cleanup
    await adapter1.disconnect()
    await adapter2.disconnect()
    await adapter3.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
```

Run it:
```bash
python test_my_data.py
```

---

## 📊 Step 5: Interpret Results

### Understanding the Output

```
📊 Record 1:
   Key: {'transaction_id': 'TXN001'}
   Match: ✅ Yes
   Confidence: 100.00%
```
**Meaning**: All three sources have matching data for this record.

```
📊 Record 3:
   Key: {'transaction_id': 'TXN003'}
   Match: ❌ No
   Confidence: 75.00%
   ⚠️  Discrepancies found: 1
      - Field: amount
        Source1: 75.25
        Source2: 75.30
        Source3: 75.25
```
**Meaning**: Source 2 has a different amount (5 cents off).

### Match Types Explained

| Match Type | Description | Example |
|------------|-------------|---------|
| `exact` | Values must be identical | "TXN001" = "TXN001" |
| `numeric` | Numbers within tolerance | 100.00 ≈ 100.01 (tolerance: 0.01) |
| `fuzzy` | Text similarity | "Amazon" ≈ "Amazon.com" (85% similar) |
| `categorical` | Predefined categories | "completed" = "SUCCESS" = "COMPLETE" |
| `date` | Date comparison | "2026-01-15" = "01/15/2026" |

---

## 🔧 Common Configuration Scenarios

### Scenario 1: Different Field Names Across Sources

```yaml
comparison_fields:
  - field_group: "customer_name"
    source1_field: "cust_name"
    source2_field: "customer_full_name"
    source3_field: "client_name"
    match_type: "fuzzy"
    similarity_threshold: 0.90
```

### Scenario 2: Composite Keys (Multiple Fields)

```yaml
matching_keys:
  - field_group: "transaction_id"
    source1_field: "txn_id"
    source2_field: "transaction_id"
    source3_field: "trans_id"
    match_type: "exact"
    is_primary: true
  
  - field_group: "date"
    source1_field: "txn_date"
    source2_field: "transaction_date"
    source3_field: "trans_date"
    match_type: "date"
    is_primary: true
```

### Scenario 3: Numeric Tolerance

```yaml
comparison_fields:
  - field_group: "amount"
    source1_field: "amount"
    source2_field: "amt"
    source3_field: "value"
    match_type: "numeric"
    tolerance: 0.01          # Allow 1 cent difference
```

### Scenario 4: Fuzzy Text Matching

```yaml
comparison_fields:
  - field_group: "description"
    source1_field: "desc"
    source2_field: "description"
    source3_field: "details"
    match_type: "fuzzy"
    similarity_threshold: 0.80   # 80% similarity required
```

---

## 🎯 Quick Reference: Match Types

### When to Use Each Match Type

| Use Case | Match Type | Settings |
|----------|------------|----------|
| Transaction IDs | `exact` | - |
| Account numbers | `exact` | - |
| Amounts (currency) | `numeric` | `tolerance: 0.01` |
| Percentages | `numeric` | `tolerance: 0.001` |
| Dates | `date` | - |
| Status codes | `categorical` | - |
| Company names | `fuzzy` | `similarity_threshold: 0.85` |
| Addresses | `fuzzy` | `similarity_threshold: 0.80` |
| Product descriptions | `fuzzy` | `similarity_threshold: 0.75` |

---

## 🚨 Troubleshooting

### Issue: No matches found

**Check:**
1. Are your matching keys correct?
2. Do the field names match your configuration?
3. Is the data format consistent?

```yaml
# Verify field names
matching_keys:
  - field_group: "id"
    source1_field: "txn_id"    # ← Check this matches your CSV column
    source2_field: "transaction_id"
    source3_field: "trans_id"
```

### Issue: Too many discrepancies

**Solutions:**
1. Increase numeric tolerance
2. Lower fuzzy matching threshold
3. Check data quality

```yaml
# Adjust tolerance
comparison_fields:
  - field_group: "amount"
    tolerance: 0.10    # Increase from 0.01 to 0.10
```

### Issue: Fuzzy matching not working

**Check:**
1. Similarity threshold too high?
2. Text preprocessing needed?

```yaml
fuzzy_matching:
  algorithm: "levenshtein"
  case_sensitive: false        # Ignore case
  ignore_whitespace: true      # Ignore spaces
  ignore_special_chars: true   # Ignore punctuation
```

---

## 📚 Next Steps

1. ✅ **Test with sample data** - Use the CSV example above
2. ✅ **Configure for your data** - Edit `config/my_client.yaml`
3. ✅ **Run reconciliation** - Use the test script
4. ✅ **Review results** - Check match rates and discrepancies
5. ✅ **Refine configuration** - Adjust thresholds and mappings
6. ✅ **Deploy to production** - Connect to real data sources

---

## 💡 Pro Tips

1. **Start Simple**: Test with exact matches first, then add fuzzy matching
2. **Use Hierarchical Strategy**: Try primary key first, then fallback keys
3. **Set Appropriate Tolerances**: Too strict = false negatives, too loose = false positives
4. **Monitor Match Rates**: Aim for >95% match rate in production
5. **Document Field Mappings**: Keep a reference of what each field means

---

## 🎉 You're Ready!

You now know how to:
- ✅ Configure matching keys
- ✅ Set up field mappings
- ✅ Prepare test data
- ✅ Run reconciliation
- ✅ Interpret results

**Start with the simple CSV example, then adapt to your real data sources!**