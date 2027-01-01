"""Vocabulary loader for dbGaP Task 1 (and concept lookup elsewhere).

Builds index/concepts.jsonl from whichever sources are present. Open sources are used now; licensed
sources drop in unchanged once the UMLS license arrives, by placing files under data/vocab/licensed/.

Open sources (no license needed):
  data/vocab/snomed_ols/snomed_terms.jsonl   SNOMED CT labels from the public EBI OLS4 API (development copy)
  data/vocab/loinc_ct.jsonl                  LOINC codes/names from the public NLM Clinical Tables LOINC API
  data/vocab/rrf/RXNCONSO.RRF                RxNorm Current Prescribable Content (public domain)
  index/onto_concepts.jsonl                  LOINC/UMLS names attached to dbGaP variables in the challenge snapshot

Licensed drop-in sources (optional; detected automatically):
  data/vocab/licensed/umls/MRCONSO.RRF       UMLS Metathesaurus (adds UMLS CUIs, SNOMEDCT_US, LNC, RXNORM, and CUI crosswalks)
  data/vocab/licensed/snomed/Snapshot/Terminology/sct2_Description_Snapshot*.txt   SNOMED CT RF2 release
  data/vocab/licensed/loinc/Loinc.csv        full LOINC table (from loinc.org download)

Output line: {"vocab": "SNOMED_CT|LOINC|RxNorm|UMLS", "code": ..., "name": ..., "terms": [...], "cui": optional, "src": provenance}
Also writes index/cui_map.json: CUI -> [[vocab, code], ...] when UMLS is present.
Usage: python3 src/vocab_loader.py [--out index/concepts.jsonl]
"""
import json, os, glob, argparse, collections, csv, sys
csv.field_size_limit(10**9)

LIC = 'data/vocab/licensed'

def emit(out, vocab, code, name, terms, src, cui=None):
    rec = {'vocab': vocab, 'code': code, 'name': name, 'terms': terms, 'src': src}
    if cui: rec['cui'] = cui
    out.write(json.dumps(rec, ensure_ascii=False) + '\n')

def load_umls(out, stats):
    p = os.path.join(LIC, 'umls', 'MRCONSO.RRF')
    if not os.path.exists(p): return None
    sab_map = {'SNOMEDCT_US': 'SNOMED_CT', 'LNC': 'LOINC', 'RXNORM': 'RxNorm'}
    concepts = {}   # (vocab, code) -> {'cui', 'pref', 'terms'}
    cui_map = collections.defaultdict(set)
    cui_names = collections.defaultdict(list)
    for line in open(p, encoding='utf-8', errors='ignore'):
        f = line.rstrip('\n').split('|')
        if len(f) < 17: continue
        cui, lat, ts, isp, sab, tty, code, term, supp = f[0], f[1], f[2], f[6], f[11], f[12], f[13], f[14], f[16]
        if lat != 'ENG' or supp == 'O': continue
        cui_map[cui].add((sab, code))
        if len(cui_names[cui]) < 30 and term not in cui_names[cui]: cui_names[cui].append(term)
        v = sab_map.get(sab)
        if not v: continue
        e = concepts.setdefault((v, code), {'cui': cui, 'pref': None, 'terms': []})
        if term not in e['terms'] and len(e['terms']) < 40: e['terms'].append(term)
        if e['pref'] is None and ((v == 'SNOMED_CT' and tty == 'PT') or (v == 'LOINC' and tty in ('LN', 'LC')) or (v == 'RxNorm' and ts == 'P' and isp == 'Y')):
            e['pref'] = term
    for (v, code), e in concepts.items():
        emit(out, v, code, e['pref'] or e['terms'][0], e['terms'], 'umls', e['cui']); stats['umls_' + v] += 1
    # UMLS CUIs as fallback targets: one entry per CUI
    for cui, names in cui_names.items():
        emit(out, 'UMLS', cui, names[0], names, 'umls'); stats['umls_CUI'] += 1
    json.dump({c: sorted([list(x) for x in s]) for c, s in cui_map.items()}, open('index/cui_map.json', 'w'))
    return True

