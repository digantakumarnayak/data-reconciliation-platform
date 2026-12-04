import sys
sys.path.insert(0, 'backend/src')
sys.path.insert(0, 'backend')
from agents.schema_discovery_agent import _parse_discovery_response

raw = (
    "Based on the provided data, I will analyze the schemas and return a JSON object describing:\n"
    "**Matching Keys**\n"
    "```json\n"
    '[\n'
    '  {"field_group":"account_number","source1_field":"account_number","source2_field":"acct_num","source3_field":"account_ref","match_type":"exact","is_primary":true,"similarity_threshold":null,"tolerance":null,"composite_key_fields":null,"description":"Account number"},\n'
    '  {"field_group":"transaction_id","source1_field":"transaction_id","source2_field":"txn_id","source3_field":"trans_id","match_type":"exact","is_primary":true,"similarity_threshold":null,"tolerance":null,"composite_key_fields":null,"description":"Transaction ID"}\n'
    "]\n"
    "```\n"
    "**Comparison Fields**\n"
    "```json\n"
    '[\n'
    '  {"field_group":"amount","source1_field":"amount","source2_field":"transaction_amount","source3_field":"amt","match_type":"numeric","tolerance":0.01,"similarity_threshold":null,"severity":"critical","description":"Amount"},\n'
    '  {"field_group":"status","source1_field":"status","source2_field":"transaction_status","source3_field":"status_code","match_type":"categorical","tolerance":null,"similarity_threshold":null,"severity":"high","description":"Status"}\n'
    "]\n"
    "```\n"
    "**Strategy Mode**\n"
    "The strategy mode is **hierarchical**."
)

result = _parse_discovery_response(raw)
print("strategy_mode :", result.get("strategy_mode"))
print("matching_keys :", len(result.get("matching_keys", [])), "keys")
print("comparison_fields:", len(result.get("comparison_fields", [])), "fields")
for k in result["matching_keys"]:
    print(f"  key: {k['field_group']} is_primary={k['is_primary']}")
for f in result["comparison_fields"]:
    print(f"  cmp: {f['field_group']} match={f['match_type']}")
