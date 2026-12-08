"""Repeated scaling with only small prime clocks (no prime powers): /p then re-extend a fresh mod-p clock (Steve 2026-12-08: more clean small things in parallel).
Clocks: info [2,3,5,7,11,13] (R=30030), optional spares [17,19]. One cycle = x a (permutation), /p (remainder read from the mod-p clock itself, shift+inverse on all others, drop clock p), snap, then base-extend a new mod-p clock from the remaining info clocks: x mod p = sum_i(y_i*M_i mod p) - alpha*R' mod p, alpha = round(S-0.25) from the analog sum S = sum y_i/m_i + N(0, sigu*sqrt(K)), sigu=0.03, needs x < R'/2 (headroom enforced on x0). Each add on the new clock is snapped. Noise: snap error +-1 with prob 2Q((pi/m)/sigma). Input residues noise-free.
Modes: plain = info clocks only, plain CRT at the end; final = + spares 17,19, subset-consistency decode (<=2 errors) at the end; perop = same decode AND re-encode after every cycle (idealised digital step). 1000 trials per cell (+-1.5 points).
Pre-registered: H1 noise-free exact for /2 x10, x3/2 x8, (/2,/5) x3, with no limit on how many /2 (prime-power set 8,9,25,.. allows only three). H2 plain at sigma 0.08, /2 x8 >= 93%; at sigma 0.12 <= 70% (dominated by clocks 11,13 snaps, not by the new small clock or alpha). H3 final-only decode beats plain by <= 5 points (extension launders a wrong residue into the new clock) while perop beats plain by >= 10 points at sigma 0.12, /2 x8. Reported even if wrong."""
import numpy as np, itertools, math
from math import erfc, sqrt
rng=np.random.default_rng(47)
Q=lambda z:0.5*erfc(z/sqrt(2))
def perr(m,sig): return 0.0 if sig==0 else 2*Q((np.pi/m)/sig)
def snp(s,m,sig): return (s+rng.choice([-1,1]))%m if rng.random()<perr(m,sig) else s
def crt(rs,ms):
    M=math.prod(ms); x=0
    for r,m in zip(rs,ms): Mi=M//m; x+=r*Mi*pow(Mi,-1,m)
    return x%M,M
def decode(st,R,tmax=2):
    ms=list(st); ss=[st[m] for m in ms]; n=len(ms)
    for t in range(tmax+1):
        c=set()
        for drop in itertools.combinations(range(n),t):
            keep=[i for i in range(n) if i not in drop]
            v,Mk=crt([ss[i] for i in keep],[ms[i] for i in keep])
            if Mk>=R and v<R: c.add(v)
        if len(c)==1: return c.pop()
        if len(c)>1: return None
    return None
def run(info0,spares,chain,sig,mode,sigu=0.03):
    inf=list(info0); R=math.prod(inf); c=1; bound=1.0; pre=1.0
    for a,p in chain: bound=max(bound,a*pre); pre*=a/p
    x0=int(rng.integers(0,int((R/2)/bound))); v=x0
    cl=inf+(spares if mode!='plain' else [])
    st={m:x0%m for m in cl}
    for a,p in chain:
        if a>1: st={m:(s*a)%m for m,s in st.items()}; v*=a
        r=st.pop(p); inf.remove(p)
        st={m:((s-r)*pow(p,-1,m))%m for m,s in st.items()}; v//=p; Rp=R//p
        st={m:snp(s,m,sig) for m,s in st.items()}
        K=len(inf); y=[st[m]*pow((Rp//m)%m,-1,m)%m for m in inf]
        S=sum(yi/m for yi,m in zip(y,inf))+(rng.normal(0,sigu*sqrt(K)) if sig>0 else 0)
        al=int(round(S-0.25)); acc=0
        for yi,m in zip(y,inf): acc=snp((acc+yi*(Rp//m))%p,p,sig)
        st[p]=snp((acc-al*Rp)%p,p,sig); inf.append(p)
        if mode=='perop' and sig>0:
            d=decode(st,R)
            if d is None: return False
            st={m:d%m for m in st}
    if mode=='plain': d,_=crt([st[m] for m in inf],inf)
    else: d=decode(st,R)
    return d==v
info=[2,3,5,7,11,13]; sp=[17,19]
chains={'/2 x8':[(1,2)]*8,'x3/2 x8':[(3,2)]*8,'(/2,/5) x3 = /1000':[(1,2),(1,5)]*3}
print('H1 noise-free:')
for nm,ch in (('/2 x10',[(1,2)]*10),)+tuple(chains.items()):
    ok=sum(run(info,sp,ch,0.0,'final') for _ in range(1500)); print(f'  {nm}: {ok}/1500')
T=1000
print('\nsuccess %  plain / final / perop')
for nm,ch in chains.items():
    for sig in (0.05,0.08,0.12):
        r=[100*sum(run(info,sp,ch,sig,m) for _ in range(T))/T for m in ('plain','final','perop')]
        print(f'  {nm:20s} sigma {sig:4.2f}: {r[0]:5.1f} / {r[1]:5.1f} / {r[2]:5.1f}')
Kp=5
print(f'\nper-cycle critical path (snapped steps): x a 1, /p 1, extension adds sequential {Kp}+1 = {Kp+1} or as a tree ceil(log2 {Kp})+1 = {math.ceil(math.log2(Kp))+1}; every clock runs these in parallel')

# Extra (pre-registered after seeing spares hurt): H5 a smaller info set [2,3,5,7] (R=210) is clean: plain >= 98% at sigma 0.12 on /2 x8; and [2,3,5,7,11] (R=2310) lies between. Spares [11,13] on the small set do not beat plain.
print('\nExtra: smaller clock sets, /2 x8   plain / final / perop')
for nm,inf_,spr in (('[2,3,5,7] +[11,13]',[2,3,5,7],[11,13]),('[2,3,5,7,11] +[13,17]',[2,3,5,7,11],[13,17])):
    for sig in (0.08,0.12):
        r=[100*sum(run(inf_,spr,[(1,2)]*8,sig,m) for _ in range(T))/T for m in ('plain','final','perop')]
        print(f'  {nm:22s} R={math.prod(inf_):5d} sigma {sig:4.2f}: {r[0]:5.1f} / {r[1]:5.1f} / {r[2]:5.1f}')
