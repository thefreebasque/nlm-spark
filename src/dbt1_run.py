"""dbGaP Task 1: map dbGaP study variables to SNOMED CT / LOINC / RxNorm / UMLS concepts.
Input JSONL lines carry metadata.mapping_id and source_variable {study_accession, variable_accession, variable_name, variable_description}.
Output follows the official sample submission format.
Usage: python3 src/dbt1_run.py --input in.jsonl --output out.jsonl [--lexicon index/concepts.jsonl] [--variables index/variables.jsonl]
"""
import json, argparse, sys, os, re, time, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bm25 import BM25, tokenize, stem

ABBR = [(r'\bocc\b', 'occupational'), (r'\bexp\b', 'exposure'), (r'\bdx\b', 'diagnosis'),
        (r'\bhx\b', 'history'), (r'\bfh\b', 'family history'), (r'\bbmc\b', 'bone mineral content'),
        (r'\bbmd\b', 'bone mineral density'), (r'\bwt\b', 'weight'), (r'\bht\b', 'height'), (r'\bbp\b', 'blood pressure')]
GENERIC = {'diagnosis', 'diagnosi', 'history', 'status', 'total', 'result', 'value', 'indicator', 'code', 'type', 'flag'}

def decamel(s):
    s = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', s or '')
    return s.replace('_', ' ')

def expand_abbr(s):
    low = s
    for pat, rep in ABBR:
        low = re.sub(pat, rep, low, flags=re.I)
    return low

def code_like(name):
    """Short study codes (LIPO, CREAT, BCPH) often collide with unrelated aliases."""
    n = (name or '').strip()
    return bool(n) and ' ' not in n and '_' not in n and len(n) <= 6 and n.upper() == n and any(c.isalpha() for c in n)

def query_variants(name, desc):
    """Candidate query strings, most specific first."""
    base = clean_desc(name, desc)
    out = []
    name_q = [] if code_like(name) else [decamel(name)]
    combo = [] if code_like(name) else [expand_abbr(decamel(name) + ' ' + base)]
    for q in [base, desc] + name_q + [expand_abbr(base)] + combo:
        q = (q or '').strip(' .:-')
        if q and q not in out: out.append(q)
    # drop a trailing generic head noun: 'Hypertension Diagnosis' -> 'Hypertension'
    for q in list(out):
        w = q.split()
        if len(w) >= 2 and stem(w[-1].lower().strip('.')) in GENERIC:
            q2 = ' '.join(w[:-1])
            if q2 not in out: out.append(q2)
    return out

FIELD = {'SNOMED_CT': 'SNOMED_CT_targets', 'LOINC': 'LOINC_targets', 'RxNorm': 'RxNorm_targets', 'UMLS': 'UMLS_targets'}
PREF = {'SNOMED_CT': 0, 'LOINC': 1, 'RxNorm': 2, 'UMLS': 3}

def norm(s):
    return ' '.join(stem(t) for t in re.findall(r'[a-z0-9]+', (s or '').lower()))

def clean_desc(name, desc):
    d = desc or ''
    d = re.sub(r'\s*\(' + re.escape(name or '\x00') + r'\)\s*$', '', d)
    d = re.sub(r'\[[^\]]*\]', ' ', d)
    return d.strip(' :-')

