"""dbGaP Task 2: rank dbGaP studies for natural-language information needs.
Input JSONL: {"metadata": {"info_need_id", "info_need", ...}}  (extra fields ignored)
Output JSONL: {"metadata": {...copied...}, "results": [phs..., ranked]}
Usage: python3 dbt2_run.py --profiles index/study_profiles.jsonl --input needs.jsonl --output out.jsonl [--team jasonkerby --submission dbt2-run1]
"""
import json, collections, math, argparse, math, sys, os, time, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bm25 import BM25, tokenize
from dbt2_facets import detect_facets, check

# Query-side synonym expansion (general biomedical / dbGaP vocabulary, not tied to specific test cases).
EXPANSIONS = [
    (r"whole[- ]genom(e|ic) sequenc\w*|\bwgs\b", "wgs whole genome sequencing"),
    (r"whole[- ]exome sequenc\w*|\bwes\b", "wes whole exome sequencing"),
    (r"rna[- ]seq\w*", "rna-seq transcriptome sequencing"),
    (r"genotyp\w*", "genotype genotyping array"),
    (r"african[- ]american", "african american black"),
    (r"\badults?\b", "adult age years"),
    (r"\bchildren\b|\bpediatric\b", "child pediatric age"),
    (r"alzheimer'?s?( disease)?", "alzheimer dementia"),
]

def expand(need):
    extra = []
    low = need.lower()
    for pat, rep in EXPANSIONS:
        if re.search(pat, low): extra.append(rep)
    return need + ' ' + ' '.join(extra)

def load_profiles(path):
    return [json.loads(l) for l in open(path, encoding='utf-8')]

class D2:
    def __init__(self, profiles):
        self.prof = {p['accession']: p for p in profiles}
        for p in profiles:
            p['_all'] = (p['head'] + ' ' + p['ds'] + ' ' + p['geno'] + ' ' + p['vars']).lower()
            p['_mol'] = (p['head'].split('molecular data:')[-1] + ' ' + p['geno']).lower()
            p['_geno'] = (p['geno'] + ' ' + p['head']).lower()
        self.fields = {}
        for f in ['head', 'ds', 'geno', 'vars']:
            self.fields[f] = BM25((p['accession'], p[f]) for p in profiles)
        self.weights = {'head': 2.0, 'ds': 1.0, 'geno': 1.0, 'vars': 1.0}
        self.toks = {p['accession']: set(tokenize(p['_all'])) for p in profiles}
        self.df = collections.Counter()
        for t in self.toks.values(): self.df.update(t)
        self.N = len(profiles)

    def rank(self, need, topk=200, rel=0.0, facet_w=0.0, cov_w=0.0):
        q = expand(need)
        fused = {}
        for f, idx in self.fields.items():
            res = idx.search(q, topk=4000)
            if not res: continue
            mx = res[0][1] or 1.0
            for a, s in res:
                fused[a] = fused.get(a, 0.0) + self.weights[f] * s / mx
        if facet_w > 0:
            facets = detect_facets(need)
            if facets:
                for a in list(fused):
                    p = self.prof[a]
                    frac = sum(1 for f in facets if check(f, p, need)) / len(facets)
                    fused[a] += facet_w * frac * sum(self.weights.values())
        if cov_w > 0 and fused:
            # idf-weighted coverage: reward studies whose text contains the rare query terms (e.g. drug names)
            qt = list(dict.fromkeys(tokenize(q)))
            idf = {t: math.log(1 + self.N / (1 + self.df.get(t, 0))) for t in qt}
            tot = sum(idf.values()) or 1.0
            for a in fused:
                tk = self.toks[a]
                fused[a] += cov_w * sum(v for t, v in idf.items() if t in tk) / tot
        ranked = sorted(fused.items(), key=lambda x: (-x[1], x[0]))
        if not ranked: return []
        cut = ranked[0][1] * rel
        return [(a, s) for a, s in ranked[:topk] if s >= cut]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--profiles', default='index/study_profiles.jsonl')
    ap.add_argument('--input', required=True); ap.add_argument('--output', required=True)
    ap.add_argument('--team', default='jasonkerby'); ap.add_argument('--submission', default='dbt2-run1')
    ap.add_argument('--topk', type=int, default=2000); ap.add_argument('--rel', type=float, default=0.0)
    ap.add_argument('--facet-w', type=float, default=1.0)
    ap.add_argument('--cov-w', type=float, default=5.0)
    a = ap.parse_args()
    t0 = time.time()
    sysm = D2(load_profiles(a.profiles))
    n = 0
    with open(a.output, 'w', encoding='utf-8') as fo:
        for l in open(a.input, encoding='utf-8'):
            if not l.strip(): continue
            d = json.loads(l)
            md = dict(d.get('metadata', {}))
            md['team_id'] = a.team; md['submission_id'] = a.submission
            need = md.get('info_need') or d.get('info_need') or md.get('request') or ''
            res = [x for x, _ in sysm.rank(need, a.topk, a.rel, a.facet_w, a.cov_w)]
            fo.write(json.dumps({'metadata': md, 'results': res}) + '\n'); n += 1
    print(json.dumps({'needs': n, 'seconds': round(time.time() - t0, 2)}))

if __name__ == '__main__':
    main()
