"""Rule-based facet detection for dbGaP Task 2 information needs, and per-study facet checks.
Each facet is a (name, query_pattern, study_check) triple. Study checks look at structured metadata
(main disease, molecular data types, study design, population) and at variable text."""
import re

MOL = {  # facet -> regex over study molecular-data text
    'wgs': r'\bwgs\b|whole genome seq',
    'wxs': r'\bwxs\b|exome',
    'rnaseq': r'rna-seq|rna seq|transcriptom',
    'genotype': r'genotype|genotyping|snp',
}
DESIGN = {'case-control': r'case[- ]control', 'cohort': r'\bcohort', 'case set': r'case set|case-only'}
POPS = {'african american': r'african american|black', 'hispanic': r'hispanic|latino', 'asian': r'\basian', 'european': r'european|white'}

def detect_facets(need):
    low = need.lower()
    facets = []
    if re.search(r"whole[- ]genom(e|ic) sequenc|\bwgs\b", low): facets.append(('mol', 'wgs'))
    if re.search(r"exome|\bwxs\b", low): facets.append(('mol', 'wxs'))
    if re.search(r"rna-seq|transcriptom", low): facets.append(('mol', 'rnaseq'))
    if re.search(r"genotyp", low) and not any(f[1] == 'wgs' for f in facets): facets.append(('mol', 'genotype'))
    if 'affymetrix' in low: facets.append(('platform', 'affymetrix'))
    if 'illumina' in low: facets.append(('platform', 'illumina'))
    for k, pat in DESIGN.items():
        if re.search(pat, low): facets.append(('design', k))
    for k, pat in POPS.items():
        if re.search(pat, low): facets.append(('pop', k))
    if re.search(r"\badults?\b", low): facets.append(('age', 'adult'))
    if re.search(r"\bchildren\b|\bpediatric\b", low): facets.append(('age', 'child'))
    if re.search(r"\bwomen\b|\bfemale", low): facets.append(('sex', 'female'))
    if re.search(r"\bmen\b|\bmale\b", low) and not re.search(r"\bwomen\b|\bfemale", low): facets.append(('sex', 'male'))
    m = re.search(r"at least ([\d,]+) (participants|subjects|individuals)", low)
    if m: facets.append(('minsubj', int(m.group(1).replace(',', ''))))
    if 'primary disease' in low or 'primary condition' in low or 'focused on' in low or 'related to' in low:
        facets.append(('primary', None))
    if 'secondary' in low or 'rather than the main' in low:
        facets.append(('secondary', None))
    return facets

def study_text(p):
    return p.get('_all')

def check(facet, p, need):
    kind, val = facet
    meta = p['meta']; head = p['head'].lower()
    allv = p['_all']
    if kind == 'mol':
        return bool(re.search(MOL[val], p['_mol']))
    if kind == 'platform':
        return val in p['_geno'] or val in head
    if kind == 'design':
        return bool(re.search(DESIGN[val], (str(meta.get('study_design')) + ' ' + str(meta.get('study_type'))).lower()))
    if kind == 'pop':
        return bool(re.search(POPS[val], (str(meta.get('all_population')) + ' ' + allv).lower()))
    if kind == 'age':
        return True  # weak signal; handled by text
    if kind == 'sex':
        return val in allv
    if kind == 'minsubj':
        try: return int(str(meta.get('study_subject_count')).replace(',', '')) >= val
        except Exception: return False
    if kind == 'primary':
        md = str(meta.get('main_disease') or '').lower()
        toks = [t for t in re.findall(r'[a-z0-9]+', md) if len(t) > 3]
        if not toks: return False
        nl = need.lower()
        return sum(1 for t in toks if t in nl) >= max(1, len(toks) - 1)
    if kind == 'secondary':
        md = str(meta.get('main_disease') or '').lower()
        toks = [t for t in re.findall(r'[a-z0-9]+', md) if len(t) > 3]
        nl = need.lower()
        # disease mentioned in need but NOT the main disease, and present somewhere in the study
        return not (toks and all(t in nl for t in toks))
    return False
