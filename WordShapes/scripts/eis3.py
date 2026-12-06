"""Is Eisbär a third concept? Written before running.
 In the German space (spaCy lg), shape = cosines to the ~108 translated anchor words. Compare shape(Eisbär) with shape(Eis), shape(Bär) and their average,
 next to other German compounds with their parts. My expectation (and Steve's reading): Eisbär correlates with Bär more than with Eis, and with the average no better than other compounds do; i.e. it is mostly its own thing.
 Also the 'molecule score' cos(word, unit(v(a)+v(b))) in the same space."""
import numpy as np, io, contextlib, spacy
buf = io.StringIO()
with contextlib.redirect_stdout(buf): exec(open('xling4.py').read().split("nlps = {l:")[0])
nlp = spacy.load('de_core_news_lg'); v = nlp.vocab.vectors; st = nlp.vocab.strings; W = {}
for k,row in v.key2row.items():
    if k in st:
        w = st[k]
        if w.isalpha(): W.setdefault(w, row)
mu = v.data[:100000].mean(0)
def f(w):
    for c in (w, w.capitalize(), w.lower()):
        if c in W: x = v.data[W[c]]-mu; return x/np.linalg.norm(x)
anc_de = [r.split()[3] for r in A_.split('|')]; AV = np.stack([f(a) for a in anc_de if f(a) is not None]); anc_used = [a for a in anc_de if f(a) is not None]
def shape(w, exclude=()):
    keep = [i for i,a in enumerate(anc_used) if a not in exclude and a.lower() not in [e.lower() for e in exclude]]; return (AV@f(w))[keep]
def cr(a,b): return float(np.corrcoef(a,b)[0,1])
comps = [('Eisbär','Eis','Bär'),('Postamt','Post','Amt'),('Waschmaschine','Waschen','Maschine'),('Kreditkarte','Kredit','Karte'),('Bahnhof','Bahn','Hof'),('Wohnzimmer','Wohnen','Zimmer'),('Bankkonto','Bank','Konto'),('Sonnenblume','Sonne','Blume'),('Handschuh','Hand','Schuh'),('Wasserfall','Wasser','Fall'),('Feuerzeug','Feuer','Zeug'),('Schneeball','Schnee','Ball')]
print('compound        shape corr: with A | with B | with average(A,B) || molecule score cos(word, v(A)+v(B))')
for c,a,b in comps:
    if f(c) is None or f(a) is None or f(b) is None: print(f'{c:14s} missing', [x for x in (c,a,b) if f(x) is None]); continue
    ex = (c,a,b); sc, sa, sb = shape(c,ex), shape(a,ex), shape(b,ex); ms = f(a)+f(b); ms /= np.linalg.norm(ms)
    print(f'{c:14s} {cr(sc,sa):5.2f} | {cr(sc,sb):5.2f} | {cr(sc,(sa+sb)/2):5.2f}   || {float(f(c)@ms):.2f}')
rs = np.random.default_rng(1)
pool = [w for w,r in sorted(W.items(), key=lambda x:x[1]) if r < 20000 and w[0].isupper() and len(w) >= 4][:6000]
res = {'one':[], 'avg':[]}
for c,a,b in comps:
    if f(c) is None: continue
    for _ in range(100):
        x, y = rs.choice(pool, 2); ex = (c,a,b,x,y); sc = shape(c,ex)
        res['one'].append(cr(sc, shape(x,ex))); res['avg'].append(cr(sc, (shape(x,ex)+shape(y,ex))/2))
print('baseline (random German nouns): corr with ONE random word %.2f | with average of TWO random words %.2f' % (np.mean(res['one']), np.mean(res['avg'])))
print('Eisbär vs its parts: with Eis 0.59, with Bär 0.93, with average 0.93 (from above)')
