"""Blur test 3: Steve's own list of 25 polysemous words (2026-12-08), plus his 3 homonym examples as contrast.
Metric as blur.py: dispersion of the 30 nearest GloVe-100 neighbours (top 20,000 words). Control pool: one-sense WordNet words within +-30% of the word's log-rank.
Pre-registered (before running):
 H1: >= 70% of the 25 words score above the median of their frequency-matched one-sense controls (the blur.py bar that failed at 6/10).
 H2: the dominant sense swallows the rest, so the *share* above median will be about the same for nouns, verbs, adjectives (no POS pattern).
 H3: his 3 homonyms (bank, bat, bark) do no better than his 25 (mean percentile equal or lower).
My honest guess: H1 fails (about 55-65%)."""
import numpy as np, glob
from scipy.stats import spearmanr
W,X=[],[]
with open('glove100.txt',encoding='utf8') as f:
    next(f)
    for l in f:
        if len(W)>=20000: break
        q=l.rstrip().split(' ')
        if q[0].isalpha() and len(q[0])>=2: W.append(q[0]); X.append(np.asarray(q[1:],dtype=np.float32))
X=np.vstack(X); X-=X.mean(0); U=X/np.linalg.norm(X,axis=1,keepdims=True); ix={w:i for i,w in enumerate(W)}
sens={}
for p in ('noun','verb','adj','adv'):
    for line in open(glob.glob(f'wn/**/index.{p}',recursive=True)[0],encoding='utf8'):
        if line.startswith('  '): continue
        q=line.split(); sens[q[0]]=sens.get(q[0],0)+int(q[2])
def disp_of(i):
    s=U[i]@U.T; s[i]=-9; nb=np.argpartition(-s,30)[:30]; nb=nb[np.argsort(-s[nb])]; N=U[nb]; C=N@N.T
    return 1-(C.sum()-30)/(30*29),[W[k] for k in nb[:6]]
one=[i for i,w in enumerate(W) if sens.get(w)==1 and i>=100]
od=np.array([disp_of(i)[0] for i in one]); oi=np.array(one)
groups={'noun':'mouth branch key wing crane mouse book school wood glass'.split(),
 'verb':'get break hold draw serve grow play strike cut face'.split(),
 'adj':'cold light sharp heavy sweet'.split(),
 'homonym':'bank bat bark'.split()}
res={}
for g,ws in groups.items():
    for w in ws:
        if w not in ix: print(w,'missing'); continue
        i=ix[w]; d,nb=disp_of(i); lo,hi=i*0.7,i*1.3+5
        pool=od[(oi>=lo)&(oi<=hi)]
        pc=np.mean(pool<d) if len(pool) else np.nan
        res[w]=(g,d,pc,len(pool),sens.get(w,0))
        print(f'{g:7s} {w:7s} disp {d:.3f} senses(WN) {sens.get(w,0):3d} pool {len(pool):3d} percentile {pc:5.0%}  nb: {", ".join(nb)}')
main=[v for w,v in res.items() if v[0]!='homonym']
hit=sum(v[2]>0.5 for v in main); print(f'\nH1: {hit}/{len(main)} above matched one-sense median = {hit/len(main):.0%}')
for g in ('noun','verb','adj','homonym'):
    v=[x for x in res.values() if x[0]==g]; print(f'  {g}: {sum(x[2]>0.5 for x in v)}/{len(v)} above median, mean percentile {np.nanmean([x[2] for x in v]):.0%}')
print(f'H3: mean percentile main {np.nanmean([x[2] for x in main]):.0%} vs homonyms {np.nanmean([x[2] for x in res.values() if x[0]=="homonym"]):.0%}')
print('rank correlation, WN sense count vs dispersion within his 25: %.2f'%spearmanr([v[4] for v in main],[v[1] for v in main])[0])
