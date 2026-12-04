import sys
sys.path.insert(0, 'backend/src')
sys.path.insert(0, 'backend')

from agents.schema_discovery_agent import (
    _read_sample, _infer_match_type, _fill_missing_comparison_fields
)
from core.client_config_loader import MatchingKeyConfig, ComparisonFieldConfig

schemas = [_read_sample(f'test_data/source{i}.csv') for i in range(1, 4)]

# Test _infer_match_type for each candidate
groups = [
    ('account_number', 'acct_num',          'account_ref'),
    ('merchant',       'merchant_name',      'merchant_desc'),
    ('status',         'transaction_status', 'status_code'),
    ('txn_date',       'transaction_date',   'trans_date'),
    ('amount',         'transaction_amount', 'amt'),
]
print("=== _infer_match_type ===")
for t in groups:
    mt, tol, sim = _infer_match_type(t, schemas)
    print(f"  {t[0]:20s}  match_type={mt:12s}  tol={tol}  sim={sim}")

# Test _fill_missing_comparison_fields with only 'amount' pre-existing
matching_keys = [
    MatchingKeyConfig(field_group='transaction_id', source1_field='transaction_id',
                      source2_field='txn_id', source3_field='trans_id',
                      match_type='exact', is_primary=True)
]
comparison_fields = [
    ComparisonFieldConfig(field_group='amount', source1_field='amount',
                          source2_field='transaction_amount', source3_field='amt',
                          match_type='numeric', severity='critical', tolerance=0.01)
]

print()
print("=== _fill_missing_comparison_fields ===")
filled = _fill_missing_comparison_fields(comparison_fields, matching_keys, schemas)
for f in filled:
    print(f"  [{f.match_type:12s}/{f.severity:8s}] {f.field_group}: "
          f"{f.source1_field} / {f.source2_field} / {f.source3_field}")
