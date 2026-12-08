"""Are number shapes more universal than word shapes? (Steve 2026-12-08: maths isn't subject to the whims of a coffee shop.)
Representational similarity: for a set of tokens, take the matrix of pairwise cosines in GloVe-100 and in fastText-300; correlate the two matrices (Spearman over all pairs).
Numbers 0..100 (digit tokens) vs 200 random draws of 101 ordinary words matched to the numbers' frequency rank range (same GloVe rows).
Pre-registered: H1: numbers' agreement is above the 95th percentile of the random-word agreements. H2: the agreement for numbers is > 0.8 (vs words around 0.5-0.6).
Also: agreement with a pure number-line baseline, cos ~ -log|i-j| (shows how much is 'just the line').
My guess: H1 holds; H2 fails (about 0.6-0.7)."""
import numpy as np
from scipy.stats import spearmanr
def read(fn,n=50000):
    D={};order=[]
    with open(fn,encoding='utf8') as f:
        next(f)
        for r,l in enumerate(f):
            q=l.rstrip().split(' ')
            if q[0] not in D: D[q[0]]=(r,np.asarray(q[1:],dtype=np.float32)); order.append(q[0])
            if r>=n: break
    return D
G=read('glove100.txt'); F=read('ft300.txt')
nums=[str(i) for i in range(0,101) if str(i) in G and str(i) in F]; print('numbers in both:',len(nums))
def cmat(D,ws):
    V=np.stack([D[w][1] for w in ws]); V=V-V.mean(0); V/=np.linalg.norm(V,axis=1,keepdims=True); return V@V.T
iu=None
def rsa(ws):
    a=cmat(G,ws); b=cmat(F,ws); iu=np.triu_indices(len(ws),1); return spearmanr(a[iu],b[iu])[0]
rn=rsa(nums); print(f'numbers 0..100: GloVe vs fastText cosine-matrix agreement {rn:.2f}')
rows=[G[w][0] for w in nums]; lo,hi=min(rows),max(rows)
pool=[w for w in G if w.isalpha() and w in F and w.islower() and len(w)>=3]
rng=np.random.default_rng(0); rs=[]
# matched: words from the same frequency band as the numbers' rows (widen to top 20000 if the band is narrow)
band=[w for w in pool if G[w][0]<=max(hi,3000)]
for _ in range(200): rs.append(rsa(list(rng.choice(band,len(nums),replace=False))))
rs=np.array(rs); print(f'random word sets ({len(band)} candidate words): mean {rs.mean():.2f}, 95th percentile {np.percentile(rs,95):.2f}, max {rs.max():.2f}')
print(f'H1 numbers above 95th pct of words: {rn>np.percentile(rs,95)}; H2 >0.8: {rn>0.8}')
# line baseline
ii=np.array([int(w) for w in nums]); d=np.abs(ii[:,None]-ii[None,:]); iu=np.triu_indices(len(nums),1)
for nm,D in (('GloVe',G),('fastText',F)): print(f'  {nm} cosine vs -log distance: {spearmanr(cmat(D,nums)[iu],-np.log1p(d[iu]))[0]:.2f}')
# same for semantically structured word sets: days+months+colours as a 'structured words' comparison
sets={'months+days':'january february march april may june july august september october november december monday tuesday wednesday thursday friday saturday sunday'.split(),'number words one..twenty':'one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split()}
for k,ws in sets.items():
    ws=[w for w in ws if w in G and w in F]; print(f'  {k} ({len(ws)}): agreement {rsa(ws):.2f}')
