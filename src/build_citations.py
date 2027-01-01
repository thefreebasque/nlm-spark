"""Stream the SPARK PubMed baseline and store reference lists (citing PMID -> cited PMIDs) per file.
Output: $SPARK_BIG/cites/pubmed27nXXXX.tsv.xz with lines 'citing_pmid<TAB>cited1,cited2,...'. Resumable.
Usage: python3 src/build_citations.py [nfiles]
"""
import os, sys, gzip, subprocess, io, time, lzma
import xml.etree.ElementTree as ET
BASE = 'https://ftp.ncbi.nlm.nih.gov/pubmed/.pubmed-spark/'
BIG = os.environ.get('SPARK_BIG', '/var/tmp/spark-index')
D = os.path.join(BIG, 'cites'); os.makedirs(D, exist_ok=True)
DONE = os.path.join(BIG, 'citations.done')
N = int(sys.argv[1]) if len(sys.argv) > 1 else 1306
done = set(open(DONE).read().split()) if os.path.exists(DONE) else set()
for i in range(1, N + 1):
    fn = f'pubmed27n{i:04d}.xml.gz'
    if fn in done: continue
    t0 = time.time()
    raw = subprocess.run(['curl', '-sS', '--retry', '3', BASE + fn], capture_output=True).stdout
    if not raw:
        print('fail', fn, flush=True); continue
    lines = []
    try:
        for ev, el in ET.iterparse(io.BytesIO(gzip.decompress(raw))):
            if el.tag in ('PubmedArticle', 'PubmedBookArticle'):
                pmid = el.findtext('.//PMID') or ''
                cited = []
                for r in el.findall('.//ReferenceList/Reference'):
                    for a in r.findall('.//ArticleId'):
                        if a.get('IdType') == 'pubmed' and a.text and a.text.strip().isdigit():
                            cited.append(a.text.strip())
                if cited and pmid:
                    lines.append(pmid + '\t' + ','.join(cited))
                el.clear()
    except Exception as e:
        print('parse fail', fn, e, flush=True); continue
    shard = os.path.join(D, fn.replace('.xml.gz', '.tsv.xz'))
    with lzma.open(shard + '.tmp', 'wt', encoding='utf-8') as fo:
        fo.write('\n'.join(lines) + ('\n' if lines else ''))
    os.replace(shard + '.tmp', shard)
    with open(DONE, 'a') as fo:
        fo.write(fn + '\n')
    print(fn, len(lines), round(time.time() - t0, 1), flush=True)
print('DONE', flush=True)
