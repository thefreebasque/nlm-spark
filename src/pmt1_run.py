"""PubMed/PMC Task 1: known-item retrieval over the PubMed title+abstract+MeSH FTS5 index.
Usage: python3 src/pmt1_run.py --input in.jsonl --output out.jsonl [--db /var/tmp/spark-index/pubmed_abs.db]
"""
import sqlite3, json, argparse, re, time, os, math
BIG = os.environ.get('SPARK_BIG', '/var/tmp/spark-index')
STOP = set("""what which who whom whose the a an of in on for to and or was were is are that this by with from paper papers
study studies publication publications article articles reported report led caused resulted landmark first introduced
demonstrated resulted in resulted treatment patients patient""".split())

def terms(q):
    return [t for t in re.findall(r"[a-z0-9]+", q.lower()) if t not in STOP and len(t) > 1]

def search(c, q, k=50):
    ts = list(dict.fromkeys(terms(q)))
    if not ts: return []
    expr = ' OR '.join('"' + t + '"' for t in ts)
    return c.execute('select rowid, bm25(t, 0, 2.0, 1.0, 1.5) as s from t where t match ? order by s limit ?', (expr, k)).fetchall()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True); ap.add_argument('--output', required=True)
    ap.add_argument('--db', default=os.path.join(BIG, 'pubmed_abs.db'))
    ap.add_argument('--team', default='jasonkerby'); ap.add_argument('--submission', default='pmt1-run1')
    ap.add_argument('--k', type=int, default=5)
    a = ap.parse_args()
    c = sqlite3.connect(a.db); t0 = time.time(); n = 0
    rm = sqlite3.connect(os.path.join(os.path.dirname(a.db), 'pubmed_rowmap.db'))
    def pmid_of(rid):
        r = rm.execute('select pmid from rowmap where rowid=?', (rid,)).fetchone()
        return str(r[0]) if r else None
    with open(a.output, 'w') as fo:
        for l in open(a.input):
            if not l.strip(): continue
            d = json.loads(l); md = dict(d['metadata']); md['team_id'] = a.team; md['submission_id'] = a.submission
            q = md.get('info_need') or md.get('request') or d.get('info_need') or ''
            res = [f"PMID: {pmid_of(r[0])}" for r in search(c, q)[:a.k] if pmid_of(r[0])]
            if not res: res = ['PMID: 0']
            fo.write(json.dumps({'metadata': md, 'response': res}) + '\n'); n += 1
    print(json.dumps({'questions': n, 'seconds': round(time.time() - t0, 2)}))

if __name__ == '__main__':
    main()
