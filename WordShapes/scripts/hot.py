"""'Hot link' test: a word as a compressed symbol for its dictionary definition.
Take nouns whose WordNet gloss has >= 5 content words; shape of the definition = mean of the (centered, unit) GloVe vectors of its content words (headword and its own forms excluded).
Rank of the headword among the 20,000 most common words by cosine. Prediction (before running): median rank < 100 of 20,000 (chance 10,000); longer glosses land worse than short ones (more to compress).
Random control: the same gloss vectors scored against a shuffled headword assignment."""
import numpy as np, re, glob
f=glob.glob('wn/**/data.noun',recursive=True)[0]
W,X=[],[]
with open('glove100.txt',encoding='utf8') as fh:
    next(fh)
    for i,l in enumerate(fh):
        if i>=20000: break
        q=l.rstrip().split(' '); W.append(q[0]); X.append(np.asarray(q[1:],dtype=np.float32))
X=np.vstack(X); X-=X.mean(0); U=X/np.linalg.norm(X,axis=1,keepdims=True); ix={w:i for i,w in enumerate(W)}
stop=set("a an the of or and to in on for with by as at from that which is are be being been it its this these those who whom whose their his her one any some such not no than also other more most very into over under between during about out up down off".split())
rows=[]
for line in open(f,encoding='utf8'):
    if line.startswith('  '): continue
    head,gloss=line.split('|',1) if '|' in line else (line,'')
    parts=head.split(); n=int(parts[3],16); lem=parts[4]
    if '_' in lem or not lem.isalpha() or lem.lower() not in ix or n!=1: continue   # one-lemma synsets, single-word, common
    g=gloss.split(';')[0]; toks=[t for t in re.findall(r"[a-z]+",g.lower()) if t not in stop and t in ix and t!=lem.lower() and not t.startswith(lem.lower()[:4])]
    if len(toks)>=5: rows.append((lem.lower(),toks))
seen=set(); R=[]
for w,t in rows:
    if w not in seen: seen.add(w); R.append((w,t))
print('headwords',len(R))
H=np.array([ix[w] for w,_ in R]); G=np.stack([U[[ix[t] for t in toks]].mean(0) for _,toks in R]); G/=np.linalg.norm(G,axis=1,keepdims=True)
S=G@U.T; rk=np.array([int((S[i]>S[i,H[i]]).sum())+1 for i in range(len(R))])
rng=np.random.default_rng(0); perm=rng.permutation(len(R)); rkc=np.array([int((S[i]>S[i,H[perm[i]]]).sum())+1 for i in range(len(R))])
L=np.array([len(t) for _,t in R])
print(f'real: P@1 {np.mean(rk==1):.3f}  P@10 {np.mean(rk<=10):.3f}  P@100 {np.mean(rk<=100):.3f}  median rank {int(np.median(rk))} of 20000')
print(f'shuffled control: median rank {int(np.median(rkc))}, P@100 {np.mean(rkc<=100):.3f}')
for lo,hi in [(5,6),(7,9),(10,14),(15,99)]:
    m=(L>=lo)&(L<=hi); print(f'  gloss {lo}-{hi} content words (n={m.sum()}): median rank {int(np.median(rk[m]))}, P@100 {np.mean(rk[m]<=100):.2f}')
from scipy.stats import spearmanr; print('spearman(gloss length, rank) = %.2f'%spearmanr(L,rk)[0])
best=np.argsort(rk)[:6]; worst=np.argsort(-rk)[:5]
print('best:',[(R[i][0],int(rk[i])) for i in best]); print('worst:',[(R[i][0],int(rk[i])) for i in worst])
