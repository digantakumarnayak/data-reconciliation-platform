import sys
sys.path.insert(0, 'backend/src')
sys.path.insert(0, 'backend')

from agents.schema_discovery_agent import (
    _read_sample, _key_cardinality, _three_way_overlap_ratio, _values_overlap
)
from core.client_config_loader import MatchingKeyConfig, ComparisonFieldConfig

schemas = [_read_sample(f'test_data/source{i}.csv') for i in range(1, 4)]

def cf_score(f, schemas):
    cols = (f.source1_field, f.source2_field, f.source3_field)
    card = min(
        len({str(r[c]) for r in rows if c in r and r[c]})
        for c, (_, rows) in zip(cols, schemas)
    )
    ratio = _three_way_overlap_ratio(cols, schemas)
    return card, ratio

def mk_score(k, schemas):
    card = _key_cardinality(k, schemas)
    ratio = _three_way_overlap_ratio(
        (k.source1_field, k.source2_field, k.source3_field), schemas
    )
    return card, ratio

acct = MatchingKeyConfig(
    field_group='account_number', source1_field='account_number',
    source2_field='acct_num', source3_field='account_ref',
    match_type='exact', is_primary=True
)
txn = ComparisonFieldConfig(
    field_group='transaction_id', source1_field='transaction_id',
    source2_field='txn_id', source3_field='trans_id',
    match_type='categorical', severity='medium'
)

print(f"account_number mk_score : {mk_score(acct, schemas)}")
print(f"transaction_id cf_score : {cf_score(txn, schemas)}")
print(f"txn > acct? : {cf_score(txn, schemas) > mk_score(acct, schemas)}")

# Check value sets
for col, (_, rows) in zip(['transaction_id','txn_id','trans_id'], schemas):
    vals = {str(r[col]) for r in rows if col in r and r[col]}
    print(f"  {col}: {sorted(vals)}")
