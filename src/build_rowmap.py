"""Map FTS rowid -> PMID. The contentless FTS5 index does not store column values, but rows were inserted
file by file in numeric order, so rowids follow the shard order. Verifies counts per file.
Usage: python3 src/build_rowmap.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shard_io import read_shard
import os, sqlite3, glob
BIG = os.environ.get('SPARK_BIG', '/var/tmp/spark-index')
src = sqlite3.connect(os.path.join(BIG, 'pubmed_abs.db'))
counts = {fn: n for fn, n in src.execute('select fn, n from files')}
order = [fn for fn, in src.execute('select fn from files order by rowid')]  # insertion order
out = sqlite3.connect(os.path.join(BIG, 'pubmed_rowmap.db'))
out.execute('drop table if exists rowmap'); out.execute('create table rowmap(rowid integer primary key, pmid integer)')
rid = 0; bad = 0
for fn in order:
    shard = os.path.join(BIG, 'abs', fn.replace('.xml.gz', '.tsv.xz'))
    rows = []
    for p in read_shard(shard):
        rid += 1
        rows.append((rid, int(p[0]) if p[0].isdigit() else -1))
    if len(rows) != counts[fn]: bad += 1; print('count mismatch', fn, len(rows), counts[fn])
    out.executemany('insert into rowmap values (?,?)', rows)
out.commit()
print('rows', rid, 'mismatched files', bad)