def load_snomed_rf2(out, stats):
    files = glob.glob(os.path.join(LIC, 'snomed', '**', 'sct2_Description_Snapshot*.txt'), recursive=True)
    if not files: return None
    con = collections.defaultdict(lambda: {'pref': None, 'terms': []})
    for fp in files:
        rd = csv.reader(open(fp, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE)
        next(rd)
        for f in rd:
            if len(f) < 8 or f[2] != '1': continue
            cid, typ, term = f[4], f[6], f[7]
            e = con[cid]
            if term not in e['terms']: e['terms'].append(term)
            if typ == '900000000000003001': e['pref'] = term   # FSN; PT depends on language refset, FSN is fine as name
    for cid, e in con.items():
        emit(out, 'SNOMED_CT', cid, e['pref'] or e['terms'][0], e['terms'], 'snomed_rf2'); stats['rf2_SNOMED_CT'] += 1
    return True

def load_medgen(out, stats):
    """NCBI MedGen MGCONSO.RRF (public NCBI download). Adds UMLS CUIs (with synonyms and source names,
    including SNOMED CT US synonyms) and SNOMED CT synonyms that the OLS label harvest lacks."""
    import gzip
    p = 'data/vocab/medgen/MGCONSO.RRF.gz'
    if not os.path.exists(p): return None
    cui_terms = collections.defaultdict(list)
    snomed = collections.defaultdict(list)
    with gzip.open(p, 'rt', encoding='utf-8', errors='ignore') as f:
        for line in f:
            t = line.rstrip('\n').split('|')
            if len(t) < 13 or t[0] == '#CUI': continue
            cui, sab, code, term, supp = t[0], t[8], t[10], t[11], t[12]
            if supp == 'O' or not term: continue
            if cui.startswith('C') and term not in cui_terms[cui] and len(cui_terms[cui]) < 40:
                cui_terms[cui].append(term)
            if sab == 'SNOMEDCT_US' and term not in snomed[code] and len(snomed[code]) < 40:
                snomed[code].append(term)
    pref = {}
    with gzip.open(p, 'rt', encoding='utf-8', errors='ignore') as f:
        for line in f:
            t = line.rstrip('\n').split('|')
            if len(t) < 13 or t[0] == '#CUI': continue
            if t[1] == 'P' and t[3] == 'Y' and t[0] not in pref: pref[t[0]] = t[11]
    for cui, terms in cui_terms.items():
        emit(out, 'UMLS', cui, pref.get(cui) or terms[0], terms, 'medgen'); stats['medgen_UMLS'] += 1
    for code, terms in snomed.items():
        emit(out, 'SNOMED_CT', code, terms[0], terms, 'medgen_snomed'); stats['medgen_SNOMED_CT'] += 1
    return True

def load_wikidata(out, stats):
    """Wikidata items with a UMLS CUI (property P2892), CC0. Adds UMLS CUIs that MedGen lacks, with English labels and aliases.
    Files: data/vocab/wikidata/pairs.tsv (qid<TAB>cui) and labels.jsonl ({"qid", "label", "aliases"}), from src/fetch_wikidata_cui.py.
    A partial labels file is fine: only items whose labels have been fetched are added."""
    pp = 'data/vocab/wikidata/pairs.tsv'; lp = 'data/vocab/wikidata/labels.jsonl'
    if not (os.path.exists(pp) and os.path.exists(lp)): return None
    q2c = collections.defaultdict(list)
    for line in open(pp, encoding='utf-8'):
        t = line.rstrip('\n').split('\t')
        if len(t) >= 2 and t[1].startswith('C') and t[1] not in q2c[t[0]]: q2c[t[0]].append(t[1])
    cui_terms = collections.defaultdict(list)
    for line in open(lp, encoding='utf-8'):
        try: d = json.loads(line)
        except Exception: continue
        terms = [x for x in [d.get('label')] + list(d.get('aliases') or []) if x]
        for cui in q2c.get(d.get('qid'), []):
            for t in terms:
                if t not in cui_terms[cui] and len(cui_terms[cui]) < 40: cui_terms[cui].append(t)
    for cui, terms in cui_terms.items():
        emit(out, 'UMLS', cui, terms[0], terms, 'wikidata'); stats['wikidata_UMLS'] += 1
    return True

def load_loinc_full(out, stats):
    p = os.path.join(LIC, 'loinc', 'Loinc.csv')
    if not os.path.exists(p): return None
    rd = csv.DictReader(open(p, encoding='utf-8-sig', errors='ignore'))
    for r in rd:
        if (r.get('STATUS') or 'ACTIVE').upper() not in ('ACTIVE', 'TRIAL'): continue
        code = r['LOINC_NUM']; name = r.get('LONG_COMMON_NAME') or r.get('SHORTNAME') or ''
        terms = [t for t in [name, r.get('SHORTNAME'), r.get('COMPONENT'), r.get('CONSUMER_NAME'), r.get('DisplayName')] if t]
        rel = r.get('RELATEDNAMES2') or ''
        terms += [t.strip() for t in rel.split(';') if t.strip()][:20]
        emit(out, 'LOINC', code, name, list(dict.fromkeys(terms)), 'loinc_full'); stats['full_LOINC'] += 1
    return True

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', default='index/concepts.jsonl')
    a = ap.parse_args()
    stats = collections.Counter()
    out = open(a.out + '.tmp', 'w', encoding='utf-8')
    have_umls = load_umls(out, stats)
    have_rf2 = None if have_umls else load_snomed_rf2(out, stats)
    have_loinc = load_loinc_full(out, stats)
    if not (have_umls or have_rf2):
        p = 'data/vocab/snomed_ols/snomed_terms.jsonl'
        if os.path.exists(p):
            for l in open(p, encoding='utf-8'):
                d = json.loads(l)
                if not d['id'] or not d['label']: continue
                emit(out, 'SNOMED_CT', d['id'], d['label'], [d['label']] + [s for s in d['synonyms'] if s and s != d['label']], 'snomed_ols')
                stats['ols_SNOMED_CT'] += 1
    if not (have_umls or have_loinc):
        p = 'data/vocab/loinc_ct.jsonl'
        if os.path.exists(p):
            for l in open(p, encoding='utf-8'):
                d = json.loads(l)
                name = d.get('name') or ''
                if name.lower().startswith('deprecated'):
                    stats['ct_LOINC_deprecated_skipped'] += 1
                    continue
                # Related-name fragments include component words ("Height", "Platelet") and
                # axis labels ("Random", "Point in time") that create false exact matches.
                terms = [t for t in [name, d.get('short')] if t]
                emit(out, 'LOINC', d['code'], name, list(dict.fromkeys(terms)), 'loinc_ct'); stats['ct_LOINC'] += 1
    # snapshot tags: add LOINC/UMLS names not already present (cheap, from challenge data)
    seen_loinc = set(); seen_umls = set()
    if os.path.exists(a.out):
        pass
    tag_rows = [json.loads(l) for l in open('index/onto_concepts.jsonl', encoding='utf-8')] if os.path.exists('index/onto_concepts.jsonl') else []
    if not have_umls:
        load_medgen(out, stats)
        load_wikidata(out, stats)
    if not have_umls:
        for d in tag_rows:
            src = d['src']
            if src.startswith('LOINC') and not (have_loinc):
                vocab = 'LOINC'
            elif src.startswith('UMLS'):
                vocab = 'UMLS'
            else:
                continue
            emit(out, vocab, d['id'], d['name'], [d['name']], 'dbgap_tags'); stats['tags_' + vocab] += 1
    if not have_umls:
        rp = 'data/vocab/rrf/RXNCONSO.RRF'
        rx = collections.defaultdict(lambda: {'names': [], 'pref': None})
        if os.path.exists(rp):
            for line in open(rp, encoding='utf-8', errors='ignore'):
                f = line.rstrip('\n').split('|')
                rxcui, sab, tty, name, supp = f[0], f[11], f[12], f[14], f[16]
                if supp == 'Y': continue
                e = rx[rxcui]
                if name not in e['names'] and len(e['names']) < 20: e['names'].append(name)
                if sab == 'RXNORM' and tty in ('IN', 'PIN', 'BN', 'SCD', 'SBD', 'SCDC', 'SBDC', 'SCDF', 'SBDF', 'GPCK', 'BPCK', 'MIN', 'SCDG', 'SBDG') and e['pref'] is None:
                    e['pref'] = name
            for cui, e in rx.items():
                emit(out, 'RxNorm', cui, e['pref'] or e['names'][0], e['names'], 'rxnorm_prescribe'); stats['rxnorm'] += 1
    out.close()
    # de-duplicate (vocab, code): merge terms, prefer licensed sources
    merged = {}
    order = {'umls': 0, 'snomed_rf2': 0, 'loinc_full': 0, 'snomed_ols': 1, 'loinc_ct': 1, 'rxnorm_prescribe': 1, 'dbgap_tags': 2, 'medgen': 1, 'medgen_snomed': 1, 'wikidata': 2}
    for l in open(a.out + '.tmp', encoding='utf-8'):
        d = json.loads(l); k = (d['vocab'], d['code'])
        if k not in merged:
            merged[k] = d
        else:
            m = merged[k]
            if order.get(d['src'], 3) < order.get(m['src'], 3):
                d['terms'] = list(dict.fromkeys(d['terms'] + m['terms']))[:60]; merged[k] = d
            else:
                m['terms'] = list(dict.fromkeys(m['terms'] + d['terms']))[:60]
    with open(a.out, 'w', encoding='utf-8') as fo:
        for d in merged.values(): fo.write(json.dumps(d, ensure_ascii=False) + '\n')
    os.remove(a.out + '.tmp')
    by = collections.Counter(k[0] for k in merged)
    print(json.dumps({'sources': stats, 'concepts_by_vocab': by, 'licensed_umls': bool(have_umls), 'licensed_snomed_rf2': bool(have_rf2), 'licensed_loinc_full': bool(have_loinc)}))

if __name__ == '__main__':
    main()
