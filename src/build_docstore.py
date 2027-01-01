"""Build a PMID-keyed document store (zlib-compressed JSON) from the per-file shards written by build_pubmed_abs.py.
Resumable: tracks shards already loaded in table done. Run after/alongside build_pubmed_abs.py.
Usage: python3 src/build_docstore.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shard_io import read_shard
import os, sqlite3, json, zlib, glob
BIG = os.environ.get('SPARK_BIG', '/var/tmp/spark-index')
c = sqlite3.connect(os.path.join(BIG, 'pubmed_docs.db'))
c.execute('create table if not exists docs(pmid integer primary key, z blob)')
c.execute('create table if not exists done(fn primary key)')
done = {r[0] for r in c.execute('select fn from done')}
built = set(open(os.path.join(BIG, 'pubmed_abs.done')).read().split()) if os.path.exists(os.path.join(BIG, 'pubmed_abs.done')) else set()
for shard in sorted(glob.glob(os.path.join(BIG, 'abs', '*.tsv.xz'))):
    fn = os.path.basename(shard).replace('.tsv.xz', '.xml.gz')
    if fn in done or fn not in built: continue
    rows = []
    for p in read_shard(shard):
            if not p[0].isdigit(): continue
            rec = {'year': p[1], 'journal': p[2], 'pmcid': p[3], 'authors': p[4], 'title': p[5], 'mesh': p[6], 'abstract': p[7]}
            rows.append((int(p[0]), zlib.compress(json.dumps(rec, ensure_ascii=False).encode(), 6)))
    c.executemany('insert or replace into docs values (?,?)', rows)
    c.execute('insert into done values (?)', (fn,))
    c.commit()
    print(fn, len(rows), flush=True)
print('DONE', c.execute('select count(*) from docs').fetchone()[0], flush=True)
