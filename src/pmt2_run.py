"""PubMed/PMC Task 2 baseline: citation-grounded extractive synthesis (CPU only, no LLM yet).
Retrieve PubMed records (title+abstract+MeSH BM25), pick the abstract sentences that best cover the question,
and emit response_str with [n] citation markers, sentence-level supported_citations, and references with excerpts.
Usage: python3 src/pmt2_run.py --input in.jsonl --output out.jsonl
"""
import sqlite3, json, argparse, re, os, zlib, math, collections
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pmt1_run import terms

BIG = os.environ.get('SPARK_BIG', '/var/tmp/spark-index')
SENT = re.compile(r'(?<=[.!?])\s+(?=[A-Z0-9(])')
CONFLICT = re.compile(r'\b(however|conflict\w*|contradict\w*|inconsistent|controvers\w*|discrepan\w*|whereas|in contrast|no association|failed to)\b', re.I)

def stem(t):
    return t[:-1] if len(t) > 4 and t.endswith('s') and not t.endswith('ss') else t

class P2:
    def __init__(self, fts, docs):
        self.fts = sqlite3.connect(fts)
        self.docs = sqlite3.connect(docs)
        self.rm = sqlite3.connect(os.path.join(os.path.dirname(fts), 'pubmed_rowmap.db'))

    def get(self, pmid):
        r = self.docs.execute('select z from docs where pmid=?', (int(pmid),)).fetchone()
        return json.loads(zlib.decompress(r[0])) if r else None

    def retrieve(self, q, k=30):
        ts = list(dict.fromkeys(terms(q)))
        if not ts: return []
        expr = ' OR '.join('"' + t + '"' for t in ts)
        out = []
        for rid, s in self.fts.execute('select rowid, bm25(t, 0, 2.0, 1.0, 1.5) as s from t where t match ? order by s limit ?', (expr, k)).fetchall():
            r = self.rm.execute('select pmid from rowmap where rowid=?', (rid,)).fetchone()
            if r and r[0] > 0: out.append((str(r[0]), s))
        return out

    def answer(self, q, ndocs=6, max_sent=8):
        qt = {stem(t) for t in terms(q)}
        cands = []
        for rank, (pmid, s) in enumerate(self.retrieve(q)):
            d = self.get(pmid)
            if not d or not d.get('abstract'): continue
            for sent in SENT.split(d['abstract']):
                st = {stem(t) for t in re.findall(r'[a-z0-9]+', sent.lower())}
                ov = len(qt & st)
                if ov == 0 or len(sent) < 40: continue
                cands.append({'pmid': pmid, 'rank': rank, 'sent': sent.strip(), 'toks': st, 'score': ov / math.sqrt(len(qt)) + 0.3 / (rank + 1)})
        chosen = []; covered = set(); used = collections.Counter()
        while cands and len(chosen) < max_sent:
            best = None
            for c in cands:
                new = len((qt & c['toks']) - covered)
                gain = c['score'] + 0.8 * new - 0.5 * used[c['pmid']]
                if best is None or gain > best[0]: best = (gain, c)
            c = best[1]; cands.remove(c)
            if len((qt & c['toks']) - covered) == 0 and len(chosen) >= 3: break
            chosen.append(c); covered |= qt & c['toks']; used[c['pmid']] += 1
        if not chosen:
            return None
        order = []
        for c in chosen:
            if c['pmid'] not in order: order.append(c['pmid'])
        refid = {p: str(i + 1) for i, p in enumerate(order)}
        sentences = []; parts = []
        for i, c in enumerate(chosen):
            rid = refid[c['pmid']]
            sentences.append({f'sentence{i+1}': {'text': c['sent'], 'supported_citations': [rid]}})
            parts.append(f"{c['sent']} [{rid}]")
        refs = []; reflines = []
        for p in order:
            d = self.get(p)
            cite = f"PMID: {p}" + (f", PMCID: {d['pmcid']}" if d.get('pmcid') else '')
            exc = ' '.join(c['sent'] for c in chosen if c['pmid'] == p)
            refs.append({'reference_id': refid[p], 'ref_excerpt': exc[:1500], 'record_id': cite + '.'})
            auth = d.get('authors') or ''
            reflines.append(f"[{refid[p]}] {auth + '. ' if auth else ''}{d['title']} {d['journal']}. {d['year']}. {cite}.")
        resp = ' '.join(parts) + '\nReferences\n' + '\n'.join(reflines)
        return resp, sentences, refs

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True); ap.add_argument('--output', required=True)
    ap.add_argument('--fts', default=os.path.join(BIG, 'pubmed_abs.db')); ap.add_argument('--docs', default=os.path.join(BIG, 'pubmed_docs.db'))
    ap.add_argument('--team', default='jasonkerby'); ap.add_argument('--submission', default='pmt2-run1')
    a = ap.parse_args()
    m = P2(a.fts, a.docs); n = 0
    with open(a.output, 'w', encoding='utf-8') as fo:
        for l in open(a.input, encoding='utf-8'):
            if not l.strip(): continue
            d = json.loads(l); md = dict(d['metadata']); md['team_id'] = a.team; md['submission_id'] = a.submission
            q = md.get('info_need') or md.get('request') or ''
            r = m.answer(q)
            if r is None:
                resp, sents, refs = 'No relevant evidence was retrieved from the indexed corpus.', [], []
            else:
                resp, sents, refs = r
            fo.write(json.dumps({'metadata': md, 'response_str': resp, 'sentences': sents, 'references': refs}, ensure_ascii=False) + '\n'); n += 1
    print(json.dumps({'questions': n}))

if __name__ == '__main__':
    main()
