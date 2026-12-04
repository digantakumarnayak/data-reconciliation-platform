# How to Run Tests - Step by Step

## ⚠️ IMPORTANT: You Are Currently Here
`C:\Users\ARUNAVACHAKROBORTY`

## You Need to Go Here
`C:\Users\ARUNAVACHAKROBORTY\OneDrive - IBM\Documents\BOB WORK\backend`

## 🚀 COPY & PASTE THESE COMMANDS (All at Once)

```powershell
cd "C:\Users\ARUNAVACHAKROBORTY\OneDrive - IBM\Documents\BOB WORK\backend"
pip install fastapi uvicorn pydantic pydantic-settings rapidfuzz numpy python-dateutil
python scripts\test_platform.py
```

## Step-by-Step (If Above Doesn't Work)

### Step 1: Navigate to Project Directory
```powershell
cd "C:\Users\ARUNAVACHAKROBORTY\OneDrive - IBM\Documents\BOB WORK"
```

### Step 2: Go to Backend Folder
```powershell
cd backend
```

### Step 3: Verify You're in the Right Place
```powershell
dir
```
You should see: `scripts`, `src`, `requirements.txt`

### Step 4: Install Packages
```powershell
pip install fastapi uvicorn pydantic pydantic-settings rapidfuzz numpy python-dateutil
```

### Step 5: Run Tests
```powershell
python scripts\test_platform.py
```

## Expected Output

You should see:
```
======================================================================
  Data Reconciliation Platform - Test Suite
======================================================================
Started at: 2026-06-26 15:30:00

======================================================================
  Testing Data Adapters
======================================================================
✅ Connection successful
✅ Data fetch successful
✅ Record count correct
✅ Schema retrieval successful
✅ Adapter tests passed!

... (more test results)

======================================================================
  Test Summary
======================================================================
📊 Overall Results:
   Adapters: ✅ PASSED
   Matching: ✅ PASSED
   Fuzzy: ✅ PASSED
   Numeric: ✅ PASSED

🎯 Total: 4/4 test suites passed
✅ 🎉 All tests passed! Platform is working correctly.
```

## Troubleshooting

### If you get "python: command not found"
Try:
```bash
python3 scripts/test_platform.py
```

### If you get "pip: command not found"
Try:
```bash
python -m pip install fastapi uvicorn pydantic pydantic-settings rapidfuzz numpy python-dateutil
```

### If you get import errors
Make sure you're in the backend directory:
```bash
pwd  # Should show: .../BOB WORK/backend
```

### If you get "No module named 'src'"
The script automatically adds the parent directory to the path, but if it fails:
```bash
# Set PYTHONPATH
set PYTHONPATH=%PYTHONPATH%;c:/Users/ARUNAVACHAKROBORTY/OneDrive - IBM/Documents/BOB WORK/backend
python scripts/test_platform.py
```

## What Gets Tested

✅ **Data Adapters** - Connection, fetching, counting, schema
✅ **Matching Engine** - Three-way comparison, discrepancy detection
✅ **Fuzzy Matching** - Handles typos and variations
✅ **Numeric Matching** - Tolerance-based comparison

## Alternative: Quick Python Test

If the script doesn't work, try this simple test:

```bash
cd backend
python
```

Then in Python:
```python
# Test imports
from src.models.reconciliation import MatchType, FieldMapping
from src.core.matching_engine import MatchingEngine

# Create a simple mapping
mapping = FieldMapping(
    field_group="test",
    source1_field="value1",
    source2_field="value2", 
    source3_field="value3",
    match_type=MatchType.EXACT,
    is_key=True
)

print("✅ Platform imports working!")
print(f"Mapping created: {mapping.field_group}")
```

If this works, the platform is installed correctly!

## Next Steps After Tests Pass

1. Review architecture: Open `ARCHITECTURE.md`
2. Configure for client: Edit `config/example.client.yaml`
3. Deploy: Use `docker-compose.yml`

## Need Help?

- Check `TESTING_GUIDE.md` for more options
- Check `QUICK_START.md` for alternatives
- Review `PROJECT_SUMMARY.md` for overview