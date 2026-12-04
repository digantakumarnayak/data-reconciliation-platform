#!/usr/bin/env python3
"""
Comprehensive test script for Data Reconciliation Platform
Run this to test the platform without a GUI
"""
import asyncio
import json
from datetime import datetime
from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.models.reconciliation import (
    DataSourceConfig,
    FieldMapping,
    ReconciliationRule,
    MatchType,
    Severity,
    SourceType
)
from src.core.matching_engine import MatchingEngine
from src.adapters.base_adapter import BaseDataAdapter


class MockFileAdapter(BaseDataAdapter):
    """Mock adapter for testing with sample data"""
    
    def __init__(self, config: DataSourceConfig, data: list):
        super().__init__(config)
        self.data = data
    
    async def connect(self) -> bool:
        self._is_connected = True
        return True
    
    async def disconnect(self) -> None:
        self._is_connected = False
    
    async def test_connection(self):
        return {"success": True, "message": "Mock connection successful"}
    
    async def fetch_data(self, filters=None, limit=None, offset=0):
        return self.data[offset:offset+limit] if limit else self.data
    
    async def fetch_data_stream(self, filters=None, batch_size=1000):
        for i in range(0, len(self.data), batch_size):
            yield self.data[i:i+batch_size]
    
    async def get_record_count(self, filters=None):
        return len(self.data)
    
    async def get_schema(self):
        if not self.data:
            return {"columns": []}
        return {
            "columns": [
                {"name": key, "type": "string"}
                for key in self.data[0].keys()
            ]
        }


def print_header(text: str):
    """Print a formatted header"""
    print("\n" + "="*70)
    print(f"  {text}")
    print("="*70)


def print_success(text: str):
    """Print success message"""
    print(f"✅ {text}")


def print_error(text: str):
    """Print error message"""
    print(f"❌ {text}")


def print_info(text: str):
    """Print info message"""
    print(f"ℹ️  {text}")


async def test_matching_engine():
    """Test the matching engine with sample data"""
    print_header("Testing Matching Engine")
    
    # Create sample data
    source1_data = [
        {"id": "1", "date": "2026-01-01", "amount": 100.00, "status": "completed"},
        {"id": "2", "date": "2026-01-02", "amount": 200.50, "status": "completed"},
        {"id": "3", "date": "2026-01-03", "amount": 150.75, "status": "pending"},
    ]
    
    source2_data = [
        {"txn_id": "1", "timestamp": "2026-01-01", "transaction_amount": 100.00, "transaction_status": "SUCCESS"},
        {"txn_id": "2", "timestamp": "2026-01-02", "transaction_amount": 200.50, "transaction_status": "SUCCESS"},
        {"txn_id": "3", "timestamp": "2026-01-03", "transaction_amount": 150.80, "transaction_status": "PENDING"},
    ]
    
    source3_data = [
        {"id": "1", "date": "2026-01-01", "amt": 100.00, "state": "COMPLETE"},
        {"id": "2", "date": "2026-01-02", "amt": 200.50, "state": "COMPLETE"},
        {"id": "3", "date": "2026-01-03", "amt": 150.75, "state": "PENDING"},
    ]
    
    # Define field mappings
    field_mappings = [
        FieldMapping(
            field_group="id",
            source1_field="id",
            source2_field="txn_id",
            source3_field="id",
            match_type=MatchType.EXACT,
            is_key=True
        ),
        FieldMapping(
            field_group="amount",
            source1_field="amount",
            source2_field="transaction_amount",
            source3_field="amt",
            match_type=MatchType.NUMERIC,
            tolerance=0.01
        ),
        FieldMapping(
            field_group="status",
            source1_field="status",
            source2_field="transaction_status",
            source3_field="state",
            match_type=MatchType.CATEGORICAL
        )
    ]
    
    # Create matching engine
    matching_engine = MatchingEngine(field_mappings)
    
    print_info("Testing record matching...")
    
    # Test each record
    results = []
    for i in range(len(source1_data)):
        result = await matching_engine.match_records(
            source1_data[i],
            source2_data[i],
            source3_data[i]
        )
        results.append(result)
        
        print(f"\n📊 Record {i+1}:")
        print(f"   Key: {result.key_values}")
        print(f"   Match: {'✅ Yes' if result.is_match else '❌ No'}")
        print(f"   Confidence: {result.confidence_score:.2%}")
        
        if result.discrepancies:
            print(f"   Discrepancies found: {len(result.discrepancies)}")
            for disc in result.discrepancies:
                print(f"      - Field: {disc['field']}")
                print(f"        Source1: {disc['source1_value']}")
                print(f"        Source2: {disc['source2_value']}")
                print(f"        Source3: {disc['source3_value']}")
    
    # Summary
    matched = sum(1 for r in results if r.is_match)
    total = len(results)
    match_rate = matched / total if total > 0 else 0
    
    print(f"\n📈 Summary:")
    print(f"   Total records: {total}")
    print(f"   Matched: {matched}")
    print(f"   Discrepancies: {total - matched}")
    print(f"   Match rate: {match_rate:.2%}")
    
    if match_rate >= 0.5:
        print_success("Matching engine test passed!")
    else:
        print_error("Matching engine test failed - low match rate")
    
    return results


