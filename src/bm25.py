"""Minimal inverted-index BM25 (numpy-free scoring via postings)."""
import math, re, collections

TOKEN = re.compile(r"[a-z0-9]+")
STOP = set("a an the of and or in on for to with by from at as is are was were be been that which who whom whose this these those find show which dbgap studies study involving involved participants participant data include includes information about also have has do does their there any all".split())

def stem(t):
    for suf in ("ies",):
        if len(t) > 4 and t.endswith(suf): return t[:-3] + "y"
    if len(t) > 4 and t.endswith("s") and not t.endswith("ss"): return t[:-1]
    return t

def tokenize(text, stop=True):
    toks = [stem(t) for t in TOKEN.findall((text or "").lower())]
    return [t for t in toks if not (stop and t in STOP)]

class BM25:
    def __init__(self, docs, k1=1.2, b=0.75):
        self.k1, self.b = k1, b
        self.ids = []
        self.post = collections.defaultdict(list)
        self.dl = []
        for did, text in docs:
            tf = collections.Counter(tokenize(text))
            i = len(self.ids); self.ids.append(did)
            self.dl.append(sum(tf.values()))
            for t, c in tf.items(): self.post[t].append((i, c))
        self.avgdl = sum(self.dl) / max(1, len(self.dl))
        self.N = len(self.ids)

    def search(self, query, topk=100, qterms=None):
        terms = qterms if qterms is not None else tokenize(query)
        scores = collections.defaultdict(float)
        for t in set(terms):
            pl = self.post.get(t)
            if not pl: continue
            idf = math.log(1 + (self.N - len(pl) + 0.5) / (len(pl) + 0.5))
            for i, c in pl:
                dl = self.dl[i]
                scores[i] += idf * c * (self.k1 + 1) / (c + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
        ranked = sorted(scores.items(), key=lambda x: (-x[1], x[0]))[:topk]
        return [(self.ids[i], s) for i, s in ranked]
