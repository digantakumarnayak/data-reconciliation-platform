import sys
sys.path.insert(0, 'backend/src')
sys.path.insert(0, 'backend')

from agents.schema_discovery_agent import _read_sample

schemas = [_read_sample(f'test_data/source{i}.csv', n=20) for i in range(1, 4)]

# For each candidate: check how many DUPLICATE values appear within a single source
# A true record ID has 0 duplicates within a source (every row unique)
# A grouping ID has many duplicates (ACC101 appears multiple times)

for col_triple, label in [
    (('transaction_id','txn_id','trans_id'), 'transaction_id'),
    (('account_number','acct_num','account_ref'), 'account_number'),
]:
    total_dupes = 0
    for col, (_, rows) in zip(col_triple, schemas):
        vals = [r[col] for r in rows if r.get(col)]
        dupes = len(vals) - len(set(vals))
        total_dupes += dupes
    print(f"{label:20s}  total_within_source_duplicates={total_dupes}")
