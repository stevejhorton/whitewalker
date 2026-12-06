"""Same prediction and expectation as eisbaer.py (written before running). Fix: look the compound up in the full 500k vocab; rank among top-50k neighbours."""
import numpy as np, spacy
src = open('library.py').read().split("pairs = json.load")[0]; exec(src)
nlp = spacy.load('de_core_news_lg'); v = nlp.vocab.vectors; st = nlp.vocab.strings
Wall = {}
for k,row in v.key2row.items():
    if k in st:
        w = st[k]
        if w.isalpha(): Wall.setdefault(w, row)
pool = [w for w,r in Wall.items() if r < 50000]; DV = v.data[[Wall[w] for w in pool]]; dmu = DV.mean(0); DVn = DV-dmu; DVn /= np.linalg.norm(DVn,axis=1)[:,None]; di = {w:i for i,w in enumerate(pool)}
def q_of(w): x = v.data[Wall[w]]-dmu; return x/np.linalg.norm(x)
for w in ['Eisbär','Eisbären','Eisbaer','Eis','Bär','Bären']: print(w, 'in vocab' if w in Wall else 'MISSING', '| row', Wall.get(w))
for comp in ['Eisbär','Eisbären']:
    if comp in Wall:
        q = q_of(comp); out = [f'{comp}:']
        for p in ['Eis','Bär']:
            s = DVn@q; s[[di[e] for e in (comp,) if e in di]] = -9; out.append(f'{p} cos {float(q@DVn[di[p]]):.2f} rank {int(np.sum(s>s[di[p]]))+1}')
        print(' ', ' | '.join(out)); nn = np.argsort(-(DVn@q))[:12]; print('  nearest:', [pool[i] for i in nn if pool[i]!=comp][:10])
# English: 'polar bear' built from parts, plus the single word 'polar'
for tag,(X,idx) in (('GloVe',(G,gi)),('fastText',(F,fi))):
    ws = [w for w in idx if w.isalpha() and w.islower()][:50000]; M = X[[idx[w] for w in ws]]; M = M-M.mean(0); M /= np.linalg.norm(M,axis=1)[:,None]; ix = {w:i for i,w in enumerate(ws)}
    q = M[ix['polar']]+M[ix['bear']]; q /= np.linalg.norm(q)
    for nm,qq,ex in (('polar bear (built)',q,[]),('polar alone',M[ix['polar']],['polar'])):
        out = []
        for p in ['ice','bear']:
            s = M@qq; s[[ix[e] for e in ex]] = -9; out.append(f'{p} cos {float(qq@M[ix[p]]):.2f} rank {int(np.sum(s>s[ix[p]]))+1}')
        print(f'English {nm} ({tag}):', ' | '.join(out))
