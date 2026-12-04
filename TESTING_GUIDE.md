# Testing Guide - Data Reconciliation Platform

## Overview

This guide shows you how to test the platform without a GUI using the REST API, command-line tools, and test scripts.

## Quick Test Options

### Option 1: API Testing with cURL (Fastest)
### Option 2: Python Test Script (Recommended)
### Option 3: Postman Collection
### Option 4: Unit Tests

---

## Option 1: API Testing with cURL

### Step 1: Start the Backend

```bash
# Install dependencies
cd backend
pip install -r requirements.txt

# Set environment variables
export OPENAI_API_KEY="your-key-here"
export DATABASE_URL="sqlite+aiosqlite:///./test.db"
export REDIS_URL="redis://localhost:6379/0"

# Run the backend
python src/main.py
```

The API will be available at `http://localhost:8000`

### Step 2: Test Health Endpoint

```bash
curl http://localhost:8000/api/health
```

Expected response:
```json
{
  "status": "healthy",
  "timestamp": "2026-06-26T03:30:00Z",
  "version": "1.0.0"
}
```

### Step 3: View API Documentation

Open in browser: `http://localhost:8000/api/docs`

This provides an interactive Swagger UI where you can test all endpoints.

### Step 4: Test Data Source Connection

```bash
curl -X POST http://localhost:8000/api/sources/test \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test Database",
    "type": "database",
    "connection": {
      "driver": "sqlite",
      "database": "test.db"
    }
  }'
```

### Step 5: Create a Reconciliation Job

```bash
curl -X POST http://localhost:8000/api/reconciliation/jobs \
  -H "Content-Type: application/json" \
  -d @test_data/sample_job.json
```

---

## Option 2: Python Test Script (Recommended)

I'll create a comprehensive test script for you:

### Run the Test Script

```bash
cd backend
python scripts/test_platform.py
```

This script will:
1. Test all API endpoints
2. Create sample data sources
3. Run a reconciliation job
4. Display results

---

## Option 3: Using Postman

### Import Collection

1. Open Postman
2. Import the collection: `postman/reconciliation-platform.json`
3. Set environment variables:
   - `base_url`: `http://localhost:8000`
   - `api_key`: Your API key

### Test Sequence

1. **Health Check** → GET `/api/health`
2. **Create Job** → POST `/api/reconciliation/jobs`
3. **Get Job Status** → GET `/api/reconciliation/jobs/{job_id}`
4. **Get Results** → GET `/api/reconciliation/jobs/{job_id}/results`

---

## Option 4: Unit Tests

### Run All Tests

```bash
cd backend
pytest tests/ -v --cov=src
```

### Run Specific Test Categories

```bash
# Test adapters
pytest tests/test_adapters.py -v

# Test reconciliation engine
pytest tests/test_reconciliation_engine.py -v

# Test matching engine
pytest tests/test_matching_engine.py -v

# Test API endpoints
pytest tests/test_api.py -v
```

---

## Sample Test Data

### Create Test Data Files

Create `test_data/source1.csv`:
```csv
id,date,amount,status
1,2026-01-01,100.00,completed
2,2026-01-02,200.50,completed
3,2026-01-03,150.75,pending
```

Create `test_data/source2.csv`:
```csv
txn_id,timestamp,transaction_amount,transaction_status
1,2026-01-01,100.00,SUCCESS
2,2026-01-02,200.50,SUCCESS
3,2026-01-03,150.80,PENDING
```

Create `test_data/source3.csv`:
```csv
id,date,amt,state
1,2026-01-01,100.00,COMPLETE
2,2026-01-02,200.50,COMPLETE
3,2026-01-03,150.75,PENDING
```

### Test Configuration

Create `test_data/test_config.yaml`:
```yaml
client:
  name: "Test Client"

sources:
  primary:
    type: "file"
    connection:
      type: "local"
      path: "test_data/source1.csv"
    file_config:
      format: "csv"
    key_fields: ["id"]
    compare_fields:
      - name: "amount"
        type: "decimal"
      - name: "status"
        type: "string"

  secondary:
    type: "file"
    connection:
      type: "local"
      path: "test_data/source2.csv"
    file_config:
      format: "csv"
    key_fields: ["txn_id"]
    compare_fields:
      - name: "transaction_amount"
        type: "decimal"
      - name: "transaction_status"
        type: "string"

  tertiary:
    type: "file"
    connection:
      type: "local"
      path: "test_data/source3.csv"
    file_config:
      format: "csv"
    key_fields: ["id"]
    compare_fields:
      - name: "amt"
        type: "decimal"
      - name: "state"
        type: "string"

mapping:
  field_mappings:
    - field_group: "id"
      source1_field: "id"
      source2_field: "txn_id"
      source3_field: "id"
      match_type: "exact"
      is_key: true
    
    - field_group: "amount"
      source1_field: "amount"
      source2_field: "transaction_amount"
      source3_field: "amt"
      match_type: "numeric"
      tolerance: 0.01

reconciliation_rules:
  - name: "Amount Mismatch"
    type: "threshold"
    condition: "abs(source1.amount - source2.amount) > 0.01"
    severity: "high"
    auto_resolve: false
```

---

## Expected Test Results

### Successful Reconciliation

```json
{
  "job_id": "123e4567-e89b-12d3-a456-426614174000",
  "status": "completed",
  "total_records": 3,
  "matched_records": 2,
  "discrepancies_found": 1,
  "match_rate": 0.67,
  "processing_time_seconds": 1.23,
  "discrepancies": [
    {
      "type": "value_mismatch",
      "severity": "high",
      "key_values": {"id": "3"},
      "mismatched_fields": [
        {
          "field": "amount",
          "source1_value": 150.75,
          "source2_value": 150.80,
          "source3_value": 150.75,
          "difference": 0.05
        }
      ]
    }
  ]
}
```

---

## Troubleshooting

### Backend Won't Start

**Issue**: Import errors
```bash
# Solution: Install dependencies
pip install -r requirements.txt
```

**Issue**: Database connection error
```bash
# Solution: Use SQLite for testing
export DATABASE_URL="sqlite+aiosqlite:///./test.db"
```

### API Returns 500 Error

**Check logs**:
```bash
# View backend logs
tail -f logs/app.log

# Or if running in Docker
docker-compose logs -f backend
```

### No Data Returned

**Verify test data exists**:
```bash
ls -la test_data/
cat test_data/source1.csv
```

---

## Performance Testing

### Load Test with Apache Bench

```bash
# Test health endpoint
ab -n 1000 -c 10 http://localhost:8000/api/health

# Test reconciliation endpoint
ab -n 100 -c 5 -p test_data/sample_job.json \
   -T application/json \
   http://localhost:8000/api/reconciliation/jobs
```

### Expected Performance

- Health check: <10ms
- Job creation: <100ms
- Reconciliation (1000 records): <5s
- Reconciliation (100k records): <60s

---

## Next Steps

1. **Start with Option 2** (Python test script) - easiest way to validate
2. **Use Swagger UI** at `/api/docs` for interactive testing
3. **Run unit tests** to verify all components
4. **Create your own test data** based on your use case
5. **Test with real data sources** once basics work

---

## Getting Help

If you encounter issues:

1. Check logs: `logs/app.log`
2. Verify configuration: `config/test_config.yaml`
3. Test individual components: `pytest tests/test_<component>.py -v`
4. Review API docs: `http://localhost:8000/api/docs`

---

**Note**: The GUI (frontend) is optional. The platform is fully functional via API and can be integrated into any existing system or workflow.