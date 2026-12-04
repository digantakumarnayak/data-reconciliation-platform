# Client Integration Guide

## Overview

This guide explains how different clients with different data sources and matching logic can integrate with the Data Reconciliation Platform.

## Integration Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    CLIENT A (Financial Services)                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │ Core Banking │  │Payment Gateway│ │  Accounting  │          │
│  │   (Oracle)   │  │    (REST)     │  │  (MongoDB)   │          │
│  └──────┬───────┘  └──────┬────────┘  └──────┬───────┘          │
│         │                  │                   │                  │
│         └──────────────────┼───────────────────┘                  │
│                            │                                      │
│                  ┌─────────▼─────────┐                           │
│                  │ client_a.yaml     │                           │
│                  │ - txn_id matching │                           │
│                  │ - amount tolerance│                           │
│                  └─────────┬─────────┘                           │
└────────────────────────────┼──────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│              DATA RECONCILIATION PLATFORM (Generic)              │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              Configuration Loader                         │  │
│  │  - Loads client_a.yaml                                    │  │
│  │  - Creates field mappings dynamically                     │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              Data Adapters (Generic)                      │  │
│  │  - DatabaseAdapter (SQL)                                  │  │
│  │  - APIAdapter (REST/GraphQL)                              │  │
│  │  - MongoDBAdapter (NoSQL)                                 │  │
│  │  - FileAdapter (CSV/Excel)                                │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              Matching Engine (Generic)                    │  │
│  │  - Uses field mappings from config                        │  │
│  │  - Applies match types (exact/fuzzy/numeric)              │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                    CLIENT B (Retail Chain)                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │  POS System  │  │   Payment    │  │  Inventory   │          │
│  │  (MySQL)     │  │  Processor   │  │  (Postgres)  │          │
│  └──────┬───────┘  └──────┬────────┘  └──────┬───────┘          │
│         │                  │                   │                  │
│         └──────────────────┼───────────────────┘                  │
│                            │                                      │
│                  ┌─────────▼─────────┐                           │
│                  │ client_b.yaml     │                           │
│                  │ - receipt matching│                           │
│                  │ - store+terminal  │                           │
│                  └───────────────────┘                           │
└─────────────────────────────────────────────────────────────────┘
```

## Step-by-Step Integration Process

### Step 1: Understand Your Data Sources

Each client has three data sources to reconcile. First, identify:

1. **Source 1**: Primary system (e.g., Core Banking, POS System)
2. **Source 2**: Secondary system (e.g., Payment Gateway, Payment Processor)
3. **Source 3**: Tertiary system (e.g., Accounting, Inventory)

**Example - Financial Services Client:**
- Source 1: Core Banking System (Oracle Database)
- Source 2: Payment Gateway (REST API)
- Source 3: Accounting System (MongoDB)

**Example - Retail Client:**
- Source 1: POS System (MySQL)
- Source 2: Payment Processor (REST API)
- Source 3: Inventory System (PostgreSQL)

### Step 2: Identify Matching Keys

Determine which fields uniquely identify the same record across all three sources.

**Example - Financial Services:**
```
Source 1 (Banking):  txn_id = "TXN123"
Source 2 (Gateway):  transaction_id = "TXN123"
Source 3 (Accounting): trans_id = "TXN123"
```

**Example - Retail:**
```
Source 1 (POS):      receipt_no = "R123", store = "S001", terminal = "T01"
Source 2 (Processor): receipt_number = "R123", store_id = "S001", pos_terminal = "T01"
Source 3 (Inventory): receipt_id = "R123", location_id = "S001", terminal_number = "T01"
```

### Step 3: Create Client Configuration File

Create a YAML file in `config/` directory named `client_<your_client_id>.yaml`

**Template:**
```yaml
client:
  name: "Your Client Name"
  id: "client_<unique_id>"
  description: "Brief description of reconciliation"
  version: "1.0.0"

# Define matching keys - fields that identify the same record
matching_keys:
  - field_group: "primary_identifier"
    source1_field: "field_name_in_source1"
    source2_field: "field_name_in_source2"
    source3_field: "field_name_in_source3"
    match_type: "exact"  # or fuzzy, numeric, date, categorical
    is_primary: true

