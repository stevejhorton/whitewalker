"""Autonomous single shape: a NEW 100-number vector in the same space as every word, made from a definition by a learned map (ridge regression on the mean definition vector),
no decoder, no private space. Judged like a word: where does it land among the 20,000 words, and are its neighbours the real word's neighbours?
Data: WordNet nouns (lower-case single words, first sense, definition >= 4 content words in GloVe), 80/20 split; report held-out overall and concrete-only.
 Baseline = plain mean of the definition vectors (hot.py / hot2.py: median rank 738 all nouns, 833 concrete).
 Prediction: learned map median rank < 300 (beats the sum), but P@1 < 0.10 and top-10-neighbour overlap with the true word < 0.4. Reported even if wrong."""
import numpy as np, re, glob
f=glob.glob('wn/**/data.noun',recursive=True)[0]; CONC={3,4,6,11,15,18,25}
W,X=[],[]
with open('glove100.txt',encoding='utf8') as fh:
    next(fh)
    for i,l in enumerate(fh):
        if i>=20000: break
        q=l.rstrip().split(' '); W.append(q[0]); X.append(np.asarray(q[1:],dtype=np.float32))
X=np.vstack(X); X-=X.mean(0); U=X/np.linalg.norm(X,axis=1,keepdims=True); ix={w:i for i,w in enumerate(W)}
stop=set("a an the of or and to in on for with by as at from that which is are be being been it its this these those who whom whose their his her one any some such not no than also other more most very into over under between during about out up down off usually used often especially".split())
rows=[];seen=set()
for line in open(f,encoding='utf8'):
    if line.startswith('  '): continue
    head,gloss=line.split('|',1) if '|' in line else (line,'')
    p=head.split(); lex=int(p[1]); n=int(p[3],16); lem=p[4]
    if '_' in lem or not lem.isalpha() or not lem.islower() or lem in seen or lem not in ix or n!=1: continue
    toks=[t for t in re.findall(r"[a-z]+",gloss.split(';')[0].lower()) if t not in stop and t in ix and t!=lem and not t.startswith(lem[:4])]
    if len(toks)>=4: rows.append((lem,toks,lex in CONC)); seen.add(lem)
N=len(rows); H=np.array([ix[w] for w,_,_ in rows]); isc=np.array([c for *_,c in rows])
F=np.stack([U[[ix[t] for t in toks]].mean(0) for _,toks,_ in rows]); F/=np.linalg.norm(F,axis=1,keepdims=True)
T=U[H]
rng=np.random.default_rng(0); perm=rng.permutation(N); tr,te=perm[:int(.8*N)],perm[int(.8*N):]
# ridge with lambda picked by 5-fold CV on the training part only
def ridge(Ftr,Ttr,lam): return np.linalg.solve(Ftr.T@Ftr+lam*np.eye(Ftr.shape[1]),Ftr.T@Ttr)
best=None
for lam in (0.01,0.1,0.3,1,3,10):
    sc=[]
    for k in range(5):
        va=tr[k::5]; fit=np.setdiff1d(tr,va); Wm=ridge(F[fit],T[fit],lam); P=F[va]@Wm; P/=np.linalg.norm(P,axis=1,keepdims=True)
        sc.append(np.mean(np.sum(P*T[va],1)))
    if best is None or np.mean(sc)>best[0]: best=(np.mean(sc),lam)
lam=best[1]; Wm=ridge(F[tr],T[tr],lam); print(f'N {N}, train {len(tr)}, test {len(te)}, ridge lambda {lam}')
def evalset(idx,Pm,name):
    P=Pm[idx]; P=P/np.linalg.norm(P,axis=1,keepdims=True); S=P@U.T
    rk=np.array([int((S[j]>S[j,H[i]]).sum())+1 for j,i in enumerate(idx)])
    # neighbour overlap: top-10 of predicted vector vs top-10 of true word (word itself excluded)
    ov=[]
    for j,i in enumerate(idx):
        a=[x for x in np.argsort(-S[j])[:11] if x!=H[i]][:10]; st=U@U[H[i]]; b=[x for x in np.argsort(-st)[:11] if x!=H[i]][:10]; ov.append(len(set(a)&set(b))/10)
    print(f'{name:22s} median rank {int(np.median(rk)):5d} | P@1 {np.mean(rk==1):.3f} P@10 {np.mean(rk<=10):.3f} P@100 {np.mean(rk<=100):.3f} | neighbour overlap {np.mean(ov):.2f} | cos to true {np.mean(np.sum(P*T[idx],1)):.2f}')
Pl=F@Wm; Ps=F.copy()
cte=te[isc[te]]
for nm,idx in (('all held-out',te),('concrete held-out',cte)):
    evalset(idx,Ps,nm+' SUM'); evalset(idx,Pl,nm+' LEARNED')
print('a random word vector as the "new shape":'); evalset(te,U[rng.permutation(len(U))[:N]],'random control')
