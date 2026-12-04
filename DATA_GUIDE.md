# Understanding the Test Data

## 📊 Where is the Test Data?

The test script ([`backend/scripts/test_platform.py`](backend/scripts/test_platform.py)) uses **mock data** embedded directly in the code. Here's what it looks like:

## Sample Data Used in Tests

### Source 1 (Primary) - Lines 88-92 in test_platform.py

```python
source1_data = [
    {"id": "1", "date": "2026-01-01", "amount": 100.00, "status": "completed"},
    {"id": "2", "date": "2026-01-02", "amount": 200.50, "status": "completed"},
    {"id": "3", "date": "2026-01-03", "amount": 150.75, "status": "pending"},
]
```

**This represents:** Payment gateway transactions

### Source 2 (Secondary) - Lines 94-98 in test_platform.py

```python
source2_data = [
    {"txn_id": "1", "timestamp": "2026-01-01", "transaction_amount": 100.00, "transaction_status": "SUCCESS"},
    {"txn_id": "2", "timestamp": "2026-01-02", "transaction_amount": 200.50, "transaction_status": "SUCCESS"},
    {"txn_id": "3", "timestamp": "2026-01-03", "transaction_amount": 150.80, "transaction_status": "PENDING"},
]
```

**This represents:** Bank API data (note: amount for ID 3 is different - 150.80 vs 150.75)

### Source 3 (Tertiary) - Lines 100-104 in test_platform.py

```python
source3_data = [
    {"id": "1", "date": "2026-01-01", "amt": 100.00, "state": "COMPLETE"},
    {"id": "2", "date": "2026-01-02", "amt": 200.50, "state": "COMPLETE"},
    {"id": "3", "date": "2026-01-03", "amt": 150.75, "state": "PENDING"},
]
```

**This represents:** Accounting system export

## 🔍 What the Test Demonstrates

### Record 1 & 2: Perfect Match ✅
All three sources have matching data:
- ID: 1, Amount: 100.00, Status: completed/SUCCESS/COMPLETE
- ID: 2, Amount: 200.50, Status: completed/SUCCESS/COMPLETE

### Record 3: Discrepancy Found ❌
- **Source 1**: amount = 150.75
- **Source 2**: amount = 150.80 (0.05 difference!)
- **Source 3**: amount = 150.75

**Result:** The platform detects this 5-cent discrepancy!

## 📝 How to View the Data

### Option 1: Open the Test Script

```powershell
# Open in VS Code
code "C:\Users\ARUNAVACHAKROBORTY\OneDrive - IBM\Documents\BOB WORK\backend\scripts\test_platform.py"
```

Look at lines 88-104 to see the sample data.

### Option 2: Print the Data

Add this to the test script or run in Python:

```python
# In Python console
import sys
sys.path.insert(0, r"C:\Users\ARUNAVACHAKROBORTY\OneDrive - IBM\Documents\BOB WORK\backend")

# Sample data
source1 = [
    {"id": "1", "date": "2026-01-01", "amount": 100.00, "status": "completed"},
    {"id": "2", "date": "2026-01-02", "amount": 200.50, "status": "completed"},
    {"id": "3", "date": "2026-01-03", "amount": 150.75, "status": "pending"},
]

# Print it
import json
print(json.dumps(source1, indent=2))
```

### Option 3: Create CSV Files

Create these files to visualize the data:

**File: test_data/source1.csv**
```csv
id,date,amount,status
1,2026-01-01,100.00,completed
2,2026-01-02,200.50,completed
3,2026-01-03,150.75,pending
```

**File: test_data/source2.csv**
```csv
txn_id,timestamp,transaction_amount,transaction_status
1,2026-01-01,100.00,SUCCESS
2,2026-01-02,200.50,SUCCESS
3,2026-01-03,150.80,PENDING
```

**File: test_data/source3.csv**
```csv
id,date,amt,state
1,2026-01-01,100.00,COMPLETE
2,2026-01-02,200.50,COMPLETE
3,2026-01-03,150.75,PENDING
```

## 🎯 Understanding the Reconciliation

### Field Mappings (Lines 107-131 in test_platform.py)

The platform knows how to match fields across sources:

```python
field_mappings = [
    # ID field mapping
    {
        "source1": "id",
        "source2": "txn_id", 
        "source3": "id"
    },
    # Amount field mapping
    {
        "source1": "amount",
        "source2": "transaction_amount",
        "source3": "amt"
    },
    # Status field mapping
    {
        "source1": "status",
        "source2": "transaction_status",
        "source3": "state"
    }
]
```

## 📊 Expected Test Output

```
======================================================================
  Testing Matching Engine
======================================================================

📊 Record 1:
   Key: {'id': '1'}
   Match: ✅ Yes
   Confidence: 100.00%

📊 Record 2:
   Key: {'id': '2'}
   Match: ✅ Yes
   Confidence: 100.00%

📊 Record 3:
   Key: {'id': '3'}
   Match: ❌ No
   Confidence: 66.67%
   Discrepancies found: 1
      - Field: amount
        Source1: 150.75
        Source2: 150.80  ← 5 cent difference!
        Source3: 150.75

📈 Summary:
   Total records: 3
   Matched: 2
   Discrepancies: 1
   Match rate: 66.67%
```

## 🔧 How to Use Your Own Data

### For Testing with Real Data

1. **Create CSV files** (as shown above)
2. **Update the test script** to read from files instead of using mock data
3. **Or configure** [`config/example.client.yaml`](config/example.client.yaml) with your actual data sources

### For Production Use

The platform connects to **real data sources**:
- **Databases**: PostgreSQL, MySQL, SQL Server, Oracle
- **APIs**: REST, GraphQL, SOAP
- **Files**: CSV, Excel, JSON, XML, Parquet
- **Cloud Storage**: S3, Azure Blob, Google Cloud Storage

Configure in [`config/example.client.yaml`](config/example.client.yaml):

```yaml
sources:
  primary:
    type: "database"
    connection:
      driver: "postgresql"
      host: "your-db-host.com"
      database: "production"
      # ... your connection details
```

## 💡 Key Takeaway

**The test uses embedded mock data** to demonstrate the platform's capabilities without requiring:
- Database connections
- API credentials
- External files
- Network access

This makes it easy to validate the core reconciliation logic works correctly!

## 📚 Next Steps

1. **Run the test** to see it work with mock data
2. **Review** [`config/example.client.yaml`](config/example.client.yaml) to see how to configure real sources
3. **Read** [`docs/implementation-guide.md`](docs/implementation-guide.md) for connecting to actual data sources
4. **Deploy** with real client data using the configuration system

---

**The mock data is intentionally simple to clearly demonstrate the three-way reconciliation concept!**