"""Build one text profile per dbGaP study for Task 2 retrieval."""
import json, collections, os
os.makedirs('index', exist_ok=True)
studies = {}
for l in open('index/studies.jsonl'):
    d = json.loads(l); studies[d['accession']] = d
parts = collections.defaultdict(lambda: collections.defaultdict(list))
for l in open('index/datasets.jsonl'):
    d = json.loads(l)
    parts[d['study']]['ds'].append(' '.join(str(x) for x in [d.get('name') or '', d.get('description') or '']))
for l in open('index/genotype.jsonl'):
    d = json.loads(l)
    su = d.get('sample_use'); su = ' '.join(su) if isinstance(su, list) else (su or '')
    parts[d['study']]['geno'].append(' '.join(str(x) for x in [d.get('description') or '', d.get('array') or '', d.get('marker_type') or '', d.get('platform') or '', su]))
seen = collections.defaultdict(set)
for l in open('index/variables.jsonl'):
    d = json.loads(l)
    txt = ' '.join(str(x) for x in [d.get('name') or '', d.get('description') or ''])
    key = txt.lower()
    if key in seen[d['study']]: continue
    seen[d['study']].add(key)
    vals = d.get('values') or []
    if vals: txt += ' [' + '; '.join(vals[:25]) + ']'
    if d.get('units'): txt += ' (' + str(d['units']) + ')'
    parts[d['study']]['vars'].append(txt)
def s(x):
    if x is None: return ''
    if isinstance(x, list): return ' '.join(str(i) for i in x)
    return str(x)
with open('index/study_profiles.jsonl', 'w') as fo:
    for acc, d in studies.items():
        p = parts[acc]
        head = ' '.join([s(d.get('name'))] * 3 + [s(d.get('description')), s(d.get('study_design')), s(d.get('study_type')), ('main disease: ' + s(d.get('main_disease'))) * 2, s(d.get('disease_mesh_name')), 'population: ' + s(d.get('all_population')), 'consent: ' + s(d.get('consent_label')), 'subjects: ' + s(d.get('study_subject_count')), 'platform: ' + s(d.get('genotype_platform')), ('molecular data: ' + s(d.get('sample_use_display_name')) + ' ' + s(d.get('sample_use'))) * 2])
        fo.write(json.dumps({'accession': acc, 'head': head, 'ds': ' | '.join(p['ds']), 'geno': ' | '.join(sorted(set(p['geno']))), 'vars': ' | '.join(p['vars']),
                             'meta': {k: d.get(k) for k in ['name','study_design','study_type','main_disease','study_subject_count','all_population','consent_label','genotype_platform']}}) + '\n')
print('profiles', len(studies))
