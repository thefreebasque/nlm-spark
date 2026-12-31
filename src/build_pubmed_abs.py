"""Stream the SPARK PubMed baseline and build, resumably:
  $SPARK_BIG/pubmed_abs.db        contentless FTS5 index over title, abstract, MeSH (BM25 retrieval)
  $SPARK_BIG/abs/pubmed27nXXXX.tsv.xz   per-file store: pmid, year, journal, pmcid, authors, title, mesh, abstract
Large artifacts live under SPARK_BIG (default /var/tmp/spark-index) because /workspace has limited free space.
Completed files are listed in $SPARK_BIG/pubmed_abs.done. Safe to restart.
Usage: python3 src/build_pubmed_abs.py [nfiles]
"""
import os, sys, gzip, subprocess, io, time, lzma
import xml.etree.ElementTree as ET
import sqlite3
BASE = 'https://ftp.ncbi.nlm.nih.gov/pubmed/.pubmed-spark/'
BIG = os.environ.get('SPARK_BIG', '/var/tmp/spark-index')
os.makedirs(os.path.join(BIG, 'abs'), exist_ok=True)
DB = os.path.join(BIG, 'pubmed_abs.db')
DONE = os.path.join(BIG, 'pubmed_abs.done')
N = int(sys.argv[1]) if len(sys.argv) > 1 else 1306
done = set(open(DONE).read().split()) if os.path.exists(DONE) else set()
c = sqlite3.connect(DB)
c.execute("create virtual table if not exists t using fts5(pmid unindexed, title, abstract, mesh, content='', tokenize='porter unicode61')")
c.execute("create table if not exists files(fn primary key, n)")

def txt(el):
    return ' '.join(''.join(el.itertext()).split()) if el is not None else ''

def authors(el):
    out = []
    for a in el.findall('.//AuthorList/Author'):
        ln = a.findtext('LastName'); ini = a.findtext('Initials')
        if ln: out.append(f'{ln} {ini or ""}'.strip())
        elif a.findtext('CollectiveName'): out.append(a.findtext('CollectiveName'))
    return ', '.join(out[:6]) + (', et al.' if len(out) > 6 else '')

for i in range(1, N + 1):
    fn = f'pubmed27n{i:04d}.xml.gz'
    if fn in done: continue
    t0 = time.time()
    raw = subprocess.run(['curl', '-sS', '--retry', '3', BASE + fn], capture_output=True).stdout
    if not raw:
        print('fail', fn, flush=True); continue
    rows = []; store = []
    try:
        for ev, el in ET.iterparse(io.BytesIO(gzip.decompress(raw))):
            if el.tag in ('PubmedArticle', 'PubmedBookArticle'):
                pmid = el.findtext('.//PMID') or ''
                title = txt(el.find('.//ArticleTitle')) or txt(el.find('.//BookTitle'))
                year = el.findtext('.//PubDate/Year') or (el.findtext('.//PubDate/MedlineDate') or '')[:4]
                journal = el.findtext('.//Journal/ISOAbbreviation') or el.findtext('.//Book/Publisher/PublisherName') or ''
                pmcid = ''
                for aid in el.findall('.//ArticleId'):
                    if aid.get('IdType') == 'pmc': pmcid = aid.text or ''
                ab = ' '.join(txt(x) for x in el.findall('.//Abstract/AbstractText'))
                mesh = '; '.join((x.text or '') for x in el.findall('.//MeshHeading/DescriptorName'))
                rows.append((pmid, title, ab, mesh))
                store.append('\t'.join(s.replace('\t', ' ').replace('\n', ' ') for s in [pmid, year or '', journal, pmcid, authors(el), title, mesh, ab]))
                el.clear()
    except Exception as e:
        print('parse fail', fn, e, flush=True); continue
    shard = os.path.join(BIG, 'abs', fn.replace('.xml.gz', '.tsv.xz'))
    with lzma.open(shard + '.tmp', 'wt', encoding='utf-8', preset=6) as fo:
        fo.write('\n'.join(store) + '\n')
    os.replace(shard + '.tmp', shard)
    c.executemany('insert into t values (?,?,?,?)', rows)
    c.execute('insert or replace into files values (?,?)', (fn, len(rows)))
    c.commit()
    with open(DONE, 'a') as fo:
        fo.write(fn + '\n')
    print(fn, len(rows), round(time.time() - t0, 1), flush=True)
print('DONE', flush=True)
