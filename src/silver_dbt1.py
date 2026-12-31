"""Silver evaluation for dbGaP Task 1 using dbGaP's own curated LOINC-NLM tags as proxy labels.
The target variable's own tags are hidden from the system (they are removed from the in-memory variable table),
so this measures generalization, not tag lookup. Proxy labels are not expert SPARK labels."""
import json, sys, os, random, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dbt1_run import D1, norm
N = int(sys.argv[1]) if len(sys.argv) > 1 else 300
m = D1('index/concepts.jsonl', 'index/variables.jsonl')
pool = []
for acc, v in m.vars.items():
    lo = [t for t in v.get('tags', []) if t['src'] == 'LOINC-NLM']
    if len(lo) == 1 and v.get('description'):
        pool.append((acc, v, lo[0]['id']))
random.Random(7).shuffle(pool)
pool = pool[:N]
res = collections.Counter(); by = collections.defaultdict(collections.Counter)
for acc, v, gold in pool:
    saved = v['tags']; v['tags'] = []
    # also hide identical-description copies' tags? keep them: propagation from other studies is a legitimate signal
    sv = {'study_accession': v['study'], 'variable_accession': acc, 'variable_name': v.get('name'), 'variable_description': v.get('description')}
    tg, how = m.map(sv)
    v['tags'] = saved
    pred = set()
    if tg:
        for voc, lst in tg.items():
            for x in lst: pred.add((voc, x.split('|')[0].strip()))
    ok = ('LOINC', gold) in pred and len(pred) == 1
    res['n'] += 1; res['ok'] += ok; res['hit_any'] += (('LOINC', gold) in pred)
    by[how]['n'] += 1; by[how]['ok'] += ok
print(json.dumps({'silver_n': res['n'], 'exact': res['ok'], 'gold_in_pred': res['hit_any'], 'silver_acc': round(res['ok'] / max(1, res['n']), 4),
                  'by_method': {k: dict(v) for k, v in by.items()}}))
