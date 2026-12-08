"""Loop-built scaling in a residue clock set (Steve 2026-12-08: prebuilt mod rows, scale to any number by looping).
Elementary ops on snapped residues: xa = multiply every residue by a (fixed permutation per clock); /p = read r = s_k mod p from the clock whose modulus is a multiple of p, then every OTHER clock s -> (s - r) * p^-1 mod m, and clock k drops from p^j to p^(j-1) with s -> (s_k - r)/p.
Noise: after each elementary op every clock snaps; with prob 2Q((pi/m)/sigma) it lands on a neighbouring residue (+-1). Initial encode is noise-free.
Strategies: raw = info clocks only, plain CRT; final = + spare clocks 17,19, subset-consistency decode (<=2 errors) only at the end; perop = same decode AND re-encode after every elementary op (idealised: costs a digital decode per op).
Pre-registered: H1 noise-free loop result equals floor(a*x/b) in 100% of feasible trials, and range shrinks by exactly b. H2 perop beats final by >=10 points on /100 at sigma=0.08. H3 swapping the mod-25 clock for mod-5 (/10 only) raises 'final' success at sigma=0.08 by >=8 points, because the mod-25 clock is read for the remainder and has margin pi/25. H4 most failures of 'final' contain a remainder misread (clock k wrong when read).
Reported even if wrong."""
import numpy as np, itertools, math
from math import erfc, sqrt
rng=np.random.default_rng(41)
Q=lambda z:0.5*erfc(z/sqrt(2))
def perr(m,sig): return 0.0 if m<=1 else 2*Q((np.pi/m)/sig)
def crt(rs,ms):
    M=math.prod(ms); x=0
    for r,m in zip(rs,ms): Mi=M//m; x+=r*Mi*pow(Mi,-1,m)
    return x%M,M
def mul(st,a): return [[m,(s*a)%m] for m,s in st]
def div(st,p):
    ks=[i for i,(m,s) in enumerate(st) if m%p==0]
    if not ks: return None,None
    k=ks[0]; mk,sk=st[k]; r=sk%p; new=[]
    for i,(m,s) in enumerate(st):
        if i==k:
            m2=mk//p
            if m2>1: new.append([m2,((sk-r)//p)%m2])
        else: new.append([m,((s-r)*pow(p,-1,m))%m])
    return new,(k,sk)
def snap(st,sig):
    return [[m,(s+rng.choice([-1,1]))%m if rng.random()<perr(m,sig) else s] for m,s in st]
def decode(st,R,tmax=2):
    ms=[m for m,s in st]; ss=[s for m,s in st]; n=len(ms)
    for t in range(tmax+1):
        c=set()
        for drop in itertools.combinations(range(n),t):
            keep=[i for i in range(n) if i not in drop]
            v,Mk=crt([ss[i] for i in keep],[ms[i] for i in keep])
            if Mk>=R and v<R: c.add(v)
        if len(c)==1: return c.pop()
        if len(c)>1: return None
    return None
def factors(b):
    f=[];p=2
    while b>1:
        while b%p==0: f.append(p); b//=p
        p+=1
    return f
def run(chain,info,spares,sig,mode):
    """mode raw/final/perop; sig=0 noise-free. returns (correct, misread, feasible)"""
    R0=math.prod(info); amax=1;c=1
    for a,b in chain: c*=a; amax=max(amax,c)
    x0=int(rng.integers(0,R0//amax)); v=x0
    cl=info+(spares if mode!='raw' else [])
    st=[[m,x0%m] for m in cl]; ex=[row[:] for row in st]; Rinfo=R0; mis=False
    for a,b in chain:
        ops=([('x',a)] if a>1 else [])+[('d',p) for p in factors(b)]
        for kind,q in ops:
            if kind=='x': st=mul(st,q); ex=mul(ex,q); v=v*q
            else:
                ex2,_=div(ex,q)
                if ex2 is None: return None,None,False
                st2,kk=div(st,q)
                if kk and st[kk[0]][1]!=ex[kk[0]][1]: mis=True
                st,ex=st2,ex2; v//=q; Rinfo//=q
            if sig>0:
                st=snap(st,sig)
                if mode=='perop':
                    d=decode(st,Rinfo)
                    if d is None: return False,mis,True
                    st=[[m,d%m] for m,s in st]
    if mode=='raw': d,_=crt([s for m,s in st],[m for m,s in st])
    else: d=decode(st,Rinfo)
    return d==v,mis,True
# H1 noise-free
info=[8,9,25,7,11,13]; ok=n=0; shrink_ok=True
for _ in range(4000):
    chain=[(int(rng.choice([1,2,3,5,7])),int(rng.choice([1,2,3,5,6,10,7,11,13,4,9]))) for _ in range(int(rng.integers(1,4)))]
    r=run(chain,info,[17,19],0,'final')
    if r[2]: n+=1; ok+=bool(r[0])
print(f'H1 noise-free random chains: {ok}/{n} exact'); 
R=math.prod(info); print('range',R,'-> after /100:',R//100,f'  ({math.log2(R):.1f} -> {math.log2(R//100):.1f} bits, {math.log2(100):.2f} bits per /100)')
T=1000
sets={'25-set':[8,9,25,7,11,13],'5-set':[8,9,5,7,11,13]}
scen={'/10':[(1,10)],'/100':[(1,100)],'x3/2,x5/3,/5':[(3,2),(5,3),(1,5)]}
print('\nsuccess %  [raw / final / perop]   (misread share of final failures)')
for sn,chain in scen.items():
    for setn,inf in sets.items():
        if setn=='5-set' and sn!='/10': continue
        for sig in (0.03,0.05,0.08,0.12):
            res={}
            for mode in ('raw','final','perop'):
                w=0;mf=0;fl=0;tot=0
                for _ in range(T):
                    ok_,mis,f=run(chain,inf,[17,19],sig,mode)
                    if f: tot+=1; w+=bool(ok_)
                    if mode=='final' and f and not ok_: fl+=1; mf+=bool(mis)
                res[mode]=(100*w/max(tot,1),fl,mf)
            print(f'{sn:13s} {setn:7s} sig {sig:4.2f}: {res["raw"][0]:5.1f} / {res["final"][0]:5.1f} / {res["perop"][0]:5.1f}   misread {res["final"][2]}/{res["final"][1]}')
