"""Steve's prediction: German Eisbär sits closer to Eis and Bär than English 'polar bear' does to ice and bear.
Written before running. My expectation: ice half supports him; bear half does not (English phrase vector is built as polar+bear, which hands it 'bear').
Metrics: cosine, and the rank of the part among nearest neighbours (rank 1 = nearest word), inside the top-50k words of each model. Also a few other open-phrase vs German-compound pairs for context."""
import numpy as np, spacy
src = open('library.py').read().split("pairs = json.load")[0]; exec(src)
nlp = spacy.load('de_core_news_lg'); v = nlp.vocab.vectors; st = nlp.vocab.strings
Wd = {}
for k,row in v.key2row.items():
    if k in st and row < 50000:
        w = st[k]
        if w.isalpha(): Wd.setdefault(w, row)
dw = list(Wd); DV = v.data[[Wd[w] for w in dw]]; dmu = DV.mean(0); DVn = DV-dmu; DVn /= np.linalg.norm(DVn,axis=1)[:,None]; di = {w:i for i,w in enumerate(dw)}
def rank_in(M, idx, q, target, exclude):
    s = M@q; s[[idx[e] for e in exclude if e in idx]] = -9; return int(np.sum(s > s[idx[target]]))+1
def en_models():
    out = {}
    for tag,(X,idx) in (('GloVe',(G,gi)),('fastText',(F,fi))):
        ws = [w for w in idx if w.isalpha() and w.islower()][:50000]; M = X[[idx[w] for w in ws]]; mu = M.mean(0); M = M-mu; M /= np.linalg.norm(M,axis=1)[:,None]
        out[tag] = (M, {w:i for i,w in enumerate(ws)})
    return out
EN = en_models()
def en_phrase(tag, a, b): M,ix = EN[tag]; q = M[ix[a]]+M[ix[b]]; return q/np.linalg.norm(q)
def cosv(q, M, ix, w): return float(q@M[ix[w]])
tests = [('polar','bear','Eisbär',['Eis','Bär']), ('post','office','Postamt',['Post','Amt']), ('washing','machine','Waschmaschine',['Wasch','Maschine']), ('credit','card','Kreditkarte',['Kredit','Karte']),
         ('train','station','Bahnhof',['Bahn','Hof']), ('living','room','Wohnzimmer',['Wohn','Zimmer']), ('bank','account','Bankkonto',['Bank','Konto']), ('school','bus','Schulbus',['Schule','Bus']), ('ice','cream','Eiscreme',['Eis','Creme'])]
print('German compound present:', {t[2]: t[2] in di for t in tests})
for en_a, en_b, comp, parts in tests:
    if comp not in di: continue
    qd = DVn[di[comp]]; row = [f'{comp}:']
    for p in parts:
        if p in di: row.append(f'{p} cos {float(qd@DVn[di[p]]):.2f} rank {rank_in(DVn, di, qd, p, [comp])}')
    print(' ', ' | '.join(row))
    for tag in ('GloVe','fastText'):
        M,ix = EN[tag]
        if en_a in ix and en_b in ix:
            q = en_phrase(tag, en_a, en_b); r = [f'{w} cos {cosv(q,M,ix,w):.2f} rank {rank_in(M, ix, q, w, [])}' for w in (en_a, en_b)]
            print(f'     English "{en_a} {en_b}" ({tag}, built vector): ' + ' | '.join(r))
# the specific question: does the English word 'polar' itself reach 'ice'?
for tag in ('GloVe','fastText'):
    M,ix = EN[tag]; q = M[ix['polar']]; print(f'English "polar" alone ({tag}): ice cos {cosv(q,M,ix,"ice"):.2f} rank {rank_in(M,ix,q,"ice",["polar"])}; bear cos {cosv(q,M,ix,"bear"):.2f} rank {rank_in(M,ix,q,"bear",["polar"])}')
    M2,ix2 = M,ix; qb = en_phrase(tag,'polar','bear'); nn = np.argsort(-(M@qb))[:10]; print('   nearest to built "polar bear":', [w for w,i in ix.items() if i in set(nn)][:10])
qd = DVn[di['Eisbär']]; nn = np.argsort(-(DVn@qd))[1:11]; print('German nearest to Eisbär:', [dw[i] for i in nn])