# Define comparison fields - fields to validate after matching
comparison_fields:
  - field_group: "amount"
    source1_field: "amount_field_source1"
    source2_field: "amount_field_source2"
    source3_field: "amount_field_source3"
    match_type: "numeric"
    tolerance: 0.01
    severity: "critical"

# Define matching strategy
matching_strategy:
  strategy_mode: "hierarchical"  # or composite, weighted
  min_confidence_score: 0.85
  allow_partial_matches: false

# Define data sources
data_sources:
  source1:
    name: "Source 1 Name"
    type: "database"  # or api, file, cloud_storage
    enabled: true
    priority: 1

  source2:
    name: "Source 2 Name"
    type: "api"
    enabled: true
    priority: 2

  source3:
    name: "Source 3 Name"
    type: "database"
    enabled: true
    priority: 3

# Execution settings
execution:
  batch_size: 10000
  max_workers: 4
  timeout_minutes: 120
```

### Step 4: Configure Data Source Connections

Create connection configurations for each data source.

**For Database Sources:**
```python
# In your application code or environment variables
source1_config = {
    "type": "database",
    "connection": {
        "url": "postgresql://user:pass@host:5432/dbname",
        "pool_size": 20
    }
}
```

**For API Sources:**
```python
source2_config = {
    "type": "api",
    "connection": {
        "base_url": "https://api.example.com",
        "auth_type": "bearer",
        "token": "your_api_token",
        "timeout": 30
    }
}
```

**For File Sources:**
```python
source3_config = {
    "type": "file",
    "connection": {
        "path": "/data/exports/",
        "format": "csv",
        "encoding": "utf-8"
    }
}
```

### Step 5: Implement Data Adapters

The platform provides generic adapters, but you may need to customize them for your specific sources.

**Using Built-in Adapters:**
```python
from src.adapters.database_adapter import DatabaseAdapter
from src.adapters.api_adapter import APIAdapter

# Create adapters for your sources
source1_adapter = DatabaseAdapter(
    connection_string="postgresql://...",
    table_name="transactions"
)

source2_adapter = APIAdapter(
    base_url="https://api.example.com",
    endpoint="/transactions",
    auth_token="your_token"
)
```

**Creating Custom Adapter (if needed):**
```python
from src.adapters.base_adapter import BaseDataAdapter

class CustomSourceAdapter(BaseDataAdapter):
    async def connect(self):
        # Your connection logic
        pass
    
    async def fetch_data(self, filters=None):
        # Your data fetching logic
        # Must return list of dictionaries
        return [
            {"txn_id": "TXN123", "amount": 100.00},
            {"txn_id": "TXN124", "amount": 200.00}
        ]
    
    async def disconnect(self):
        # Your cleanup logic
        pass
```

### Step 6: Run Reconciliation

**Option A: Using Python API**
```python
from src.core.client_config_loader import get_config_loader
from src.core.reconciliation_engine import ReconciliationEngine
from src.adapters.database_adapter import DatabaseAdapter

# 1. Load client configuration
loader = get_config_loader()
config = loader.load_config("client_financial_001")

# 2. Convert to field mappings and rules
field_mappings = loader.convert_to_field_mappings(config)
rules = loader.convert_to_reconciliation_rules(config)

# 3. Create data adapters
source1_adapter = DatabaseAdapter(
    connection_string="postgresql://...",
    table_name="transactions"
)

source2_adapter = APIAdapter(
    base_url="https://api.gateway.com",
    endpoint="/transactions"
)

source3_adapter = DatabaseAdapter(
    connection_string="mongodb://...",
    collection_name="transactions"
)

# 4. Create reconciliation engine
engine = ReconciliationEngine(
    source1_adapter=source1_adapter,
    source2_adapter=source2_adapter,
    source3_adapter=source3_adapter,
    field_mappings=field_mappings,
    rules=rules
)

# 5. Run reconciliation
results, discrepancies = await engine.reconcile(
    job=reconciliation_job,
    batch_size=config.execution.batch_size
)

