import json
from search import ROOT, connect, rank, decide, count
from time import perf_counter

db = connect()
print('Catalog:', count(db))
folder = ROOT / 'reviews'
labels = json.loads((folder/'labels.json').read_text(encoding='utf8'))
from collections import Counter
totals = Counter()
for file, info in labels.items():
    raw = (folder/file).read_bytes()
    assert not db.execute('SELECT 1 FROM photos WHERE photo=?', (raw,)).fetchone()
    start = perf_counter()
    rows = rank(db,raw)
    state, hits = decide(rows)
    ids = [row[1] for row in hits]
    ok = info['sku'] in ids if info['known'] else state == 'missing'
    totals[state if ok else 'errors'] += 1
    print(file, info['sku'], state, ids, 'OK' if ok else 'MISS', round(perf_counter()-start,3))
print(dict(totals))
print('Correct:',len(labels)-totals['errors'],'/',len(labels))
