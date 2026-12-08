"""Blur test: can the shape of a word flag how many senses it mixes?  (Steve: score a word by how blurry its shape is.)
Words: GloVe-100 rows 300-8000 (alphabetic, len>=3) with a WordNet entry; neighbours from the top 20,000 words.
Blur metric = dispersion of the 30 nearest neighbours = 1 - mean pairwise cosine among them (higher = neighbours scatter into different directions). Also a 2-means split score.
Pre-registered:
 H1: dispersion correlates positively with WordNet sense count: Spearman > 0.2 raw, and partial correlation > 0.1 after removing word frequency (log row).
 H2: for 12 known polysemous words (bank, bat, light, spring, bark, match, bear, plant, mouse, bass, seal, pitch) dispersion is above the median of frequency-matched one-sense words for >= 70% of them.
 H3: frequency is a confound: the raw correlation is bigger than the partial one.
Reported even if wrong."""
import numpy as np, glob
from scipy.stats import spearmanr
W,X=[],[]
with open('glove100.txt',encoding='utf8') as f:
    next(f)
    for l in f:
        if len(W)>=20000: break
        q=l.rstrip().split(' ')
        if q[0].isalpha() and len(q[0])>=3: W.append(q[0]); X.append(np.asarray(q[1:],dtype=np.float32))
X=np.vstack(X); X-=X.mean(0); U=X/np.linalg.norm(X,axis=1,keepdims=True); ix={w:i for i,w in enumerate(W)}
sens={}
for p in ('noun','verb','adj','adv'):
    for line in open(glob.glob(f'wn/**/index.{p}',recursive=True)[0],encoding='utf8'):
        if line.startswith('  '): continue
        q=line.split(); sens[q[0]]=sens.get(q[0],0)+int(q[2])
Q=[w for w in W[300:8000] if w in sens]; qi=[ix[w] for w in Q]
disp=np.zeros(len(Q)); km=np.zeros(len(Q)); NB={}
for s in range(0,len(Q),500):
    S=U[qi[s:s+500]]@U.T
    for j in range(S.shape[0]):
        S[j,qi[s+j]]=-9; nb=np.argpartition(-S[j],30)[:30]; nb=nb[np.argsort(-S[j,nb])]; Nb=U[nb]; C=Nb@Nb.T
        disp[s+j]=1-(C.sum()-30)/(30*29); NB[Q[s+j]]=[W[k] for k in nb[:8]]
        # 2-means split: between-cluster separation using two farthest-apart seeds
        a=np.unravel_index(np.argmin(C),C.shape); lab=(C[a[0]]<C[a[1]]).astype(int)
        for _ in range(5):
            c0,c1=Nb[lab==0].mean(0) if (lab==0).any() else Nb[0],Nb[lab==1].mean(0) if (lab==1).any() else Nb[1]; lab=(Nb@c1>Nb@c0).astype(int)
        km[s+j]=1-float(np.dot(c0/np.linalg.norm(c0),c1/np.linalg.norm(c1)))
n=np.array([sens[w] for w in Q]); fr=np.log(np.array([ix[w] for w in Q])+1)
def partial(a,b,c):
    ra=a-np.polyval(np.polyfit(c,a,1),c); rb=b-np.polyval(np.polyfit(c,b,1),c); return spearmanr(ra,rb)[0]
for name,m in (('dispersion',disp),('2-means split',km)):
    print(f'{name}: Spearman with sense count {spearmanr(m,n)[0]:.2f} | with log rank (frequency) {spearmanr(m,fr)[0]:.2f} | partial (frequency removed) {partial(m,n,fr):.2f}')
print('\nsense-count bins: mean dispersion'); 
for lo,hi in [(1,1),(2,3),(4,7),(8,15),(16,500)]:
    m=(n>=lo)&(n<=hi); print(f'  {lo}-{hi} senses (n={m.sum()}): {disp[m].mean():.3f}')
known=['bank','bat','light','spring','bark','match','bear','plant','mouse','bass','seal','pitch']; hit=0
print('\nknown polysemous words (dispersion; percentile among frequency-matched one-sense words):')
for w in known:
    if w not in Q: print(' ',w,'not in set'); continue
    i=Q.index(w); pool=[k for k in range(len(Q)) if n[k]==1 and 0.7<fr[k]/fr[i]<1.3]
    pc=np.mean(disp[pool]<disp[i]) if pool else float('nan'); hit+=pc>0.5
    print(f'  {w:7s} dispersion {disp[i]:.3f}  senses {n[i]:3d}  percentile {pc:.0%}  neighbours: {", ".join(NB[w][:6])}')
print(f'above the median of one-sense matched words: {hit}/{len([w for w in known if w in Q])}')
o=np.argsort(-disp); print('\nblurriest words:',[(Q[i],int(n[i])) for i in o[:12]]); o=np.argsort(disp); print('sharpest words:',[(Q[i],int(n[i])) for i in o[:12]])
