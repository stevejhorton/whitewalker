"""Is 'large' a bad word or a bad pairing?  Steve: try synonyms like 'big'.
Query words: large, big, huge, tiny, small (+ old, new, high, low as reference rows from the pool). English shape = cosine to the 108 anchors. For each language,
the right answer is ANY of several common translations (all must be in the candidate list); rank = 1 + number of wrong candidates that match better than the best right one.
Pre-registered: H1: 'big' and 'huge' rank better than 'large' in most languages (English 'large' is the odd one). H2: 'tiny' is no better than 'small'.
Reported even if wrong. Candidates = pool of 139 translated anchor/test words per language (+ the extra translations)."""
import numpy as np, collections, spacy
from spacy.vocab import Vocab
src = open('xling3.py').read().split("nlps = ")[0]; exec(src)
def L2(x): return x / (np.linalg.norm(x) + 1e-12)
ZK = open('xzhko.py').read().split('ZK = """')[1].split('"""')[0]
TRZK = {r.split()[0]: {'zh': r.split()[1], 'ko': r.split()[2]} for r in ZK.split('|')}
EXTRA = {  # english: {lang: [acceptable translations]}
 'large': {'es': ['grande'], 'fr': ['grand'], 'de': ['groß'], 'zh': ['大'], 'ko': ['크다']},
 'big':   {'es': ['grande', 'gran'], 'fr': ['grand', 'gros'], 'de': ['groß'], 'zh': ['大'], 'ko': ['크다']},
 'huge':  {'es': ['enorme', 'inmenso'], 'fr': ['énorme', 'immense'], 'de': ['riesig', 'enorm'], 'zh': ['巨大', '庞大'], 'ko': ['거대하다', '엄청나다']},
 'small': {'es': ['pequeño', 'chico'], 'fr': ['petit'], 'de': ['klein'], 'zh': ['小'], 'ko': ['작다']},
 'tiny':  {'es': ['diminuto', 'minúsculo'], 'fr': ['minuscule'], 'de': ['winzig'], 'zh': ['微小', '极小'], 'ko': ['작다', '조그맣다']},
}
nl = {l: spacy.load(f'{l}_core_news_md') for l in ('es', 'fr', 'de')}
base = '/tmp/zh/'
VV = {'zh': Vocab().from_disk(base + 'x/zh_core_web_lg/zh_core_web_lg-3.8.0/vocab'), 'ko': Vocab().from_disk(base + 'k/ko_core_news_lg/ko_core_news_lg-3.8.0/vocab')}
def raw(l, w):
    if l in nl:
        for c in (w, w.lower(), w.capitalize()):
            if nl[l].vocab[c].has_vector: return nl[l].vocab[c].vector.copy()
        return None
    for c in ([w, w[:-1]] if (l == 'ko' and w.endswith('다')) else [w]):
        if VV[l][c].has_vector: return VV[l][c].vector.copy()
    return None
mu = {l: (nl[l].vocab.vectors.data.mean(0) if l in nl else VV[l].vectors.data.mean(0)) for l in ('es','fr','de','zh','ko')}
idx = {'es': 1, 'fr': 2, 'de': 3}
def foreign(l, r, en):
    return r[idx[l]] if l in idx else TRZK[en][l]
names = {'es': 'Spanish', 'fr': 'French', 'de': 'German', 'zh': 'Chinese', 'ko': 'Korean'}
results = collections.defaultdict(dict)
for lang in ('es', 'fr', 'de', 'zh', 'ko'):
    items = []
    for r, kind in rows_:
        f = foreign(lang, r, r[0]) if (lang in idx or r[0] in TRZK) else None
        e = vec(G, gi, muG, PG, r[0]); fv_ = raw(lang, f) if f else None
        if e is None or fv_ is None: continue
        items.append((r[0], f, kind, e, L2(fv_ - mu[lang])))
    cnt = collections.Counter(tuple(np.round(x[4][:6], 5)) for x in items)
    items = [x for x in items if cnt[tuple(np.round(x[4][:6], 5))] == 1]
    anc = [i for i, x in enumerate(items) if x[2] == 'A']
    E = np.stack([x[3] for x in items]); E = E / np.linalg.norm(E, axis=1)[:, None]
    # candidate list: pool translations + extra translations
    cand = [(x[1], x[4], (anc.index(i) if i in anc else None)) for i, x in enumerate(items)]
    have = {c[0] for c in cand}
    for q, tr in EXTRA.items():
        for w in tr[lang]:
            if w not in have:
                v = raw(lang, w)
                if v is not None: cand.append((w, L2(v - mu[lang]), None)); have.add(w)
    Fa = np.stack([items[i][4] for i in anc]); words = [c[0] for c in cand]
    for q, tr in EXTRA.items():
        eq = vec(G, gi, muG, PG, q); eq = eq / np.linalg.norm(eq); sq = E[anc] @ eq
        cs = []
        for (w, fvec_, own) in cand:
            sf = Fa @ fvec_; keep = [k for k in range(len(anc)) if k != own]; a = sq[keep] - sq[keep].mean(); b = sf[keep] - sf[keep].mean()
            cs.append(float(a @ b / np.linalg.norm(a) / np.linalg.norm(b)))
        cs = np.array(cs); good = [i for i, w in enumerate(words) if w in tr[lang]]
        if not good: results[q][lang] = None; continue
        best = max(good, key=lambda i: cs[i]); rank = 1 + sum(1 for i in range(len(words)) if i not in good and cs[i] > cs[best])
        results[q][lang] = (rank, len(words), cs[best], words[best])
print('rank of the best right translation among ~140 candidates (1 = best)')
print('word   ' + ''.join(f'{names[l]:>14s}' for l in names))
for q in EXTRA:
    print(f'{q:7s}' + ''.join((f'{results[q][l][0]:>5d} ({results[q][l][2]:+.2f})  ' if results[q].get(l) else '       n/a      ') for l in names))
