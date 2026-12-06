"""Suffix shapes across languages. Set before running.
 For each language, derive base->derived pairs by spelling rules (both words must have distinct vectors in the 20k model), learn the mean offset direction.
 Shape of a direction = its cosines with the translated anchor words (same anchors as before). Compare each foreign suffix shape to ~17 English suffix shapes.
 H1: foreign plural -> English -s, agent -> English agent -er, adverb -> English -ly, abstract noun -> English -ness/-ity rank top 3 of 17.
 H2: the within-language offsets of each suffix agree (above 0.3). Chance rank is 9 of 17."""
import numpy as np, io, contextlib, collections
buf = io.StringIO()
with contextlib.redirect_stdout(buf): exec(open('xling3.py').read())
# English suffix directions in the 50-d GloVe space (from earlier machinery)
with contextlib.redirect_stdout(buf): exec(open('sufx.py').read().split("rows = []; D = {}")[0])
agentb = set('teach sing play work paint farm swim fight build read run speak dance drive write bake ride hike'.split()); compb = set('big small fast slow high low long short old young strong weak cold hot hard great large cheap light tall'.split())
EN = {}
for e,pl in pairsby.items():
    if e == 'er':
        groups = {'er-agent': [p for p in pl if p[0] in agentb], 'er-comp': [p for p in pl if p[0] in compb]}
    else: groups = {e: pl}
    for k,g in groups.items():
        if len(g) < 8: continue
        O = np.stack([VG[vi[f]]-VG[vi[b]] for b,f in g]); O /= np.linalg.norm(O,axis=1)[:,None]; m = O.mean(0); EN[k] = m/np.linalg.norm(m)
use = ['s','ed','ing','er-agent','er-comp','est','ly','ness','ity','ful','less','able','ment','ist','ism','ize','ation']; use = [u for u in use if u in EN]
print('English suffix directions:', use)
LG = {}
def build(lang):
    LG[lang] = nlp = spacy.load(f'{lang}_core_news_lg'); v = nlp.vocab.vectors; st = nlp.vocab.strings
    W = {}
    for k,row in v.key2row.items():
        if k in st:
            w = st[k]
            if w.isalpha() and len(w) >= 3 and row < 100000: W[w] = row
    # keep one word per row? keep all, but mark rows shared
    rc = collections.Counter(W.values()); return W, rc
def pairs_for(lang, W, rc):
    out = collections.defaultdict(list); has = lambda w: w in W and rc[W[w]]==1
    for w in W:
        if not has(w) or len(w) < 5: continue
        if lang=='es':
            if not w.endswith('s'):
                for d in ([w+'s'] if w[-1] in 'aeiouáéíóú' else [w+'es']):
                    if has(d): out['plural'].append((w,d))
            if w.endswith(('ar','er','ir')) and has(w[:-2]+{'ar':'ador','er':'edor','ir':'idor'}[w[-2:]]): out['agent'].append((w, w[:-2]+{'ar':'ador','er':'edor','ir':'idor'}[w[-2:]]))
            for d in ([w[:-1]+'amente'] if w.endswith('o') else [])+[w+'mente']:
                if has(d): out['adverb'].append((w,d)); break
            for d in (w+'idad', w[:-1]+'idad'):
                if has(d): out['abstract'].append((w,d)); break
        if lang=='fr':
            if not w.endswith(('s','x')) and has(w+'s'): out['plural'].append((w,w+'s'))
            if w.endswith('er') and has(w[:-2]+'eur'): out['agent'].append((w,w[:-2]+'eur'))
            for d in (w+'ment', w+'ement'):
                if has(d) and (w.endswith('e') or d.endswith('ement')): out['adverb'].append((w,d)); break
            for d in (w[:-1]+'ité', w+'ité'):
                if has(d): out['abstract'].append((w,d)); break
        if lang=='de':
            if w.endswith('en') and has(w[:-2].capitalize()+'er'): out['agent'].append((w, w[:-2].capitalize()+'er'))
            if w.islower() and has(w.capitalize()+'heit'): out['abstract'].append((w, w.capitalize()+'heit'))
            if w.islower() and has(w.capitalize()+'keit'): out['abstract'].append((w, w.capitalize()+'keit'))
    return out
def corr(a,b): a=a-a.mean(); b=b-b.mean(); return float(a@b/np.linalg.norm(a)/np.linalg.norm(b))
enA = None
for lang in ('es','fr','de'):
    C, items, rank, anc = LANG[lang]
    W, rc = build(lang); nlp = LG[lang]; P = pairs_for(lang, W, rc)
    vecs = nlp.vocab.vectors.data; mu = vecs[:100000].mean(0)
    def fv(w): x = vecs[W[w]] - mu; return x/np.linalg.norm(x)
    def fv0(w):
        for c in (w, w.lower(), w.capitalize()):
            if c in W: x = vecs[W[c]]-mu; return x/np.linalg.norm(x)
    pairsA = [(items[i][3], fv0(items[i][1])) for i in anc]; pairsA = [(e,f) for e,f in pairsA if f is not None]
    AF = np.stack([f for e,f in pairsA]); AE = np.stack([e for e,f in pairsA]); AE = AE/np.linalg.norm(AE,axis=1)[:,None]; print(lang, 'anchors usable', len(pairsA))
    ES = {k: np.array([EN[k]@a for a in AE]) for k in use}   # English suffix shapes (cosines with English anchors)
    print(f'\n{lang}: vocab {len(W)}')
    for t, pl in P.items():
        if len(pl) < 10: print(' ', t, 'pairs', len(pl), '(too few)'); continue
        O = np.stack([fv(d)-fv(b) for b,d in pl]); n = np.linalg.norm(O,axis=1); O = O[n>1e-6]/n[n>1e-6][:,None]; m = O.mean(0); agree = np.mean(O@(m/np.linalg.norm(m))); m /= np.linalg.norm(m)
        shape = np.array([m@a for a in AF]); sc = {k: corr(shape, ES[k]) for k in use}; order = sorted(sc, key=lambda k: -sc[k])
        want = {'plural':['s'],'agent':['er-agent'],'adverb':['ly'],'abstract':['ness','ity']}[t]
        rk = min(order.index(w)+1 for w in want if w in order)
        print(f'  {t:9s} pairs {len(pl):4d} agree {agree:.2f} | best English matches: {[(k, round(sc[k],2)) for k in order[:3]]} | expected {want} rank {rk}/{len(use)}   e.g. {pl[:3]}')
