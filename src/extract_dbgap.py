"""Flatten the SPARK dbGaP snapshot into compact JSONL tables.
Outputs (index/): variables.jsonl, studies.jsonl, datasets.jsonl, genotype.jsonl, onto_concepts.jsonl
Usage: python3 src/extract_dbgap.py [snapshot_root]
"""
import os, sys, json, gzip, re, html, collections
ROOT = sys.argv[1] if len(sys.argv) > 1 else 'data/dbgap_snapshot/dbgap'
OUT = 'index'
os.makedirs(OUT, exist_ok=True)

def lst(x):
    if x is None: return []
    return x if isinstance(x, list) else [x]

def load(p):
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return None

def parse_dict(path):
    """data_dict.xml -> {phv_no_version: {unit, values:[...]}}"""
    try:
        import xml.etree.ElementTree as ET
        out = {}
        for ev, el in ET.iterparse(path):
            if el.tag == 'variable':
                vid = (el.get('id') or '').split('.')[0]
                unit = el.findtext('unit')
                vals = [ (v.text or '').strip() for v in el.findall('value') ]
                desc = el.findtext('description')
                out[vid] = {'unit': unit, 'values': vals[:60], 'dd_desc': desc}
                el.clear()
        return out
    except Exception as e:
        return {}

studies_out = open(f'{OUT}/studies.jsonl', 'w')
vars_out = open(f'{OUT}/variables.jsonl', 'w')
ds_out = open(f'{OUT}/datasets.jsonl', 'w')
geno_out = open(f'{OUT}/genotype.jsonl', 'w')
concepts = {}
nv = 0
sroot = os.path.join(ROOT, 'studies')
for s in sorted(os.listdir(sroot)):
    sd = os.path.join(sroot, s)
    sj = load(os.path.join(sd, f'{s}.json'))
    if not sj: continue
    f = sj['fields']
    st = {k: f.get(k) for k in ['accession','name','description','study_design','study_type','main_disease','disease_mesh_id','disease_mesh_name','study_subject_count','parent_study_accession','consent_label','consent_abbrev','all_population','genotype_platform','sample_use_display_name','sample_use','primary_ic','study_variable_count']}
    st['accession'] = s
    studies_out.write(json.dumps(st) + '\n')
    dd = {}
    pd_ = os.path.join(sd, 'pheno_datasets')
    if os.path.isdir(pd_):
        for fn in os.listdir(pd_):
            p = os.path.join(pd_, fn)
            if fn.endswith('.data_dict.xml'):
                dd.update(parse_dict(p))
            elif fn.endswith('.json'):
                x = load(p)
                if x:
                    g = x['fields']
                    ds_out.write(json.dumps({'study': s, 'accession': g.get('accession'), 'name': g.get('name'), 'description': g.get('description'), 'dataset_contains': g.get('dataset_contains')}) + '\n')
    gd = os.path.join(sd, 'genotype_datasets')
    if os.path.isdir(gd):
        for fn in os.listdir(gd):
            if fn.endswith('.json'):
                x = load(os.path.join(gd, fn))
                if x:
                    g = x['fields']
                    geno_out.write(json.dumps({'study': s, 'accession': g.get('accession'), 'name': g.get('genotype_dataset_name') or g.get('name'), 'description': g.get('genotype_dataset_description') or g.get('description'), 'array': g.get('genotype_array'), 'marker_type': g.get('genotype_markerset_type'), 'platform': g.get('genotype_chip_manufacture'), 'sample_use': g.get('genotype_sample_use_display_name') or g.get('genotype_sample_use')}) + '\n')
    vd = os.path.join(sd, 'variables')
    if os.path.isdir(vd):
        for fn in os.listdir(vd):
            if not fn.endswith('.json'): continue
            x = load(os.path.join(vd, fn))
            if not x: continue
            g = x['fields']
            acc = g.get('accession') or fn[:-5]
            tags = []
            for combo in lst(g.get('ontology_info_combo')):
                parts = [p.strip() for p in str(combo).split('|')]
                if len(parts) >= 3:
                    tags.append({'src': parts[0], 'id': parts[1], 'name': parts[2]})
                    key = (parts[0], parts[1])
                    c = concepts.setdefault(key, {'src': parts[0], 'id': parts[1], 'names': collections.Counter(), 'n': 0})
                    c['names'][parts[2]] += 1; c['n'] += 1
            phv = acc.split('.')[0]
            d = dd.get(phv, {})
            rec = {'study': s, 'accession': acc, 'name': g.get('name'), 'description': g.get('description'),
                   'type': g.get('variable_data_type'), 'units': g.get('variable_units') if g.get('variable_units') != 'Not Provided' else d.get('unit'),
                   'dataset': g.get('dataset_accession'), 'dataset_name': g.get('dataset_name'),
                   'values': d.get('values', []), 'tags': tags}
            if d.get('dd_desc') and d.get('dd_desc') != g.get('description'):
                rec['dd_desc'] = d.get('dd_desc')
            vars_out.write(json.dumps(rec) + '\n')
            nv += 1
with open(f'{OUT}/onto_concepts.jsonl', 'w') as fo:
    for c in concepts.values():
        fo.write(json.dumps({'src': c['src'], 'id': c['id'], 'name': c['names'].most_common(1)[0][0], 'n': c['n']}) + '\n')
print('variables', nv, 'tagged concepts', len(concepts))
