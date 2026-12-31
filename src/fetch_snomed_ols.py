import json, urllib.request, time, os, sys
from concurrent.futures import ThreadPoolExecutor
D = 'data/vocab/snomed_ols/pages'
os.makedirs(D, exist_ok=True)
TOTAL = 7530
def get(page):
    p = f'{D}/{page:05d}.json'
    if os.path.exists(p) and os.path.getsize(p) > 10: return
    url = f'https://www.ebi.ac.uk/ols4/api/ontologies/snomed/terms?size=500&page={page}'
    for attempt in range(6):
        try:
            d = json.load(urllib.request.urlopen(url, timeout=60))
            json.dump([{ 'id': (t.get('obo_id') or '').replace('SNOMED:', ''), 'label': t.get('label'), 'synonyms': t.get('synonyms') or [], 'obs': t.get('is_obsolete')} for t in d.get('_embedded', {}).get('terms', [])], open(p, 'w'))
            return
        except Exception:
            time.sleep(2 + attempt * 2)
    print('failed', page, flush=True)
with ThreadPoolExecutor(12) as ex:
    for i, _ in enumerate(ex.map(get, range(TOTAL))):
        if i % 500 == 0: print('done', i, flush=True)
n = 0
with open('data/vocab/snomed_ols/snomed_terms.jsonl', 'w') as out:
    for page in range(TOTAL):
        p = f'{D}/{page:05d}.json'
        if not os.path.exists(p): continue
        for t in json.load(open(p)):
            if t.get('obs'): continue
            out.write(json.dumps({'id': t['id'], 'label': t['label'], 'synonyms': t['synonyms']}) + '\n'); n += 1
print('DONE', n)