# 6. Process results
print(f"Matched: {len(results)}")
print(f"Discrepancies: {len(discrepancies)}")
```

**Option B: Using REST API**
```bash
# Create reconciliation job
curl -X POST http://localhost:8000/api/v1/reconciliation/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Daily Reconciliation",
    "client_id": "client_financial_001",
    "execution_mode": "incremental",
    "lookback_days": 7
  }'

# Check job status
curl http://localhost:8000/api/v1/reconciliation/jobs/{job_id}

# Get discrepancies
curl http://localhost:8000/api/v1/reconciliation/jobs/{job_id}/discrepancies
```

## Real-World Integration Examples

### Example 1: Financial Services Client

**Scenario:** Bank needs to reconcile transactions across Core Banking, Payment Gateway, and Accounting.

**Configuration File: `config/client_bank_001.yaml`**
```yaml
client:
  name: "ABC Bank"
  id: "client_bank_001"
  description: "Daily transaction reconciliation"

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
  
  - field_group: "currency"
    source1_field: "currency_code"
    source2_field: "currency"
    source3_field: "curr"
    match_type: "categorical"
    severity: "high"

matching_strategy:
  strategy_mode: "hierarchical"
  min_confidence_score: 0.95

data_sources:
  source1:
    name: "Core Banking System"
    type: "database"
    priority: 1
  source2:
    name: "Payment Gateway"
    type: "api"
    priority: 2
  source3:
    name: "Accounting System"
    type: "database"
    priority: 3
```

**Integration Code:**
```python
# bank_reconciliation.py
from src.core.client_config_loader import get_config_loader
from src.core.reconciliation_engine import ReconciliationEngine
from src.adapters.database_adapter import DatabaseAdapter
from src.adapters.api_adapter import APIAdapter

async def run_bank_reconciliation():
    # Load bank-specific configuration
    loader = get_config_loader()
    config = loader.load_config("client_bank_001")
    
    # Create adapters for bank's systems
    core_banking = DatabaseAdapter(
        connection_string=os.getenv("CORE_BANKING_URL"),
        table_name="transactions"
    )
    
    payment_gateway = APIAdapter(
        base_url=os.getenv("GATEWAY_URL"),
        endpoint="/api/v1/transactions",
        auth_token=os.getenv("GATEWAY_TOKEN")
    )
    
    accounting = DatabaseAdapter(
        connection_string=os.getenv("ACCOUNTING_URL"),
        table_name="ledger_entries"
    )
    
    # Convert config to engine objects
    field_mappings = loader.convert_to_field_mappings(config)
    rules = loader.convert_to_reconciliation_rules(config)
    
    # Create and run engine
    engine = ReconciliationEngine(
        source1_adapter=core_banking,
        source2_adapter=payment_gateway,
        source3_adapter=accounting,
        field_mappings=field_mappings,
        rules=rules
    )
    
    results, discrepancies = await engine.reconcile(job)
    
    return results, discrepancies
```

### Example 2: Retail Chain Client

**Scenario:** Retail chain needs to reconcile POS sales, payment processor, and inventory.

**Configuration File: `config/client_retail_001.yaml`**
```yaml
client:
  name: "XYZ Retail Chain"
  id: "client_retail_001"
  description: "POS transaction reconciliation"

matching_keys:
  # Composite key: receipt + store + terminal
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
  
  - field_group: "terminal_id"
    source1_field: "terminal"
    source2_field: "pos_terminal"
    source3_field: "terminal_number"
    match_type: "exact"
    is_primary: true

comparison_fields:
  - field_group: "total_amount"
    source1_field: "total"
    source2_field: "sale_amount"
    source3_field: "total_sale"
    match_type: "numeric"
    tolerance: 0.01
    severity: "critical"

matching_strategy:
  strategy_mode: "composite"  # All keys must match
  min_confidence_score: 0.98
