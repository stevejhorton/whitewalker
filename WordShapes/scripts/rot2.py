"""Rotation + suffix retest. Set before running.
 Rotation: orthogonal Procrustes in 50-d (English GloVe PCA -> foreign PCA), seeded with my 107 anchor translations, grown by mutual-nearest-neighbour self-learning over the 10k most frequent words (no test word used as seed).
 H1: the rotation translates held-out test words far above chance (P@10 > 0.3 of 10k).
 H2: rotated English suffix directions match the foreign ones: plural->s, agent->er-agent, adverb->ly, abstract->ness/ity in the top 3 of 17.
 Control: rank of the expected suffix among 17 (chance 9), plus a random-rotation check of the same score."""
import numpy as np, io, contextlib, collections, spacy
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    exec(open('xsuf2.py').read().split("def corr(a,b)")[0])
def L2(x): return x/np.linalg.norm(x,axis=-1,keepdims=True)
en_words = [w for w in voc if len(w)>=3][:10000]; E = np.stack([VG[vi[w]] for w in en_words]); ei = {w:i for i,w in enumerate(en_words)}
test_words = [r.split() for r in T_.split('|')]
anch_rows = [r.split() for r in A_.split('|')]
def procrustes(X, Y): U,_,Vt = np.linalg.svd(X.T@Y); return U@Vt
for lang in ('es','fr','de'):
    li = {'es':1,'fr':2,'de':3}[lang]
    W, rc = build(lang); nlp = LG[lang]; vecs = nlp.vocab.vectors.data
    fw = [w for w,r in sorted(W.items(), key=lambda x:x[1]) if r < 12000 and (lang=='de' or w.islower())][:10000]
    X = np.stack([vecs[W[w]] for w in fw]); mu = X.mean(0); _,_,Vt = np.linalg.svd(X-mu, full_matrices=False); Pf = Vt[:50].T
    def fvp(w): 
        for c in (w, w.lower(), w.capitalize()):
            if c in W: return L2((vecs[W[c]]-mu)@Pf)
    Fm = L2((X-mu)@Pf); fi_ = {w:i for i,w in enumerate(fw)}
    seeds = [(ei[r[0]], fi_[(r[li] if r[li] in fi_ else r[li].capitalize() if r[li].capitalize() in fi_ else r[li].lower())]) for r in anch_rows if r[0] in ei and any(c in fi_ for c in (r[li], r[li].capitalize(), r[li].lower()))]
    tests = []
    for r in test_words:
        if r[0] in ei:
            for c in (r[li], r[li].capitalize(), r[li].lower()):
                if c in fi_: tests.append((r[0], fi_[c])); break
    pairs = list(seeds)
    for it in range(8):
        Wr = procrustes(E[[a for a,b in pairs]], Fm[[b for a,b in pairs]])
        S = (E@Wr)@Fm.T
        a2b = S.argmax(1); b2a = S.argmax(0); mut = [(i,j) for i,j in enumerate(a2b) if b2a[j]==i and S[i,j] > 0.5]
        # keep top frequent mutual pairs, always include seeds
        pairs = list(dict.fromkeys(seeds + sorted(mut)[:3000 + 1000*it]))
        rk = [int(np.sum(S[ei[w]] > S[ei[w], j]))+1 for w,j in tests]
        pass
    Wr = procrustes(E[[a for a,b in pairs]], Fm[[b for a,b in pairs]]); S = (E@Wr)@Fm.T
    rk = [int(np.sum(S[ei[w]] > S[ei[w], j]))+1 for w,j in tests]
    print(f'\n{lang}: final dict {len(pairs)} | held-out words {len(tests)}: P@1 {np.mean([r==1 for r in rk]):.2f}  P@10 {np.mean([r<=10 for r in rk]):.2f}  median rank {int(np.median(rk))} of 10000 (chance P@10 0.001)')
    P = pairs_for(lang, W, rc)
    rng_r = np.random.default_rng(0); Qr,_ = np.linalg.qr(rng_r.normal(size=(50,50)))
    for t, pl in P.items():
        if len(pl) < 10: continue
        O = np.stack([fvp(d)-fvp(b) for b,d in pl]); n = np.linalg.norm(O,axis=1); O = O[n>1e-6]/n[n>1e-6][:,None]; m = L2(O.mean(0))
        sc = {k: float(L2(EN[k]@Wr)@m) for k in use}; order = sorted(sc, key=lambda k:-sc[k])
        want = {'plural':['s'],'agent':['er-agent'],'adverb':['ly'],'abstract':['ness','ity']}[t]; rkk = min(order.index(w)+1 for w in want if w in order)
        hits = 0
        for _ in range(300):
            Qr,_ = np.linalg.qr(rng_r.normal(size=(50,50))); scr = {k: float(L2(EN[k]@Qr)@m) for k in use}; ordr = sorted(scr, key=lambda k:-scr[k])
            hits += min(ordr.index(w)+1 for w in want if w in ordr) <= rkk
        rkr = f'{hits/300:.3f}'
        print(f'  {t:9s} pairs {len(pl):5d} | best rotated-English matches {[(k, round(sc[k],2)) for k in order[:3]]} | expected {want} rank {rkk}/17 (share of 300 random rotations doing as well: {rkr})')
