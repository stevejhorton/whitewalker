"""Maths in neighbourhoods (Steve 2026-12-08): (a) do maths-vocabulary words form their own neighbourhood? (b) do number tokens have structure in the vectors?
GloVe-100, top 20,000 tokens (alphabetic words len>=3 for the graph; digit tokens separate). 10-NN graph + Louvain as hood.py.
Pre-registered:
 H1: of ~30 maths words (theorem, equation, integral, derivative, matrix, polynomial, algebra, calculus, geometry, vector, function, variable, sum, product, ratio, formula, proof, axiom, logarithm, sine, cosine, tangent, fraction, integer, prime, arithmetic, multiply, divide, subtract, add) found in the graph, >= 50% land in ONE neighbourhood (largest share).
 H2: digit tokens 0..200: cosine similarity falls with log distance |i-j| (Spearman < -0.5).
 H3: parity (even/odd) of tokens 0..999 can be decoded from the vector above chance (cross-validated logistic regression > 60%), and last digit above chance (> 20% vs 10%), showing a periodic code like the one reported inside LLMs.
 H4: arithmetic does not live in the neighbourhoods: v(a)+v(b) is NOT nearest to v(a+b) (hit rate for a,b in 1..50, top-5 among tokens 0..200, < 10%).
My guess: H1 about 50-70% (borderline), H2 holds, H3 parity holds weakly (60-70%), H4 holds.
Reported even if wrong."""
import numpy as np, networkx as nx, collections
from scipy.stats import spearmanr
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score
W,X,D={},[],{}
Wl=[]
with open('glove100.txt',encoding='utf8') as f:
    next(f)
    for l in f:
        q=l.rstrip().split(' '); w=q[0]; v=np.asarray(q[1:],dtype=np.float32)
        if w.isdigit() and int(w)<=1000 and str(int(w))==w: D[int(w)]=v
        if w.isalpha() and len(w)>=3 and len(Wl)<20000: Wl.append(w); X.append(v)
X=np.vstack(X); mu=X.mean(0); U=X-mu; U/=np.linalg.norm(U,axis=1,keepdims=True); ix={w:i for i,w in enumerate(Wl)}
print('digit tokens found 0..1000:',len(D))
nb=np.zeros((len(Wl),10),int); SV=np.zeros((len(Wl),10),np.float32)
for a in range(0,len(Wl),1000):
    B=U[a:a+1000]@U.T
    for r in range(B.shape[0]): B[r,a+r]=-9
    p=np.argpartition(-B,10,axis=1)[:,:10]; nb[a:a+1000]=p; SV[a:a+1000]=np.take_along_axis(B,p,1)
g=nx.Graph(); g.add_nodes_from(range(len(Wl)))
for i in range(len(Wl)):
    for k,j in enumerate(nb[i]): g.add_edge(i,int(j),weight=float(SV[i,k]))
cs=nx.community.louvain_communities(g,weight='weight',seed=1); lab=np.zeros(len(Wl),int)
for a,s in enumerate(cs):
    for i in s: lab[i]=a
print(f'graph {len(Wl)} words, {lab.max()+1} neighbourhoods')
M='theorem equation integral derivative matrix polynomial algebra calculus geometry vector function variable sum product ratio formula proof axiom logarithm sine cosine tangent fraction integer prime arithmetic multiply divide subtract add'.split()
f_=[w for w in M if w in ix]; print('found',len(f_),'of',len(M),'missing',[w for w in M if w not in ix])
cnt=collections.Counter(lab[ix[w]] for w in f_); top,n=cnt.most_common(1)[0]
print(f'H1: largest share {n}/{len(f_)} = {n/len(f_):.0%} in neighbourhood #{top}; spread of the rest: {dict(cnt.most_common(6))}')
idx=np.where(lab==top)[0]; deg=dict(g.degree(weight='weight')); print('  that neighbourhood size',len(idx),'hubs:',[Wl[i] for i in sorted(idx,key=lambda i:-deg[i])[:10]])
for c,k in cnt.most_common(4)[1:]:
    idx=np.where(lab==c)[0]; print(f'  #{c} ({k} maths words) hubs:',[Wl[i] for i in sorted(idx,key=lambda i:-deg[i])[:6]],' maths words here:',[w for w in f_ if lab[ix[w]]==c])
print('  maths words in main hood:',[w for w in f_ if lab[ix[w]]==top])
# H2
ns=[n for n in range(0,201) if n in D]; V=np.stack([D[n] for n in ns]); V=V-V.mean(0); V/=np.linalg.norm(V,axis=1,keepdims=True); C=V@V.T
iu=np.triu_indices(len(ns),1); dist=np.abs(np.array(ns)[iu[0]]-np.array(ns)[iu[1]])
print(f'H2: cosine vs log distance Spearman {spearmanr(C[iu],np.log1p(dist))[0]:.2f}; vs linear distance {spearmanr(C[iu],dist)[0]:.2f}')
# H3
ns=[n for n in range(0,1000) if n in D]; V=np.stack([D[n] for n in ns]); V=V-V.mean(0); y2=np.array([n%2 for n in ns]); y10=np.array([n%10 for n in ns]); y5=np.array([n%5 for n in ns])
for name,y,ch in (('parity',y2,.5),('mod 5',y5,.2),('last digit',y10,.1)):
    sc=cross_val_score(LogisticRegression(max_iter=2000),V,y,cv=5).mean(); print(f'H3: {name} decoded {sc:.0%} (chance {ch:.0%})')
# control: same probe on a SHUFFLED label
rs=np.random.default_rng(0).permutation(y2); print('   parity with shuffled labels:',f'{cross_val_score(LogisticRegression(max_iter=2000),V,rs,cv=5).mean():.0%}')
# 'plain frequency' control: parity of rank-matched random words is not meaningful; instead test small numbers only (<100) where counts are high
m=[k for k,n in enumerate(ns) if n<100]; print('   parity, numbers <100 only:',f'{cross_val_score(LogisticRegression(max_iter=2000),V[m],y2[m],cv=5).mean():.0%}')
# H4
pool=[n for n in range(0,201) if n in D]; P=np.stack([D[n] for n in pool]); P=P-P.mean(0); P/=np.linalg.norm(P,axis=1,keepdims=True); hit=tot=0; hit1=0
for a in range(1,51):
    for b in range(1,51):
        q=P[pool.index(a)]+P[pool.index(b)]; q/=np.linalg.norm(q); s=P@q; s[pool.index(a)]=-9; s[pool.index(b)]=-9
        top5=[pool[k] for k in np.argsort(-s)[:5]]; hit+=(a+b) in top5; hit1+=top5[0]==a+b; tot+=1
print(f'H4: v(a)+v(b) -> a+b in top 5: {hit/tot:.1%}, top 1: {hit1/tot:.1%} ({tot} sums)')