```

**Integration Code:**
```python
# retail_reconciliation.py
async def run_retail_reconciliation():
    loader = get_config_loader()
    config = loader.load_config("client_retail_001")
    
    # Retail-specific adapters
    pos_system = DatabaseAdapter(
        connection_string=os.getenv("POS_DB_URL"),
        table_name="sales"
    )
    
    payment_processor = APIAdapter(
        base_url=os.getenv("PROCESSOR_URL"),
        endpoint="/transactions"
    )
    
    inventory = DatabaseAdapter(
        connection_string=os.getenv("INVENTORY_DB_URL"),
        table_name="sales_records"
    )
    
    # Same engine, different configuration!
    field_mappings = loader.convert_to_field_mappings(config)
    rules = loader.convert_to_reconciliation_rules(config)
    
    engine = ReconciliationEngine(
        source1_adapter=pos_system,
        source2_adapter=payment_processor,
        source3_adapter=inventory,
        field_mappings=field_mappings,
        rules=rules
    )
    
    results, discrepancies = await engine.reconcile(job)
    return results, discrepancies
```

## Key Benefits of This Approach

### 1. **No Code Changes Required**
- Each client just creates a YAML configuration file
- Same platform code works for all clients
- Add new clients without modifying the application

### 2. **Flexible Matching Logic**
- Each client defines their own matching keys
- Different match types per field (exact, fuzzy, numeric)
- Different matching strategies (hierarchical, composite, weighted)

### 3. **Source Independence**
- Platform supports multiple source types (DB, API, File, Cloud)
- Generic adapters handle different data sources
- Custom adapters for special cases

### 4. **Easy Maintenance**
- Configuration changes don't require code deployment
- Test configurations independently
- Version control for configurations

### 5. **Scalability**
- Add unlimited clients
- Each client has isolated configuration
- Parallel processing support

## Multi-Tenant Deployment

### Option 1: Shared Platform
```
┌─────────────────────────────────────────┐
│   Data Reconciliation Platform          │
│                                          │
│   config/                                │
│   ├── client_bank_001.yaml              │
│   ├── client_retail_001.yaml            │
│   ├── client_healthcare_001.yaml        │
│   └── client_logistics_001.yaml         │
│                                          │
│   All clients use same platform instance │
└─────────────────────────────────────────┘
```

### Option 2: Isolated Deployments
```
┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐
│  Platform        │  │  Platform        │  │  Platform        │
│  Instance 1      │  │  Instance 2      │  │  Instance 3      │
│                  │  │                  │  │                  │
│  Client A Config │  │  Client B Config │  │  Client C Config │
└──────────────────┘  └──────────────────┘  └──────────────────┘
```

## Troubleshooting Integration Issues

### Issue 1: Configuration Not Loading
```
Error: Configuration file not found for client 'client_001'
```
**Solution:** Ensure file exists as `config/client_001.yaml` or `config/client_client_001.yaml`

### Issue 2: Field Not Found in Source
```
Error: Field 'txn_id' not found in source1 data
```
**Solution:** Verify field names in your configuration match actual field names in data sources

### Issue 3: No Matches Found
```
Warning: 0 matches found, all records marked as discrepancies
```
**Solution:** 
- Check if matching keys are correct
- Verify data exists in all three sources
- Check match type (exact vs fuzzy)
- Review matching strategy

### Issue 4: Connection Failures
```
Error: Cannot connect to source1
```
**Solution:**
- Verify connection strings
- Check network connectivity
- Validate credentials
- Review firewall rules

## Best Practices

1. **Start Simple**: Begin with exact matching on primary keys
2. **Test Incrementally**: Test with small data sets first
3. **Monitor Performance**: Adjust batch_size and max_workers
4. **Version Configurations**: Use version control for config files
5. **Document Field Mappings**: Add descriptions to all fields
6. **Set Appropriate Tolerances**: Balance strictness vs flexibility
7. **Use Business Rules**: Automate common resolution patterns
8. **Regular Reviews**: Review and update configurations periodically

## Support and Next Steps

1. Review the [Client Configuration Guide](CLIENT_CONFIGURATION_GUIDE.md)
2. Check example configurations in `config/` directory
3. Run example scripts in `backend/scripts/example_usage.py`
4. Contact support for custom adapter development
5. Join community for best practices sharing

## Made with Bob