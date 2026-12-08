"""Base extension after a /100 chain (Steve 2026-12-08: restore range by adding clocks).
State: info clocks [2,9,7,11,13] (R=18018, what is left of 8,9,25,7,11,13 after /100), residues correct; spare clock(s) tracked. Goal: add new clocks (8 replacing 2, and 25) so the original set is restored.
Identity: x = sum_i y_i*M_i - alpha*R, y_i = r_i*(M_i^-1 mod m_i) mod m_i, M_i=R/m_i, alpha = floor(sum y_i/m_i) in 0..K-1. So x mod m_new = (sum_i y_i*M_i mod m_new) - alpha*R mod m_new; each term is a fixed lookup of one residue, the sum is K live adds (one-hot controlled shifts, snapped).
M1 (Shenoy-Kumaresan): alpha from a redundant clock m_r tracked through earlier ops: alpha = (sum_i y_i*M_i mod m_r - x_r)*R^-1 mod m_r (exact when m_r > K-1). Needs no analog sum.
M2 (analog alpha): alpha = round(S - 0.25), S = sum y_i/m_i with Gaussian noise sigma_u*sqrt(K); needs x < R/2 (one bit of headroom), margin 0.25.
Noise: every snapped step on a clock of modulus m errs +-1 with prob 2Q((pi/m)/sigma). Info residues and tracked spare are assumed correct on entry.
Pre-registered: H1 noise-free exact for both (m_r=5 with K=5), and m_r=5 FAILS with K=6 (alpha can be 5). H2 extension is the noisiest step: M1 with target {8,25} succeeds <=55% at sigma 0.08 (about six snaps on the mod-25 clock) but >=95% when the target is {8,5}. H3 M2 (sigma_u 0.03) and M1 differ by <=5 points at sigma 0.08 for the same target, since the target-clock snaps dominate, not alpha. Reported even if wrong."""
import numpy as np, math
from math import erfc, sqrt
rng=np.random.default_rng(43)
Q=lambda z:0.5*erfc(z/sqrt(2))
def perr(m,sig): return 0.0 if sig==0 else 2*Q((np.pi/m)/sig)
def snp(s,m,sig,cnt):
    cnt[0]+=1
    return (s+rng.choice([-1,1]))%m if rng.random()<perr(m,sig) else s
def extend(x,info,targets,method,mr,sig,sigu=0.03):
    R=math.prod(info); K=len(info); cnt=[0]
    y=[(x%m)*pow((R//m)%m,-1,m)%m for m in info]; Mi=[R//m for m in info]
    if method=='M1':
        acc=0
        for yi,M in zip(y,Mi): acc=snp((acc+yi*M)%mr,mr,sig,cnt)
        acc=snp((acc-x%mr)%mr,mr,sig,cnt)
        al=snp(acc*pow(R%mr,-1,mr)%mr,mr,sig,cnt)
    else:
        S=sum(yi/m for yi,m in zip(y,info))+rng.normal(0,sigu*sqrt(K))
        al=int(round(S-0.25))
    out=[]
    for mt in targets:
        acc=0
        for yi,M in zip(y,Mi): acc=snp((acc+yi*M)%mt,mt,sig,cnt)
        acc=snp((acc-al*R)%mt,mt,sig,cnt); out.append(acc)
    return out,al,cnt[0]
info=[2,9,7,11,13]; R=math.prod(info)
# H1 noise-free
for method,mr,inf in (('M1',5,info),('M1',17,info),('M2',0,info),('M1',5,[2,9,7,11,13,17])):
    Rr=math.prod(inf); ok=0;n=2000
    for _ in range(n):
        x=int(rng.integers(0,Rr//2 if method=='M2' else Rr))
        o,al,_=extend(x,inf,[8,25],method,mr,0.0); ok+= o==[x%8,x%25]
    print(f'noise-free {method} m_r={mr} K={len(inf)}: {ok}/{n} exact')
T=3000
cfg=[('M1 m_r=5  ->{8,25}','M1',5,[8,25]),('M1 m_r=17 ->{8,25}','M1',17,[8,25]),('M1 m_r=17 ->{8,5}','M1',17,[8,5]),('M2 analog ->{8,25}','M2',0,[8,25]),('M2 analog ->{8,5}','M2',0,[8,5])]
print('\nsuccess % (both new residues right), alpha-wrong %, snaps  [3000 trials, +-1 to 2 points]')
for sig in (0.03,0.05,0.08,0.12):
    print(f'sigma {sig}')
    for name,method,mr,tg in cfg:
        ok=aw=0; sn=0
        for _ in range(T):
            x=int(rng.integers(0,R//2 if method=='M2' else R))
            o,al,c=extend(x,info,tg,method,mr,sig)
            y=[(x%m)*pow((R//m)%m,-1,m)%m for m in info]; at=int(sum(yi*(R//m) for yi,m in zip(y,info))-x)//R
            ok+= o==[x%t for t in tg]; aw+= al!=at; sn=c
        print(f'  {name:20s} {100*ok/T:5.1f}   alpha wrong {100*aw/T:4.1f}   snaps {sn}')
print('\nM2 alpha error alone vs analog noise sigma_u (K=5):')
for su in (0.01,0.03,0.05,0.1):
    aw=0
    for _ in range(20000):
        x=int(rng.integers(0,R//2)); y=[(x%m)*pow((R//m)%m,-1,m)%m for m in info]
        S=sum(yi/m for yi,m in zip(y,info))+rng.normal(0,su*sqrt(5)); at=int(sum(yi*(R//m) for yi,m in zip(y,info))-x)//R
        aw+= int(round(S-0.25))!=at
    print(f'  sigma_u {su}: alpha wrong {100*aw/20000:.2f}%')

# targeted check of H1's m_r=5, K=6 failure claim (random sampling almost never reaches alpha=5)
inf6=[2,9,7,11,13,17]; R6=math.prod(inf6)
y=[m-1 for m in inf6]; r=[(yi*(R6//m))%m for yi,m in zip(y,inf6)]
x=sum(ri*(R6//m)*pow((R6//m)%m,-1,m) for ri,m in zip(r,inf6))%R6
at=(sum(yi*(R6//m) for yi,m in zip(y,inf6))-x)//R6
o,al,_=extend(x,inf6,[8,25],'M1',5,0.0)
print(f'\ntargeted K=6, m_r=5: true alpha {at}, M1 alpha {al}, new residues {o} vs true {[x%8,x%25]}')
