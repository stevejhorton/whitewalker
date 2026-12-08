"""Matrix-vector product y = W x in the clock (residue) block family, no carries. (Steve 2026-12-08: make it work, good, fast.)
Weights are FIXED signed ints in [-3,3]; activations x signed ints in [-7,7]; d inputs. In every clock of modulus m the product w*x is a fixed wire map from x's one-hot residue to a one-hot (w*x mod m) (zero switches, zero noise). The d products are summed by a snapped switch-add tree (d-1 adds per row per clock). Signed values: centered CRT, legit span |y| <= 21*d. Flag = decoded value outside the legit span (so detectable). Copies: c independent parallel copies of the same row; accept the first unflagged copy.
Noise: each snapped add errs +-1 with prob 2Q((pi/m)/sigma). Inputs encoded noise-free. Trials 3000 (+-1 point).
Pre-registered: H1 noise-free exact for all valid clock sets, d=16 and 64. H2 first-try correct at sigma 0.08, d=64: set C [7,8,9,11] >= 96%, set A [2,3,5,7,11,13] <= 88%. At sigma 0.12, d=16: set B [5,7,8,9] >= 90%. H3 flagged share of wrong outputs: set D [5,7,8,9,11] (R=27720) >= 95%; set B (R=2520) about 73% +-10. H4 with 3 parallel copies the correct rate rises to >= 99% wherever the single-copy correct rate is >= 80%; silent-wrong does NOT fall (it is set by span/R). Reported even if wrong."""
import numpy as np, math
from math import erfc, sqrt
rng=np.random.default_rng(61)
Q=lambda z:0.5*erfc(z/sqrt(2))
perr=lambda m,s: 0.0 if s==0 else 2*Q((np.pi/m)/s)
def crt_c(rs,ms):                      # centered CRT, vectorised over trials: rs list of arrays
    M=math.prod(ms); x=np.zeros_like(rs[0],dtype=object)
    for r,m in zip(rs,ms): Mi=M//m; x=x+r.astype(object)*(Mi*pow(Mi,-1,m))
    x=x%M; return np.where(x>M//2,x-M,x).astype(np.int64)
def row_residues(w,x,ms,sig,T):
    """w,x: (T,d) ints. returns list of residue arrays (T,) per clock after the snapped add tree"""
    out=[]
    for m in ms:
        s=(w*x)%m; e=perr(m,sig)
        while s.shape[1]>1:
            n=s.shape[1]//2*2; a=(s[:,0:n:2]+s[:,1:n:2])%m
            if e>0: a=(a+(rng.random(a.shape)<e)*rng.choice([-1,1],a.shape))%m
            s=np.concatenate([a,s[:,n:]],axis=1) if s.shape[1]%2 else a
        out.append(s[:,0])
    return out
def trial_batch(ms,d,sig,T,copies):
    w=rng.integers(-3,4,(T,d)); x=rng.integers(-7,8,(T,d)); y=(w*x).sum(1); half=21*d
    first=None; accepted=np.full(T,np.nan); got=np.zeros(T,bool)
    for c in range(copies):
        v=crt_c(row_residues(w,x,ms,sig,T),ms); ok=np.abs(v)<=half
        if c==0: first=(v==y,ok)
        take=ok&~got; accepted[take]=v[take]; got|=take
    corr=got&(accepted==y); silent=got&(accepted!=y)
    return first,corr.mean()*100,silent.mean()*100,(~got).mean()*100
sets={'A [2,3,5,7,11,13]':[2,3,5,7,11,13],'B [5,7,8,9]':[5,7,8,9],'C [7,8,9,11]':[7,8,9,11],'D [5,7,8,9,11]':[5,7,8,9,11]}
print('H1 noise-free:')
for d in (16,64):
    for nm,ms in sets.items():
        if math.prod(ms)<2*21*d+1: print(f'  d={d} {nm}: range too small, skipped'); continue
        f,c,s,fl=trial_batch(ms,d,0.0,2000,1); print(f'  d={d} {nm}: correct {c:.1f}%')
T=3000
print('\nfirst try: correct % / wrong-flagged % / silent-wrong %;  with 3 copies: correct % / silent % / fail %')
for d in (16,64):
    for sig in (0.08,0.12):
        print(f'd={d} sigma {sig}')
        for nm,ms in sets.items():
            if math.prod(ms)<2*21*d+1: continue
            f,c1,s1,fl1=trial_batch(ms,d,sig,T,1); eq,ok=f
            cor=100*eq.mean(); fw=100*((~eq)&(~ok)).mean(); sw=100*((~eq)&ok).mean()
            _,c3,s3,fl3=trial_batch(ms,d,sig,T,3)
            share=100*fw/max(fw+sw,1e-9)
            print(f'  {nm:20s} {cor:5.1f} / {fw:5.1f} / {sw:4.1f}  (flagged share of wrong {share:4.0f}%)   3 copies: {c3:5.1f} / {s3:4.1f} / {fl3:4.1f}')
print('\nFast: depth and cells')
for d in (16,64):
    print(f'  d={d}: snapped add levels {math.ceil(math.log2(d))}, product step 0 (wires); all clocks and all output rows run in parallel')
for nm,ms in sets.items():
    for d in (16,64):
        if math.prod(ms)<2*21*d+1: continue
        sw=(d-1)*sum(m*m for m in ms); print(f'  {nm:20s} d={d}: switches per output row ~{sw}, per {d}x{d} layer ~{sw*d} (m*m per live add, estimate)')
print('  reference: a digital 4-bit x 3-bit MAC row of 64 is about 64 small multipliers + an adder tree, order 1e4 gates per row (from memory)')
