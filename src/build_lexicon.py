"""Build the dbGaP Task 1 concept lexicon (concepts.jsonl) from:
 - SNOMED CT labels/synonyms harvested from the public EBI OLS4 API (development copy; see README licensing note)
 - LOINC / UMLS / PhenX concept names attached to dbGaP variables inside the challenge snapshot (ontology tags)
 - RxNorm Current Prescribable Content (no license required)
Each line: {"vocab": "SNOMED_CT|LOINC|RxNorm|UMLS", "code": ..., "name": ..., "terms": [..]}"""
import json, os, collections, sys
out = open('index/concepts.jsonl', 'w')
n = collections.Counter()
p = 'data/vocab/snomed_ols/snomed_terms.jsonl'
if os.path.exists(p):
    for l in open(p):
        d = json.loads(l)
        if not d['id'] or not d['label']: continue
        terms = [d['label']] + [s for s in d['synonyms'] if s and s != d['label']]
        out.write(json.dumps({'vocab': 'SNOMED_CT', 'code': d['id'], 'name': d['label'], 'terms': terms}) + '\n'); n['SNOMED_CT'] += 1
# snapshot tags
seen = set()
for l in open('index/onto_concepts.jsonl'):
    d = json.loads(l)
    src = d['src']
    if src.startswith('LOINC'): vocab = 'LOINC'
    elif src.startswith('UMLS'): vocab = 'UMLS'
    else: continue  # PhenX ids are not accepted targets
    key = (vocab, d['id'])
    if key in seen: continue
    seen.add(key)
    out.write(json.dumps({'vocab': vocab, 'code': d['id'], 'name': d['name'], 'terms': [d['name']]}) + '\n'); n[vocab + '_tags'] += 1
# RxNorm
rx = collections.defaultdict(lambda: {'names': [], 'pref': None})
rp = 'data/vocab/rrf/RXNCONSO.RRF'
if os.path.exists(rp):
    for line in open(rp, encoding='utf-8', errors='ignore'):
        f = line.rstrip('\n').split('|')
        rxcui, sab, tty, name, supp = f[0], f[11], f[12], f[14], f[16]
        if supp == 'Y': continue
        e = rx[rxcui]
        if name not in e['names']: e['names'].append(name)
        if sab == 'RXNORM' and tty in ('IN', 'PIN', 'BN', 'SCD', 'SBD', 'SCDC', 'SBDC', 'SCDF', 'SBDF', 'GPCK', 'BPCK', 'MIN', 'SCDG', 'SBDG') and e['pref'] is None:
            e['pref'] = name
    for cui, e in rx.items():
        nm = e['pref'] or e['names'][0]
        out.write(json.dumps({'vocab': 'RxNorm', 'code': cui, 'name': nm, 'terms': e['names'][:20]}) + '\n'); n['RxNorm'] += 1
out.close()
print(dict(n))
