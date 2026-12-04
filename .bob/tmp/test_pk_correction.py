import sys
sys.path.insert(0, 'backend/src')
sys.path.insert(0, 'backend')

from agents.schema_discovery_agent import _read_sample, _correct_primary_key_choice
from core.client_config_loader import MatchingKeyConfig, ComparisonFieldConfig

schemas = [_read_sample(f'test_data/source{i}.csv') for i in range(1, 4)]

# Simulate the exact bad LLM output from this run:
# - account_number as sole primary matching key
# - transaction_id incorrectly placed in comparison_fields
matching_keys = [
    MatchingKeyConfig(
        field_group='account_number', source1_field='account_number',
        source2_field='acct_num', source3_field='account_ref',
        match_type='exact', is_primary=True, description='Account number'
    )
]
comparison_fields = [
    ComparisonFieldConfig(
        field_group='amount', source1_field='amount',
        source2_field='transaction_amount', source3_field='amt',
        match_type='numeric', severity='critical', tolerance=0.01
    ),
    ComparisonFieldConfig(
        field_group='status', source1_field='status',
        source2_field='transaction_status', source3_field='status_code',
        match_type='categorical', severity='medium'
    ),
    ComparisonFieldConfig(
        field_group='transaction_id', source1_field='transaction_id',
        source2_field='txn_id', source3_field='trans_id',
        match_type='categorical', severity='medium',
        description='Auto-detected: transaction_id / txn_id / trans_id'
    ),
]

print("=== BEFORE correction ===")
for k in matching_keys:
    print(f"  MATCH KEY [{k.match_type}] {k.field_group} is_primary={k.is_primary}")
for f in comparison_fields:
    print(f"  CMP FIELD [{f.match_type}] {f.field_group}")

result = _correct_primary_key_choice(matching_keys, comparison_fields, schemas)
if result is None:
    print("\nNo correction needed")
else:
    new_mks, new_cfs = result
    print("\n=== AFTER correction ===")
    for k in new_mks:
        print(f"  MATCH KEY [{k.match_type}] {k.field_group} is_primary={k.is_primary}")
    for f in new_cfs:
        print(f"  CMP FIELD [{f.match_type}] {f.field_group}")
