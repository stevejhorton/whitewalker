"""Two-layer chain with parallel copies and flag-and-redo (Steve 2026-12-08: let's see what this Rube Goldberg machine does).
Same chain as chain2.py (16->16->16, fixed random signed weights, clocks [5,7,8,9,11], snapped switch tree, detector array best match + ReLU/requantize wiring). New: each layer is run as c independent parallel copies (independent snap noise). Strategies: single (c=1); flag = accept the first copy whose detector is confident (unique winner with score >= K-1, i.e. all clocks agree or exactly one disagrees), else the first copy's arbitrary winner; vote = value held by most copies (ties: earliest copy). Applied to the last layer only ('L2') or to both layers ('both'). Cost: c x the hardware per protected layer, no extra time (copies run in parallel).
Pre-registered: H1 noise-free exact. H2 at sigma 0.12: flag with c=3 on both layers gives whole-vector exact >= 90% (up from 48.3% single), last layer only >= 70%. H3 vote with c=3 is within 5 points of flag with c=3 (both layers, sigma 0.12). H4 at sigma 0.15 the c=3 both-layers whole-vector is <= 50%, and c=5 is between 30% and 80%. H5 element-wise final accuracy with c=3 both layers at sigma 0.12 >= 98.5%. Reported even if wrong. 1000 trials x 16 outputs."""
import numpy as np, math
from math import erfc, sqrt
rng=np.random.default_rng(73)
Q=lambda z:0.5*erfc(z/sqrt(2)); perr=lambda m,s: 0.0 if s==0 else 2*Q((np.pi/m)/s)
def row_residues(w,x,ms,sig):
    out=[]
    for m in ms:
        s=(w*x)%m; e=perr(m,sig)
        while s.shape[1]>1:
            n=s.shape[1]//2*2; a=(s[:,0:n:2]+s[:,1:n:2])%m
            if e>0: a=(a+(rng.random(a.shape)<e)*rng.choice([-1,1],a.shape))%m
            s=np.concatenate([a,s[:,n:]],axis=1) if s.shape[1]%2 else a
        out.append(s[:,0])
    return out
D=[5,7,8,9,11]; K=len(D); d=16; half=336; step=half//7; cand=np.arange(-half,half+1)
f=lambda y: np.minimum(7,np.maximum(y,0)//step)
def one_copy(W,X,sig):
    T=X.shape[0]; n=W.shape[0]; w=np.tile(W,(T,1)); x=np.repeat(X,n,axis=0)
    res=row_residues(w,x,D,sig); R=len(res[0]); score=np.zeros((R,len(cand)),np.int8)
    for m,r in zip(D,res): score+=(r[:,None]==(cand[None,:]%m))
    mx=score.max(1); nw=(score==mx[:,None]).sum(1); val=cand[score.argmax(1)]
    return val.reshape(T,n),((nw==1)&(mx>=K-1)).reshape(T,n)
def layer(W,X,sig,c,strat):
    vs=[];cs=[]
    for _ in range(c): v,cf=one_copy(W,X,sig); vs.append(v); cs.append(cf)
    if c==1: return vs[0]
    vs=np.stack(vs); cs=np.stack(cs)
    if strat=='flag':
        first=np.argmax(cs,axis=0); anyc=cs.any(0); first=np.where(anyc,first,0)
        return np.take_along_axis(vs,first[None],0)[0]
    cnt=(vs[:,None]==vs[None,:]).sum(1); best=np.argmax(cnt,axis=0)
    return np.take_along_axis(vs,best[None],0)[0]
def run(sig,T,c1,c2,strat):
    W1=rng.integers(-3,4,(d,d)); W2=rng.integers(-3,4,(d,d)); X=rng.integers(-7,8,(T,d))
    hi=f(X@W1.T); y2i=hi@W2.T
    h=f(layer(W1,X,sig,c1,strat)); y2=layer(W2,h,sig,c2,strat)
    return (y2==y2i).mean()*100,(y2==y2i).all(1).mean()*100
print('H1 noise-free:',run(0.0,300,3,3,'flag'))
T=1000
print('\n(element exact % / whole 16-vector exact %)')
cfgs=[('single c=1',1,1,'flag'),('L2 only flag c=3',1,3,'flag'),('both flag c=2',2,2,'flag'),('both flag c=3',3,3,'flag'),('both vote c=3',3,3,'vote'),('both flag c=5',5,5,'flag'),('both vote c=5',5,5,'vote')]
print(f'  {"":20s}'+''.join(f'   sigma {s:4.2f}   ' for s in (0.10,0.12,0.15)))
for nm,c1,c2,st in cfgs:
    row=[]
    for sig in (0.10,0.12,0.15):
        e,v=run(sig,T,c1,c2,st); row.append(f'  {e:5.1f} / {v:5.1f} ')
    print(f'  {nm:20s}'+''.join(row))
print('\nhardware: copies multiply the protected layers (c=3 on both layers = 3x the tiles); time unchanged because copies run in parallel')
