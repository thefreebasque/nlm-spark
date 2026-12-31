"""Map FTS rowid -> PMID. The contentless FTS5 index does not store column values, but rows were inserted
file by file in numeric order, so rowids follow the shard order. Verifies counts per file.
Usage: python3 src/build_rowmap.py
"""
import os, lzma, sqlite3, glob
BIG = os.environ.get('SPARK_BIG', '/var/tmp/spark-index')
src = sqlite3.connect(os.path.join(BIG, 'pubmed_abs.db'))
counts = {fn: n for fn, n in src.execute('select fn, n from files')}
out = sqlite3.connect(os.path.join(BIG, 'pubmed_rowmap.db'))
out.execute('drop table if exists rowmap'); out.execute('create table rowmap(rowid integer primary key, pmid integer)')
rid = 0; bad = 0
for fn in sorted(counts):
    shard = os.path.join(BIG, 'abs', fn.replace('.xml.gz', '.tsv.xz'))
    rows = []
    with lzma.open(shard, 'rt', encoding='utf-8') as f:
        for l in f:
            p = l.split('\t', 1)[0]
            rid += 1
            rows.append((rid, int(p) if p.isdigit() else -1))
    if len(rows) != counts[fn]: bad += 1; print('count mismatch', fn, len(rows), counts[fn])
    out.executemany('insert into rowmap values (?,?)', rows)
out.commit()
print('rows', rid, 'mismatched files', bad)
