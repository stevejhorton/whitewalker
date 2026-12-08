"""Realism check on the voted two-layer chain (Steve 2026-12-08: KCL and full differential).
Same chain as chain3.py (16->16->16, clocks [5,7,8,9,11], snapped switch tree, detector array + ReLU/requantize wiring). Changes:
(1) Correlated noise between copies: each snap's phase noise n = sigma*( sqrt(rho)*kappa*z_shared + sqrt(1-rho)*z_indep ); z_shared is the SAME for all copies at the same snap site (shared supply/substrate), z_indep differs. rho = fraction of noise variance that is shared (single-ended, kappa=1). Full differential is modelled as kappa<1 (common-mode rejection of the shared part; kappa=0.1 is 20 dB, an ASSUMPTION, swept). Error step = sign(n) when |n| > pi/m.
(2) The vote is a KCL sum: each copy puts its winning candidate's line high (weight 1 + eps_copy, eps ~ N(0, 0.05^2) copy gain mismatch); lines summed per candidate; noise N(0, sw^2) on every summed line (in units of one copy's vote); a winner-take-all picks the largest.
Effective independent+shared sigma: sigma_eff = sigma*sqrt((1-rho)+rho*kappa^2).
Pre-registered (sigma = 0.12 total, 5 copies voted, both layers; whole 16-vector exact): H1 noise-free exact. H2 single-ended, rho 0.5: <= 90%; rho 0.9: between 40% and 65% (copies nearly identical, close to the single-copy 45.8%). H3 differential kappa 0.1: single copy at rho 0.9 >= 99% (sigma_eff = 0.04), vote >= 99.9%; at rho 0.3 single copy about 93% (sigma_eff = 0.10) and the vote >= 99.5%. H4 WTA noise sw (rho 0, kappa 1, c=5): >= 99% up to sw 0.3; >= 97% at 0.5; <= 90% at 1.0. 600 trials x 16 outputs (+-2 points).
Reported even if wrong."""
import numpy as np, math
rng=np.random.default_rng(79)
D=[5,7,8,9,11]; K=len(D); d=16; half=336; step_q=half//7; cand=np.arange(-half,half+1); NC=len(cand)
f=lambda y: np.minimum(7,np.maximum(y,0)//step_q)
WID=(8,4,2,1)
def copy_vals(w,x,sig,rho,kappa,zs):
    R=w.shape[0]; score=np.zeros((R,NC),np.int8)
    for m in D:
        s=(w*x)%m
        for lv in range(4):
            a=(s[:,0::2]+s[:,1::2])%m
            if sig>0:
                n=sig*(math.sqrt(rho)*kappa*zs[m][lv]+math.sqrt(1-rho)*rng.standard_normal(a.shape))
                a=(a+(np.abs(n)>np.pi/m)*np.sign(n).astype(int))%m
            s=a
        score+=(s[:,0][:,None]==(cand[None,:]%m))
    return cand[score.argmax(1)]
def layer(W,X,sig,rho,kappa,c,sw):
    T=X.shape[0]; n=W.shape[0]; w=np.tile(W,(T,1)); x=np.repeat(X,n,axis=0); R=T*n
    zs={m:[rng.standard_normal((R,wd)) for wd in WID] for m in D}
    vs=[copy_vals(w,x,sig,rho,kappa,zs) for _ in range(c)]
    if c==1 and sw==0: return vs[0].reshape(T,n)
    V=np.zeros((R,NC)); ar=np.arange(R)
    for v in vs: V[ar,v+half]+=1+rng.normal(0,0.05)
    if sw>0: V+=rng.normal(0,sw,V.shape)
    return cand[V.argmax(1)].reshape(T,n)
def run(sig,rho,kappa,c,sw,T=600):
    W1=rng.integers(-3,4,(d,d)); W2=rng.integers(-3,4,(d,d)); X=rng.integers(-7,8,(T,d))
    y2i=f(X@W1.T)@W2.T
    h=f(layer(W1,X,sig,rho,kappa,c,sw)); y2=layer(W2,h,sig,rho,kappa,c,sw)
    return (y2==y2i).mean()*100,(y2==y2i).all(1).mean()*100
print('H1 noise-free:',run(0.0,0.0,1.0,5,0.0,200))
S=0.12
print('\nwhole-vector exact %  (element exact in brackets), sigma 0.12 total, WTA noise 0')
print('               single-ended (kappa 1)             full differential (kappa 0.1)')
print('  rho      eff sigma  single c=1   vote c=5     eff sigma  single c=1   vote c=5')
for rho in (0.0,0.3,0.6,0.9):
    cells=[]
    for kappa in (1.0,0.1):
        e=S*math.sqrt((1-rho)+rho*kappa**2); a=run(S,rho,kappa,1,0.0); b=run(S,rho,kappa,5,0.0)
        cells.append(f'{e:5.3f}   {a[1]:5.1f} ({a[0]:4.1f})  {b[1]:5.1f} ({b[0]:4.1f})')
    print(f'  {rho:3.1f}      '+'     '.join(cells))
print('\ncommon-mode rejection sweep at rho 0.9, vote c=5 / single (whole-vector %):')
for kappa in (1.0,0.5,0.3,0.1):
    a=run(S,0.9,kappa,1,0.0); b=run(S,0.9,kappa,5,0.0); print(f'  kappa {kappa:3.1f} (eff sigma {S*math.sqrt(0.1+0.9*kappa**2):.3f}): single {a[1]:5.1f}  vote {b[1]:5.1f}')
print('\nWTA/summing-line noise sw (rho 0, kappa 1, c=5, sigma 0.12) whole-vector %:')
for sw in (0.0,0.3,0.5,1.0,1.5): print(f'  sw {sw:3.1f}: {run(S,0.0,1.0,5,sw)[1]:5.1f}')