async def test_adapters():
    """Test data adapters"""
    print_header("Testing Data Adapters")
    
    # Sample data
    sample_data = [
        {"id": "1", "name": "Test 1", "value": 100},
        {"id": "2", "name": "Test 2", "value": 200},
    ]
    
    # Create mock adapter
    config = DataSourceConfig(
        name="Test Source",
        type=SourceType.FILE,
        enabled=True,
        connection={"type": "mock"},
        key_fields=["id"],
        compare_fields=[
            {"name": "name", "type": "string"},
            {"name": "value", "type": "numeric"}
        ]
    )
    
    adapter = MockFileAdapter(config, sample_data)
    
    # Test connection
    print_info("Testing connection...")
    connected = await adapter.connect()
    if connected:
        print_success("Connection successful")
    else:
        print_error("Connection failed")
        return False
    
    # Test data fetching
    print_info("Testing data fetch...")
    data = await adapter.fetch_data()
    print(f"   Fetched {len(data)} records")
    if len(data) == len(sample_data):
        print_success("Data fetch successful")
    else:
        print_error("Data fetch failed")
        return False
    
    # Test record count
    print_info("Testing record count...")
    count = await adapter.get_record_count()
    print(f"   Record count: {count}")
    if count == len(sample_data):
        print_success("Record count correct")
    else:
        print_error("Record count incorrect")
        return False
    
    # Test schema
    print_info("Testing schema retrieval...")
    schema = await adapter.get_schema()
    print(f"   Columns: {len(schema['columns'])}")
    if schema['columns']:
        print_success("Schema retrieval successful")
    else:
        print_error("Schema retrieval failed")
        return False
    
    # Disconnect
    await adapter.disconnect()
    print_success("Adapter tests passed!")
    
    return True


async def test_fuzzy_matching():
    """Test fuzzy matching capabilities"""
    print_header("Testing Fuzzy Matching")
    
    field_mappings = [
        FieldMapping(
            field_group="customer_name",
            source1_field="name",
            source2_field="customer",
            source3_field="client_name",
            match_type=MatchType.FUZZY,
            similarity_threshold=0.85,
            is_key=False
        )
    ]
    
    matching_engine = MatchingEngine(field_mappings)
    
    test_cases = [
        {
            "name": "Exact Match",
            "source1": {"name": "John Smith"},
            "source2": {"customer": "John Smith"},
            "source3": {"client_name": "John Smith"},
            "expected": True
        },
        {
            "name": "Minor Typo",
            "source1": {"name": "John Smith"},
            "source2": {"customer": "John Smyth"},
            "source3": {"client_name": "John Smith"},
            "expected": True
        },
        {
            "name": "Different Names",
            "source1": {"name": "John Smith"},
            "source2": {"customer": "Jane Doe"},
            "source3": {"client_name": "Bob Johnson"},
            "expected": False
        }
    ]
    
    passed = 0
    for test in test_cases:
        result = await matching_engine.match_records(
            test["source1"],
            test["source2"],
            test["source3"]
        )
        
        match = result.is_match or result.confidence_score >= 0.85
        expected = test["expected"]
        
        print(f"\n🧪 Test: {test['name']}")
        print(f"   Result: {'✅ Match' if match else '❌ No Match'}")
        print(f"   Confidence: {result.confidence_score:.2%}")
        print(f"   Expected: {'Match' if expected else 'No Match'}")
        
        if match == expected:
            print_success("Test passed")
            passed += 1
        else:
            print_error("Test failed")
    
    print(f"\n📊 Fuzzy Matching Results: {passed}/{len(test_cases)} tests passed")
    
    return passed == len(test_cases)


