"""Set before running:
 H1: each common suffix has an offset direction agreeing across its words well above control.
 H2 (generative): base + leave-one-out suffix direction ranks the true derived word in the top 10 of ~24k words far above a random-direction control.
 H3: related suffixes (-er/-or, -s/-es, -ed/-ing) lie closer to each other than unrelated ones.
Spelling variants: plain, e-drop, consonant doubling, y->i. Candidates must exist in both models' vocab."""
import numpy as np, collections
src = open('library.py').read().split("pairs = json.load")[0]; exec(src)
voc = [w for w in gi if w in fi and w.isalpha() and w.islower()]; S = set(voc); vi = {w:i for i,w in enumerate(voc)}
def unit(X,idx,mu,P): 
    A = np.stack([vec(X,idx,mu,P,w) for w in voc]); return A
VG = unit(G,gi,muG,PG); VF = unit(F,fi,muF,PF)
V = {'G':VG, 'F':VF}
suf = ['s','es','ed','ing','er','ers','est','ly','ness','y','en','ion','ation','al','ful','less','ment','ish','able','ible','ism','ist','ity','ize','ous','ive','ic','or','ors','ily']
vow = 'aeiou'
def forms(b, e):
    out = [b+e]
    if b.endswith('e'):
        out.append(b+e[1:] if e[0]=='e' else b[:-1]+e)
    if e[0] in vow+'y' and len(b)>=3 and b[-1] not in vow+'wxy' and b[-2] in vow and b[-3] not in vow: out.append(b+b[-1]+e)
    if b.endswith('y') and len(b)>3: out.append(b[:-1]+'i'+e)
    return out
bases = [w for w in common[:5000] if len(w)>=3]
pairsby = collections.defaultdict(list)
for e in suf:
    for b in bases:
        for f in forms(b,e):
            if f in S and f != b: pairsby[e].append((b,f)); break
print({e:len(p) for e,p in pairsby.items()})
rows = []; D = {}
for e,pl in pairsby.items():
    if len(pl) < 20: continue
    res = {}
    for t in 'GF':
        A = np.stack([V[t][vi[b]] for b,f in pl]); B = np.stack([V[t][vi[f]] for b,f in pl]); O = B-A; n = np.linalg.norm(O,axis=1)
        ok = n>1e-6; O = O[ok]/n[ok][:,None]; A=A[ok]; fl=[f for (b,f),k in zip(pl,ok) if k]
        tot = O.sum(0)
        loo = np.array([O[i]@((tot-O[i])/np.linalg.norm(tot-O[i])) for i in range(len(O))])
        # control: agreement of random-word offsets with this suffix mean
        m = tot/np.linalg.norm(tot); r = V[t][rng.integers(len(V[t]),size=400)]-V[t][rng.integers(len(V[t]),size=400)]; ctl = np.mean(np.abs((r/np.linalg.norm(r,axis=1)[:,None])@m))
        # generative: base + mean offset (scaled by mean raw length) -> rank of true derived word
        sub = rng.choice(len(O), min(80,len(O)), replace=False); hit = hitc = 0
        L = n[ok].mean()
        for i in sub:
            d = (tot-O[i]); d /= np.linalg.norm(d); q = A[i] + L*d; q/=np.linalg.norm(q)
            s = V[t]@q; s[vi[[b for (b,f),k in zip(pl,ok) if k][i]]] = -9
            top = np.argpartition(-s,10)[:10]; hit += vi[fl[i]] in top
            qc = A[i] + L*(lambda z: z/np.linalg.norm(z))(rng.normal(size=A.shape[1])); qc/=np.linalg.norm(qc); sc = V[t]@qc; sc[vi[[b for (b,f),k in zip(pl,ok) if k][i]]]=-9
            hitc += vi[fl[i]] in np.argpartition(-sc,10)[:10]
        res[t] = (loo.mean(), ctl, hit/len(sub), hitc/len(sub)); D[(e,t)] = m
    rows.append((e, len(pl), res))
rows.sort(key=lambda r: -r[2]['F'][0])
print('suffix  n  | GloVe: agree(ctl) top10(rand) | fastText: agree(ctl) top10(rand)')
for e,n,r in rows: print(f'-{e:6s}{n:5d} | {r["G"][0]:.2f}({r["G"][1]:.2f}) {r["G"][2]:.2f}({r["G"][3]:.2f}) | {r["F"][0]:.2f}({r["F"][1]:.2f}) {r["F"][2]:.2f}({r["F"][3]:.2f})')
ks = [e for e,_,_ in rows]; C = np.array([[D[(a,'G')]@D[(b,'G')] for b in ks] for a in ks])
pr = sorted([(C[i,j], ks[i], ks[j]) for i in range(len(ks)) for j in range(i+1,len(ks))], reverse=True)
print('closest suffix pairs (GloVe):', [(f'{a}~{b}', round(float(c),2)) for c,a,b in pr[:8]])
print('farthest:', [(f'{a}~{b}', round(float(c),2)) for c,a,b in pr[-3:]])
