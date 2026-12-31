"""PubMed/PMC Task 1 baseline: SQLite FTS5 (BM25) over PubMed titles (+journal, year).
Usage:
  python3 src/pmt1_titles.py build --tsv index/pubmed_titles.tsv --db index/pubmed_titles.db
  python3 src/pmt1_titles.py run --db index/pubmed_titles.db --input in.jsonl --output out.jsonl
"""
import sqlite3, json, argparse, re, time
STOP = set("what which who whom whose the a an of in on for to and or was were is are that this by with from paper papers study studies publication publications article reported reported first introduced demonstrated led caused resulted landmark trial clinical".split())
def terms(q):
    toks = re.findall(r"[a-z0-9]+", q.lower())
    return [t for t in toks if t not in STOP and len(t) > 1]
def build(tsv, db):
    c = sqlite3.connect(db)
    c.execute('drop table if exists t')
    c.execute("create virtual table t using fts5(pmid unindexed, year unindexed, journal, title, tokenize='porter unicode61')")
    n = 0
    with open(tsv, encoding='utf-8') as f:
        batch = []
        for l in f:
            p = l.rstrip('\n').split('\t')
            if len(p) < 6: continue
            batch.append((p[0], p[1], p[2], p[5])); n += 1
            if len(batch) >= 50000:
                c.executemany('insert into t values (?,?,?,?)', batch); batch = []
        if batch: c.executemany('insert into t values (?,?,?,?)', batch)
    c.commit(); c.close(); print('indexed', n)
def search(c, q, k=5):
    ts = terms(q)
    if not ts: return []
    # OR query, BM25 ranking; phrase-free
    expr = ' OR '.join('"' + t + '"' for t in dict.fromkeys(ts))
    rows = c.execute('select pmid, title, bm25(t, 0, 0, 0.5, 1.0) as s from t where t match ? order by s limit ?', (expr, k)).fetchall()
    return rows
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('cmd'); ap.add_argument('--tsv'); ap.add_argument('--db', default='index/pubmed_titles.db')
    ap.add_argument('--input'); ap.add_argument('--output'); ap.add_argument('--team', default='jasonkerby'); ap.add_argument('--submission', default='pmt1-run1')
    a = ap.parse_args()
    if a.cmd == 'build': return build(a.tsv, a.db)
    c = sqlite3.connect(a.db); t0 = time.time(); n = 0
    with open(a.output, 'w') as fo:
        for l in open(a.input):
            if not l.strip(): continue
            d = json.loads(l); md = dict(d['metadata']); md['team_id'] = a.team; md['submission_id'] = a.submission
            q = md.get('info_need') or md.get('request') or ''
            res = [f"PMID: {r[0]}" for r in search(c, q)]
            fo.write(json.dumps({'metadata': md, 'response': res}) + '\n'); n += 1
    print(json.dumps({'questions': n, 'seconds': round(time.time() - t0, 2)}))
if __name__ == '__main__':
    main()