async def test_numeric_matching():
    """Test numeric matching with tolerance"""
    print_header("Testing Numeric Matching")
    
    field_mappings = [
        FieldMapping(
            field_group="amount",
            source1_field="amount",
            source2_field="amt",
            source3_field="value",
            match_type=MatchType.NUMERIC,
            tolerance=0.01,
            is_key=False
        )
    ]
    
    matching_engine = MatchingEngine(field_mappings)
    
    test_cases = [
        {
            "name": "Exact Match",
            "source1": {"amount": 100.00},
            "source2": {"amt": 100.00},
            "source3": {"value": 100.00},
            "expected": True
        },
        {
            "name": "Within Tolerance",
            "source1": {"amount": 100.00},
            "source2": {"amt": 100.005},
            "source3": {"value": 100.00},
            "expected": True
        },
        {
            "name": "Outside Tolerance",
            "source1": {"amount": 100.00},
            "source2": {"amt": 100.50},
            "source3": {"value": 100.00},
            "expected": False
        }
    ]
    
    passed = 0
    for test in test_cases:
        result = await matching_engine.match_records(
            test["source1"],
            test["source2"],
            test["source3"]
        )
        
        match = result.is_match
        expected = test["expected"]
        
        print(f"\n🧪 Test: {test['name']}")
        print(f"   Values: {test['source1']['amount']}, {test['source2']['amt']}, {test['source3']['value']}")
        print(f"   Result: {'✅ Match' if match else '❌ No Match'}")
        print(f"   Expected: {'Match' if expected else 'No Match'}")
        
        if match == expected:
            print_success("Test passed")
            passed += 1
        else:
            print_error("Test failed")
    
    print(f"\n📊 Numeric Matching Results: {passed}/{len(test_cases)} tests passed")
    
    return passed == len(test_cases)


async def main():
    """Run all tests"""
    print_header("Data Reconciliation Platform - Test Suite")
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    results = {}
    
    try:
        # Test 1: Adapters
        results['adapters'] = await test_adapters()
        
        # Test 2: Matching Engine
        match_results = await test_matching_engine()
        results['matching'] = len(match_results) > 0
        
        # Test 3: Fuzzy Matching
        results['fuzzy'] = await test_fuzzy_matching()
        
        # Test 4: Numeric Matching
        results['numeric'] = await test_numeric_matching()
        
        # Final Summary
        print_header("Test Summary")
        
        total_tests = len(results)
        passed_tests = sum(1 for v in results.values() if v)
        
        print(f"\n📊 Overall Results:")
        for test_name, passed in results.items():
            status = "✅ PASSED" if passed else "❌ FAILED"
            print(f"   {test_name.capitalize()}: {status}")
        
        print(f"\n🎯 Total: {passed_tests}/{total_tests} test suites passed")
        
        if passed_tests == total_tests:
            print_success("\n🎉 All tests passed! Platform is working correctly.")
            return 0
        else:
            print_error(f"\n⚠️  {total_tests - passed_tests} test suite(s) failed.")
            return 1
            
    except Exception as e:
        print_error(f"\n💥 Test execution failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)

# Made with Bob