class D1:
    def __init__(self, lexicon, variables=None, use_tags=True):
        self.concepts = [json.loads(l) for l in open(lexicon, encoding='utf-8')]
        self.exact = collections.defaultdict(list)
        docs = []
        for i, c in enumerate(self.concepts):
            for t in c['terms']:
                k = norm(t)
                if k: self.exact[k].append(i)
            docs.append((i, ' '.join(c['terms'])))
        self.bm = BM25(docs)
        self.vars = {}
        self.by_desc = collections.defaultdict(list)  # normalized description -> tagged concepts
        if variables and os.path.exists(variables):
            for l in open(variables, encoding='utf-8'):
                v = json.loads(l)
                self.vars[v['accession']] = v
                if use_tags and v.get('tags'):
                    k = norm(v.get('description'))
                    if k: self.by_desc[k].append(v['tags'])

    def lookup_var(self, sv):
        va = sv.get('variable_accession') or ''
        if va in self.vars: return self.vars[va]
        if va:
            for k, v in self.vars.items():
                if k.startswith(va): return v
        return None

    def tag_targets(self, tags):
        out = collections.defaultdict(list)
        for t in tags:
            src, cid, nm = t['src'], t['id'], t['name']
            if src == 'LOINC-NLM':
                out['LOINC'].append(f'{cid} | {nm}')
            elif src == 'UMLS-TOPMed':
                out['UMLS'].append(f'{cid} | {nm}')
        return out

    def map(self, sv):
        name = sv.get('variable_name') or ''
        desc = sv.get('variable_description') or ''
        v = self.lookup_var(sv)
        # 1. exact normalized string match against concept terms (preferred vocabularies first)
        cands = []
        for q in query_variants(name, desc):
            k = norm(q)
            if k and k in self.exact:
                cands = self.exact[k]; break
        if cands:
            best = {}
            for i in cands:
                c = self.concepts[i]
                if c['vocab'] not in best or len(c['name']) < len(best[c['vocab']]['name']):
                    best[c['vocab']] = c
            keep = {k: v for k, v in best.items() if k != 'UMLS'} or best
            # add same-named concepts from other preferred vocabularies (e.g. LOINC + SNOMED CT for 'Marital status')
            names = {norm(c['name']) for c in keep.values()}
            for nm in names:
                for i in self.exact.get(nm, []):
                    c = self.concepts[i]
                    if c['vocab'] != 'UMLS' and c['vocab'] not in keep and norm(c['name']) == nm:
                        keep[c['vocab']] = c
            return {k: [f"{c['code']} | {c['name']}"] for k, c in keep.items()}, 'exact'
        # 2. dbGaP's own curated ontology tags on this variable (challenge snapshot)
        if v and v.get('tags'):
            tt = self.tag_targets(v['tags'])
            if tt: return tt, 'tags'
        # 3. identical description elsewhere in dbGaP that carries curated tags
        for key in [norm(desc), norm(clean_desc(name, desc))]:
            if key and key in self.by_desc:
                agg = collections.Counter()
                for tags in self.by_desc[key]:
                    tt = self.tag_targets(tags)
                    for voc, lst in tt.items():
                        for x in lst: agg[(voc, x)] += 1
                if agg:
                    (voc, x), _ = agg.most_common(1)[0]
                    return {voc: [x]}, 'propagated_tags'
        # 3. exact normalized string match against concept terms
        cands = []
        for q in [clean_desc(name, desc), desc, name]:
            k = norm(q)
            if k and k in self.exact:
                cands = self.exact[k]; break
        if cands:
            best = {}
            for i in cands:
                c = self.concepts[i]
                if c['vocab'] not in best or len(c['name']) < len(best[c['vocab']]['name']):
                    best[c['vocab']] = c
            # keep preferred vocabularies; UMLS only if nothing else
            keep = {k: v for k, v in best.items() if k != 'UMLS'} or best
            return {k: [f"{c['code']} | {c['name']}"] for k, c in keep.items()}, 'exact'
        # 4. BM25 candidates over query variants; the candidate name must be fully contained in the query and explain most of it
        best = None
        for q in query_variants(name, desc):
            qt = set(tokenize(q))
            if not qt: continue
            for i2, sc in self.bm.search(q, topk=25):
                c = self.concepts[i2]
                ct = set(tokenize(c['name']))
                for t in c['terms'][:15]:
                    tt = set(tokenize(t))
                    if tt and len(tt & qt) / len(tt | qt) > len(ct & qt) / max(1, len(ct | qt)):
                        ct = tt
                if not ct: continue
                cover_c = len(ct & qt) / len(ct)
                cover_q = len(ct & qt) / len(qt)
                if cover_c < 0.8 or cover_q < 0.5: continue
                if len(ct) == 1 and next(iter(ct)) in GENERIC: continue
                key = (round(cover_q, 3), -PREF.get(c['vocab'], 9), -len(c['name']))
                if best is None or key > best[0]:
                    best = (key, c)
            if best: break
        if best:
            c = best[1]
            return {c['vocab']: [f"{c['code']} | {c['name']}"]}, 'bm25_covered'
        # 5. dataset context: bone densitometry (DXA) measurement variables are reported as part of a DXA study report
        if v and 'dxa' in (v.get('dataset_name') or '').lower().replace('_', ' '):
            txt = (name + ' ' + desc).lower()
            if re.search(r'\bbmc\b|\bbmd\b|bone mineral|bone area|\bt-score|\bz-score', txt):
                for i in self.exact.get(norm('Study report Skeletal system DXA'), []):
                    c = self.concepts[i]
                    if c['vocab'] == 'LOINC':
                        return {'LOINC': [f"{c['code']} | {c['name']}"]}, 'dataset_dxa'
        return None, 'none'

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True); ap.add_argument('--output', required=True)
    ap.add_argument('--lexicon', default='index/concepts.jsonl'); ap.add_argument('--variables', default='index/variables.jsonl')
    ap.add_argument('--team', default='jasonkerby'); ap.add_argument('--submission', default='dbt1-run1')
    ap.add_argument('--trace', default=None)
    a = ap.parse_args()
    t0 = time.time()
    m = D1(a.lexicon, a.variables)
    n = 0; methods = collections.Counter()
    tr = open(a.trace, 'w') if a.trace else None
    with open(a.output, 'w', encoding='utf-8') as fo:
        for l in open(a.input, encoding='utf-8'):
            if not l.strip(): continue
            d = json.loads(l)
            md = dict(d.get('metadata', {})); md['team_id'] = a.team; md['submission_id'] = a.submission
            sv = d['source_variable']
            tg, how = m.map(sv)
            methods[how] += 1
            mt = {'mapping_type': '', 'UMLS_targets': [], 'RxNorm_targets': [], 'SNOMED_CT_targets': [], 'LOINC_targets': []}
            if tg is None:
                mt['mapping_type'] = 'none'; mt['ONT_NONE'] = 'ONT_NONE'
            else:
                for voc, lst in tg.items(): mt[FIELD[voc]] = lst
            fo.write(json.dumps({'metadata': md, 'source_variable': sv, 'mapping_targets': mt}) + '\n'); n += 1
            if tr: tr.write(json.dumps({'id': md.get('mapping_id'), 'method': how}) + '\n')
    print(json.dumps({'variables': n, 'seconds': round(time.time() - t0, 2), 'methods': methods}))

if __name__ == '__main__':
    main()
