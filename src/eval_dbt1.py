"""Score dbGaP Task 1 output against gold mappings (official sample), MAA-style all-or-nothing per variable.
A variable is correct if the set of predicted (vocab, code) pairs equals the gold set. Also reports partial overlap."""
import json, sys
def codes(mt):
    s = set()
    for k, v in mt.items():
        if k.endswith('_targets'):
            for x in v or []:
                s.add((k, str(x).split('|')[0].strip()))
    if mt.get('ONT_NONE'): s.add(('ONT_NONE', 'ONT_NONE'))
    return s
gold = {}
for l in open(sys.argv[1]):
    if l.strip():
        d = json.loads(l); gold[d['metadata']['mapping_id']] = (d['source_variable'], codes(d['mapping_targets']))
trace = {}
if len(sys.argv) > 3:
    for l in open(sys.argv[3]):
        d = json.loads(l); trace[d['id']] = d['method']
ok = 0; part = 0
for l in open(sys.argv[2]):
    if not l.strip(): continue
    d = json.loads(l); mid = d['metadata']['mapping_id']
    sv, g = gold[mid]; p = codes(d['mapping_targets'])
    hit = p == g; ok += hit; part += bool(p & g)
    print(json.dumps({'id': mid, 'var': sv.get('variable_name'), 'ok': hit, 'overlap': bool(p & g), 'method': trace.get(mid), 'pred': sorted(p), 'gold': sorted(g)}))
print(json.dumps({'n': len(gold), 'exact_set_match': ok, 'any_overlap': part, 'MAA': round(ok / len(gold), 4)}))
