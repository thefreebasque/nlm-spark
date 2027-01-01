"""Download Wikidata items that carry a UMLS CUI (property P2892), with English label and aliases.
Wikidata is CC0. Output: data/vocab/wikidata/wikidata_cui.tsv (qid, cui, label, aliases separated by '|').
Step 1: SPARQL keyset pages of (item, cui), checkpoint fetch.cursor. Step 2: labels/aliases via wbgetentities.
Resumable. Usage: python3 src/fetch_wikidata_cui.py
"""
import urllib.request, urllib.parse, json, os, time
D = 'data/vocab/wikidata'
PAIRS = os.path.join(D, 'pairs.tsv')
CK = os.path.join(D, 'fetch.cursor')
OUT = os.path.join(D, 'wikidata_cui.tsv')
UA = {'User-Agent': 'spark-research/0.1 (vocabulary build)'}
PAGE = 20000

def get(url, timeout=120):
    for a in range(6):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout))
        except Exception as e:
            print('retry', a, e, flush=True); time.sleep(10 * (a + 1))
    return None

cur = open(CK).read().strip() if os.path.exists(CK) else ''
if cur != 'DONE':
    fo = open(PAIRS, 'a' if cur else 'w', encoding='utf-8')
    while True:
        flt = f'FILTER(STR(?item) > "{cur}")' if cur else ''
        q = f'SELECT ?item ?cui WHERE {{ ?item wdt:P2892 ?cui {flt} }} ORDER BY ?item LIMIT {PAGE}'
        data = get('https://query.wikidata.org/sparql?' + urllib.parse.urlencode({'query': q, 'format': 'json'}))
        if data is None: print('FAILED at', cur, flush=True); raise SystemExit(1)
        rows = data['results']['bindings']
        for b in rows:
            fo.write(b['item']['value'].rsplit('/', 1)[-1] + '\t' + b['cui']['value'] + '\n')
        fo.flush()
        if rows: cur = rows[-1]['item']['value']
        open(CK, 'w').write(cur)
        print('pairs cursor', cur.rsplit('/', 1)[-1], 'rows', len(rows), flush=True)
        if len(rows) < PAGE: break
    fo.close()
    open(CK, 'w').write('DONE')

pairs = [l.rstrip('\n').split('\t') for l in open(PAIRS, encoding='utf-8')]
qids = sorted({p[0] for p in pairs}, key=lambda x: int(x[1:]))
info = {}
LD = os.path.join(D, 'labels.jsonl')
if os.path.exists(LD):
    for l in open(LD, encoding='utf-8'):
        d = json.loads(l); info[d['qid']] = d
fo = open(LD, 'a', encoding='utf-8')
todo = [q for q in qids if q not in info]
for k in range(0, len(todo), 50):
    batch = todo[k:k + 50]
    d = get('https://www.wikidata.org/w/api.php?' + urllib.parse.urlencode({'action': 'wbgetentities', 'format': 'json', 'props': 'labels|aliases', 'languages': 'en', 'ids': '|'.join(batch)}), 60)
    if not d: continue
    for qid, e in d.get('entities', {}).items():
        rec = {'qid': qid, 'label': e.get('labels', {}).get('en', {}).get('value', ''), 'aliases': [a['value'] for a in e.get('aliases', {}).get('en', [])]}
        info[qid] = rec
        fo.write(json.dumps(rec, ensure_ascii=False) + '\n')
    fo.flush()
    if (k // 50) % 100 == 0: print('labels', k + len(batch), '/', len(todo), flush=True)
    time.sleep(0.1)
fo.close()
with open(OUT, 'w', encoding='utf-8') as out:
    for qid, cui in pairs:
        rec = info.get(qid, {'label': '', 'aliases': []})
        out.write('\t'.join([qid, cui, rec['label'], '|'.join(rec['aliases'])]) + '\n')
print('DONE', len(pairs), flush=True)
