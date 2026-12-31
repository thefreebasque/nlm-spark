"""Stream the SPARK PubMed baseline (https://ftp.ncbi.nlm.nih.gov/pubmed/.pubmed-spark/) and keep a compact
title/metadata table without storing the XML. Resumable: completed files are recorded in done.txt.
Output: index/pubmed_titles.tsv  (pmid, year, journal, pubtypes, pmcid, title)  + index/pubmed_titles.offsets? no.
"""
import os, sys, gzip, json, subprocess, io, time
import xml.etree.ElementTree as ET
BASE = 'https://ftp.ncbi.nlm.nih.gov/pubmed/.pubmed-spark/'
OUT = 'index/pubmed_titles.tsv'
DONE = 'index/pubmed_titles.done'
N = int(sys.argv[1]) if len(sys.argv) > 1 else 1306
done = set(open(DONE).read().split()) if os.path.exists(DONE) else set()
for i in range(1, N + 1):
    fn = f'pubmed27n{i:04d}.xml.gz'
    if fn in done: continue
    t0 = time.time()
    raw = subprocess.run(['curl', '-sS', '--retry', '3', BASE + fn], capture_output=True).stdout
    if not raw:
        print('fail', fn, flush=True); continue
    rows = []
    try:
        for ev, el in ET.iterparse(io.BytesIO(gzip.decompress(raw))):
            if el.tag in ('PubmedArticle', 'PubmedBookArticle'):
                pmid = el.findtext('.//PMID') or ''
                title = ' '.join(''.join(el.find('.//ArticleTitle').itertext()).split()) if el.find('.//ArticleTitle') is not None else ''
                if not title:
                    bt = el.find('.//BookTitle')
                    title = ' '.join(''.join(bt.itertext()).split()) if bt is not None else ''
                year = el.findtext('.//PubDate/Year') or (el.findtext('.//PubDate/MedlineDate') or '')[:4]
                journal = el.findtext('.//Journal/ISOAbbreviation') or el.findtext('.//Book/Publisher/PublisherName') or ''
                pts = ';'.join(x.text or '' for x in el.findall('.//PublicationType'))
                pmcid = ''
                for aid in el.findall('.//ArticleId'):
                    if aid.get('IdType') == 'pmc': pmcid = aid.text or ''
                rows.append('\t'.join([pmid, year, journal, pts, pmcid, title.replace('\t', ' ')]))
                el.clear()
    except Exception as e:
        print('parse fail', fn, e, flush=True); continue
    with open(OUT, 'a') as fo:
        fo.write('\n'.join(rows) + '\n')
    with open(DONE, 'a') as fo:
        fo.write(fn + '\n')
    print(fn, len(rows), round(time.time() - t0, 1), flush=True)
print('DONE')
