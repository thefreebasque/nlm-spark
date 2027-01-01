"""Read per-file PubMed shards written by build_pubmed_abs.py.
Some records contain line breaks inside fields (e.g. collective author names), so records are reassembled:
a new record starts on a line whose first field is a numeric PMID and that has at least 8 tab-separated fields.
"""
import lzma, re
START = re.compile(r'^\d+\t\d{0,4}\t')

def read_shard(path):
    recs = []
    with lzma.open(path, 'rt', encoding='utf-8') as f:
        for line in f:
            line = line.rstrip('\n')
            if START.match(line) and line.count('\t') >= 2:
                recs.append(line)
            elif recs:
                recs[-1] += ' ' + line
            elif line.strip():
                recs.append(line)
    for r in recs:
        p = r.split('\t')
        if len(p) < 8: p += [''] * (8 - len(p))
        yield p[:8]
