"""Harvest LOINC codes and names from the public NLM Clinical Table Search Service (LOINC API).
Development copy for the lexicon; see README for licensing (LOINC license / runtime LOINC API allowance)."""
import json, urllib.request, urllib.parse, time, itertools, string, os
BASE = 'https://clinicaltables.nlm.nih.gov/api/loinc_items/v3/search'
DF = 'LOINC_NUM,LONG_COMMON_NAME,SHORTNAME,RELATEDNAMES2,COMPONENT'
def q(terms, offset):
    url = BASE + '?' + urllib.parse.urlencode({'terms': terms, 'maxList': 500, 'offset': offset, 'df': DF})
    import subprocess
    for a in range(5):
        try:
            out = subprocess.run(['curl', '-s', '--max-time', '20', url], capture_output=True, timeout=30).stdout
            return json.loads(out)
        except Exception: time.sleep(2 + 2 * a)
    return None
seen = {}
def crawl(prefix):
    first = q(prefix, 0)
    if not first: return
    total = first[0]
    if total > 7400 and len(prefix) < 4:
        print("split", repr(prefix), total, flush=True)
        for ch in string.ascii_lowercase + string.digits:
            crawl(prefix + ch)
        return
    off = 0
    d = first
    while d and d[1]:
        for code, row in zip(d[1], d[3]):
            seen[code] = row
        off += len(d[1])
        if off >= total or off >= 7500: break
        d = q(prefix, off)
for ch in string.ascii_lowercase + string.digits:
    crawl(ch)
    print(ch, len(seen), flush=True)
with open('data/vocab/loinc_ct.jsonl', 'w') as fo:
    for code, row in seen.items():
        fo.write(json.dumps({'code': code, 'name': row[1], 'short': row[2], 'related': row[3], 'component': row[4]}) + '\n')
print('DONE', len(seen))
