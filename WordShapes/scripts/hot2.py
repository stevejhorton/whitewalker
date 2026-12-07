"""Learned 'hot links' for CONCRETE nouns (WordNet lexicographer files: animal, artifact, body, food, object, plant, substance), no names, no abstractions.
Part A (repeat of hot.py on concrete nouns only): sum of definition-word shapes -> rank of headword among 20,000 words.
  Prediction A: median rank better (lower) than the all-noun 738, below 400.
Part B (capacity): definition = set of content words (vocab = gloss words seen >= 3 times). Autoencoder: multi-hot definition -> code z (d numbers) -> predicted word set.
  Trained on 80% of concepts, tested on the other 20% (new concepts the symbol was never trained on). Score = R-precision (take the top-|definition| predicted words, fraction that are right).
  Baseline = always predict the most common words (no code).
  Prediction B1: held-out R-precision rises with d and is well above baseline at d=8; B2: it saturates below 0.8 at d=64 on held-out (compression is lossy for new ideas);
  B3: train R-precision is higher than held-out at every d (memorization). Reported even if wrong."""
import numpy as np, re, glob, jax, jax.numpy as jnp, time
f=glob.glob('wn/**/data.noun',recursive=True)[0]
CONC={3,4,6,11,15,18,25}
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
    if lex not in CONC or '_' in lem or not lem.isalpha() or not lem.islower() or lem in seen or lem not in ix or n!=1: continue
    g=gloss.split(';')[0]; toks=sorted({t for t in re.findall(r"[a-z]+",g.lower()) if t not in stop and len(t)>2 and t!=lem and not t.startswith(lem[:4])})
    if len(toks)>=4: rows.append((lem,toks)); seen.add(lem)
print('concrete concepts',len(rows))
# ---- Part A
glove_rows=[(w,[t for t in toks if t in ix]) for w,toks in rows]; glove_rows=[(w,t) for w,t in glove_rows if len(t)>=4]
H=np.array([ix[w] for w,_ in glove_rows]); G=np.stack([U[[ix[t] for t in toks]].mean(0) for _,toks in glove_rows]); G/=np.linalg.norm(G,axis=1,keepdims=True)
S=G@U.T; rk=np.array([int((S[i]>S[i,H[i]]).sum())+1 for i in range(len(H))])
print(f'A: {len(H)} concrete headwords: median rank {int(np.median(rk))} of 20000 | P@1 {np.mean(rk==1):.3f} P@10 {np.mean(rk<=10):.3f} P@100 {np.mean(rk<=100):.3f}  (all nouns earlier: 738, 0.004, 0.049, 0.207)')
# ---- Part B
import collections
cnt=collections.Counter(t for _,toks in rows for t in toks); voc=[w for w,c in cnt.items() if c>=3]; vi={w:i for i,w in enumerate(voc)}; V=len(voc)
D=[[vi[t] for t in toks if t in vi] for _,toks in rows]; keep=[i for i,x in enumerate(D) if len(x)>=3]; D=[D[i] for i in keep]; N=len(D)
M=np.zeros((N,V),np.float32)
for i,x in enumerate(D): M[i,x]=1
rng=np.random.default_rng(0); perm=rng.permutation(N); tr,te=perm[:int(.8*N)],perm[int(.8*N):]
print('B: concepts',N,'vocab',V,'mean definition size %.1f'%M.sum(1).mean(),'train/test',len(tr),len(te))
def rprec(P,Mm):
    s=0
    for p,m in zip(P,Mm):
        k=int(m.sum()); top=np.argsort(-p)[:k]; s+=m[top].sum()/k
    return s/len(Mm)
freq=M[tr].mean(0); print(f'baseline (most common words, no code): held-out R-precision {rprec(np.tile(freq,(len(te),1)),M[te]):.3f}')
def init(d,H_,seed):
    k=jax.random.split(jax.random.PRNGKey(seed),4); s=lambda a,b,kk:(jax.random.normal(kk,(a,b))*np.sqrt(2/a))
    return {'e1':s(V,H_,k[0]),'b1':jnp.zeros(H_),'e2':s(H_,d,k[1]),'d1':s(d,H_,k[2]),'c1':jnp.zeros(H_),'d2':s(H_,V,k[3]),'c2':jnp.zeros(V)-3.0}
def fwd(p,x):
    z=jax.nn.relu(x@p['e1']+p['b1'])@p['e2']; h=jax.nn.relu(z@p['d1']+p['c1']); return h@p['d2']+p['c2']
def loss(p,x):
    lg=fwd(p,x); return jnp.mean(jnp.sum(jnp.maximum(lg,0)-lg*x+jnp.log1p(jnp.exp(-jnp.abs(lg))),1))
@jax.jit
def step(p,m,v,x,t,lr):
    l,g=jax.value_and_grad(loss)(p,x)
    m=jax.tree_util.tree_map(lambda a,b:0.9*a+0.1*b,m,g); v=jax.tree_util.tree_map(lambda a,b:0.999*a+0.001*b*b,v,g)
    p=jax.tree_util.tree_map(lambda x_,a,b:x_-lr*(a/(1-0.9**t))/(jnp.sqrt(b/(1-0.999**t))+1e-8),p,m,v); return p,m,v,l
Hd=256; print('d   | train R-prec | held-out R-prec | held-out fully-right (>=0.8)')
for d in (2,4,8,16,32,64):
    res=[]
    for seed in (0,1):
        p=init(d,Hd,seed); m=jax.tree_util.tree_map(jnp.zeros_like,p); v=jax.tree_util.tree_map(jnp.zeros_like,p); r=np.random.default_rng(seed); t=0
        for ep in range(150):
            o=r.permutation(tr)
            for b in range(0,len(o),128):
                t+=1; p,m,v,l=step(p,m,v,jnp.asarray(M[o[b:b+128]]),jnp.float32(t),2e-3)
        Ptr=np.asarray(fwd(p,jnp.asarray(M[tr]))); Pte=np.asarray(fwd(p,jnp.asarray(M[te])))
        te_scores=np.array([M[i][np.argsort(-Pte[j])[:int(M[i].sum())]].sum()/M[i].sum() for j,i in enumerate(te)])
        res.append((rprec(Ptr,M[tr]),te_scores.mean(),(te_scores>=0.8).mean()))
    a=np.mean(res,0); print(f'{d:3d} | {a[0]:.3f}        | {a[1]:.3f}           | {a[2]:.3f}',flush=True)
