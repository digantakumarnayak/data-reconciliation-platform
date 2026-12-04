import sys, logging
logging.basicConfig(level=logging.DEBUG)
sys.path.insert(0, 'backend/src')
sys.path.insert(0, 'backend')

from agents.schema_discovery_agent import (
    _read_sample, _SCORING_ROWS,
    _correct_primary_key_choice,
    _fill_missing_comparison_fields,
)
from core.client_config_loader import MatchingKeyConfig, ComparisonFieldConfig

# scoring_schemas = 30 rows (used by correction)
scoring_schemas = [_read_sample(f'test_data/source{i}.csv', n=_SCORING_ROWS) for i in range(1, 4)]

# Exact LLM output from this run
matching_keys = [
    MatchingKeyConfig(field_group='account_number',
        source1_field='account_number', source2_field='acct_num', source3_field='account_ref',
        match_type='exact', is_primary=True, description='Account number')
]
comparison_fields_raw = [
    ComparisonFieldConfig(field_group='amount',
        source1_field='amount', source2_field='transaction_amount', source3_field='amt',
        match_type='numeric', severity='critical', tolerance=0.01),
    ComparisonFieldConfig(field_group='status',
        source1_field='status', source2_field='transaction_status', source3_field='status_code',
        match_type='exact', severity='high'),
    ComparisonFieldConfig(field_group='merchant',
        source1_field='merchant', source2_field='merchant_name', source3_field='merchant_desc',
        match_type='categorical', severity='medium'),
]

print("=== Step 1: fill missing comparison fields ===")
comparison_fields = _fill_missing_comparison_fields(comparison_fields_raw, matching_keys, scoring_schemas)
for f in comparison_fields:
    print(f"  [{f.match_type}] {f.field_group}: {f.source1_field}/{f.source2_field}/{f.source3_field}")

print()
print("=== Step 2: _correct_primary_key_choice ===")

# manually score each cf candidate
def cf_score(f):
    cols = (f.source1_field, f.source2_field, f.source3_field)
    card = min(
        len({str(r[c]) for r in rows if c in r and r[c]})
        for c, (_, rows) in zip(cols, scoring_schemas)
    )
    from agents.schema_discovery_agent import _three_way_overlap_ratio
    ratio = _three_way_overlap_ratio(cols, scoring_schemas)
    dupes = sum(
        len([r[c] for r in rows if r.get(c)]) - len({r[c] for r in rows if r.get(c)})
        for c, (_, rows) in zip(cols, scoring_schemas)
    )
    return card, ratio, -dupes

from agents.schema_discovery_agent import _key_cardinality, _three_way_overlap_ratio
def mk_score(k):
    card = _key_cardinality(k, scoring_schemas)
    ratio = _three_way_overlap_ratio(
        (k.source1_field, k.source2_field, k.source3_field), scoring_schemas)
    dupes = sum(
        len([r[c] for r in rows if r.get(c)]) - len({r[c] for r in rows if r.get(c)})
        for c, (_, rows) in zip(
            (k.source1_field, k.source2_field, k.source3_field), scoring_schemas)
    )
    return card, ratio, -dupes

primary = matching_keys[0]
ps = mk_score(primary)
print(f"Primary '{primary.field_group}' score: {ps}")
print()
for f in comparison_fields:
    s = cf_score(f)
    beats = s > ps
    print(f"  cf '{f.field_group}' score={s}  beats_primary={beats}")

print()
result = _correct_primary_key_choice(matching_keys, comparison_fields, scoring_schemas)
if result is None:
    print("_correct_primary_key_choice returned None — NO correction")
else:
    new_mks, new_cfs = result
    print("Correction applied!")
    for k in new_mks:
        print(f"  KEY [{k.match_type}] {k.field_group} is_primary={k.is_primary}")
