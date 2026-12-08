"""Blur test, context version (word-sense induction): for each word, take every occurrence in Brown, represent it by the mean GloVe vector of the 5 words either side, split the occurrences into 2 groups (2-means) and measure how cleanly they split (silhouette).
A word used in two different senses should split cleanly; a one-sense word should not. Words: >= 150 occurrences in Brown and a WordNet entry (up to 400 sampled occurrences each).
Pre-registered: H1: silhouette correlates with WordNet sense count better than the static-neighbour dispersion did (Spearman > 0.25 raw, > 0.2 partial after frequency).
 H2: the known polysemous words available in Brown (bank, bat, light, spring, bark, match, bear, plant, mouse, bass, seal, pitch, bow, club, bar, point) are above the median silhouette of frequency-matched one-sense words for >= 70%.
Reported even if wrong."""
import numpy as np, glob
from scipy.stats import spearmanr
d=np.load('data.npz'); ids=d['ids_train']; voc=[str(w) for w in d['vocab']]
G={}
with open('glove100.txt',encoding='utf8') as f:
    next(f)
    for i,l in enumerate(f):
        if i>=60000: break
        q=l.split(' ',1); G[q[0]]=np.asarray(q[1].split(),dtype=np.float32)
M=np.mean(list(G.values()),0)
vec=np.zeros((len(voc),100),np.float32); has=np.zeros(len(voc),bool)
for i,w in enumerate(voc):
    if w in G: vec[i]=G[w]-M; has[i]=True
vec/=np.linalg.norm(vec,axis=1,keepdims=True)+1e-9
stopw={'the','of','and','to','a','in','is','that','it','was','for','on','as','with','by','at','he','be','this','from','or','an','are','his','had','not','but','have','which','were','they','you','her','she','i','has','their','we','there','been','will','would','one','all'}
isstop=np.array([w in stopw for w in voc])
sens={}
for p in ('noun','verb','adj','adv'):
    for line in open(glob.glob(f'wn/**/index.{p}',recursive=True)[0],encoding='utf8'):
        if line.startswith('  '): continue
        q=line.split(); sens[q[0]]=sens.get(q[0],0)+int(q[2])
cnt=np.bincount(ids,minlength=len(voc)); rng=np.random.default_rng(0)
def context_vecs(w):
    pos=np.where(ids==w)[0]; pos=pos[(pos>5)&(pos<len(ids)-6)]
    if len(pos)>400: pos=rng.choice(pos,400,replace=False)
    out=[]
    for p in pos:
        c=np.concatenate([ids[p-5:p],ids[p+1:p+6]]); c=c[has[c]&~isstop[c]]
        if len(c)>=3: v=vec[c].mean(0); out.append(v/np.linalg.norm(v))
    return np.array(out)
def silhouette2(C):
    if len(C)<40: return np.nan
    a=np.unravel_index(np.argmin(C@C.T),(len(C),len(C))); c0,c1=C[a[0]],C[a[1]]
    for _ in range(10):
        lab=(C@c1>C@c0).astype(int)
        if lab.min()==lab.max(): return 0.0
        c0,c1=C[lab==0].mean(0),C[lab==1].mean(0)
    D=1-C@C.T; s=[]
    for i in range(len(C)):
        same=(lab==lab[i]); same[i]=False; a_=D[i,same].mean() if same.any() else 0; b_=D[i,lab!=lab[i]].mean(); s.append((b_-a_)/max(a_,b_,1e-9))
    return float(np.mean(s))
rows=[(i,w) for i,w in enumerate(voc) if cnt[i]>=150 and w in sens and w.isalpha() and len(w)>=3 and not isstop[i] and has[i] and i>2]
sil=[];N=[];FR=[];W=[]
for i,w in rows:
    s=silhouette2(context_vecs(i))
    if not np.isnan(s): sil.append(s); N.append(sens[w]); FR.append(np.log(cnt[i])); W.append(w)
sil,N,FR=np.array(sil),np.array(N),np.array(FR)
def partial(a,b,c):
    ra=a-np.polyval(np.polyfit(c,a,1),c); rb=b-np.polyval(np.polyfit(c,b,1),c); return spearmanr(ra,rb)[0]
print(f'{len(W)} words | silhouette vs sense count: Spearman {spearmanr(sil,N)[0]:.2f}, partial (frequency removed) {partial(sil,N,FR):.2f} | vs log frequency {spearmanr(sil,FR)[0]:.2f}')
for lo,hi in [(1,1),(2,3),(4,7),(8,15),(16,500)]:
    m=(N>=lo)&(N<=hi); print(f'  {lo}-{hi} senses (n={m.sum()}): mean silhouette {sil[m].mean():.3f}')
known=['bank','bat','light','spring','bark','match','bear','plant','mouse','bass','seal','pitch','bow','club','bar','point','case','state','right','fire']
print('\nknown polysemous words (percentile among frequency-matched one-sense words):'); hit=0; tot=0
for w in known:
    if w not in W: continue
    j=W.index(w); pool=[k for k in range(len(W)) if N[k]==1 and abs(FR[k]-FR[j])<0.4]
    if not pool: continue
    pc=np.mean(sil[pool]<sil[j]); hit+=pc>0.5; tot+=1; print(f'  {w:7s} silhouette {sil[j]:.3f} senses {N[j]:3d} percentile {pc:.0%}')
print(f'above the median: {hit}/{tot}')
o=np.argsort(-sil); print('\nclearest two-sense splits:',[(W[i],int(N[i])) for i in o[:15]])
