"""Score a dbGaP Task 2 output against the official sample answers (binary relevance, NDCG over full list)."""
import json, math, sys
gold = {}
for l in open(sys.argv[1]):
    if l.strip():
        d = json.loads(l); gold[d['metadata']['info_need_id']] = d['results']
pred = {}
for l in open(sys.argv[2]):
    if l.strip():
        d = json.loads(l); pred[d['metadata']['info_need_id']] = d['results']
def ndcg(p, g):
    gs = set(g)
    dcg = sum(1 / math.log2(i + 2) for i, a in enumerate(p) if a in gs)
    idcg = sum(1 / math.log2(i + 2) for i in range(min(len(gs), len(p)) if len(p) < len(gs) else len(gs)))
    return dcg / idcg if idcg else 0.0
tot = []; 
for q, g in gold.items():
    p = pred.get(q, [])
    hit = len(set(p) & set(g))
    r = {'id': q, 'gold': len(g), 'returned': len(p), 'hits': hit, 'recall': round(hit / len(g), 3) if g else None,
         'precision': round(hit / len(p), 3) if p else None, 'ndcg': round(ndcg(p, g), 4),
         'recall@len_gold': round(len(set(p[:len(g)]) & set(g)) / len(g), 3) if g else None}
    tot.append(r); print(json.dumps(r))
print(json.dumps({'mean_ndcg': round(sum(r['ndcg'] for r in tot) / len(tot), 4), 'mean_recall': round(sum(r['recall'] or 0 for r in tot) / len(tot), 4)}))
