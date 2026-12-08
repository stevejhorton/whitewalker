"""Multi-bank small-clock arithmetic with carries (Steve 2026-12-08: more clean small things at once).
A bank = info clocks m_1..m_K (digit base B = prod m_i) + one guard clock g (R_ext = B*g). Number = sum_j d_j B^j. Add N numbers into an accumulator, bank by bank (ripple low to high):
 1. T <- T + a_j on every clock (live add, snapped)   2. T <- T + carry_in (snapped)
 3. carry out: copy all clocks of the bank, run K divide-by-m_k steps (remainder read from clock m_k, shift others, times m_k inverse, drop m_k; all snapped); the guard clock then holds floor(s/B) = carry (exact mixed-radix, no analog sum, no base extension)
 4. guard <- guard - carry*B (snapped). Info clocks already hold the digit.
Final: digit = CRT of info clocks; guard consistency check d mod g == guard flags (detects, not corrects). Noise: snap +-1 with prob 2Q((pi/m)/sigma). Operand encoding noise-free. Single-bank baseline A = clocks 2,3,5,7,11,13, plain add each time, no carries.
Pre-registered: H1 noise-free exact (N=1 and 8, carries included). H2 at sigma 0.12, N=8 success: B6 (2,3 + guard 5, 6 banks) >= 99%, B30 (2,3,5 + guard 7, 3 banks) >= 95%, A about 60% (+-10), B210 (2,3,5,7 + guard 11, 2 banks) <= 40% (worse than A: the mod-11 guard is snapped about 6 times per bank-add). At sigma 0.08: B30 >= 99%, A >= 95%. H3 ripple depth in snapped steps per addition: B6 6*(K+3)=30, B30 3*6=18, B210 2*7=14, A 1. H4 the guard check flags >= 60% of the wrong results of B30 and B6. Reported even if wrong."""
import numpy as np, math
from math import erfc, sqrt
rng=np.random.default_rng(53)
Q=lambda z:0.5*erfc(z/sqrt(2))
def perr(m,sig): return 0.0 if sig==0 else 2*Q((np.pi/m)/sig)
def snp(s,m,sig): return (s+rng.choice([-1,1]))%m if rng.random()<perr(m,sig) else s
def crt(rs,ms):
    M=math.prod(ms); x=0
    for r,m in zip(rs,ms): Mi=M//m; x+=r*Mi*pow(Mi,-1,m)
    return x%M
def bank_add(T,a,cin,info,g,B,sig):
    T={m:snp((T[m]+a[m])%m,m,sig) for m in T}
    if cin: T={m:snp((T[m]+cin)%m,m,sig) for m in T}
    C=dict(T)
    for mk in info:
        r=C.pop(mk); C={m:snp(((s-r)*pow(mk,-1,m))%m,m,sig) for m,s in C.items()}
    c=C[g]; T[g]=snp((T[g]-c*B)%g,g,sig)
    return T,c
def run_banks(info,g,nb,N,sig):
    B=math.prod(info); Rng=B**nb; cl=info+[g]
    nums=[int(rng.integers(0,Rng//N)) for _ in range(N)]; tot=sum(nums)
    T=[{m:0 for m in cl} for _ in range(nb)]
    for x in nums:
        cin=0
        for j in range(nb):
            d=(x//B**j)%B; a={m:d%m for m in cl}
            T[j],cin=bank_add(T[j],a,cin,info,g,B,sig)
    val=0; flag=False
    for j in range(nb):
        d=crt([T[j][m] for m in info],info); val+=d*B**j
        if d%g!=T[j][g]: flag=True
    return val==tot,flag
def run_single(info,N,sig):
    R=math.prod(info); nums=[int(rng.integers(0,R//N)) for _ in range(N)]; tot=sum(nums)
    T={m:0 for m in info}
    for x in nums: T={m:snp((T[m]+x%m)%m,m,sig) for m in info}
    return crt([T[m] for m in info],info)==tot,False
cfgs=[('A  single 2..13 (R=30030)',None),('B210 [2,3,5,7]+11 x2 banks',([2,3,5,7],11,2)),('B30  [2,3,5]+7 x3 banks',([2,3,5],7,3)),('B6   [2,3]+5 x6 banks',([2,3],5,6))]
def go(cfg,N,sig):
    return run_single([2,3,5,7,11,13],N,sig) if cfg is None else run_banks(*cfg[:2],cfg[2],N,sig)
print('H1 noise-free, 1500 trials each:')
for nm,cfg in cfgs:
    for N in (1,8):
        ok=sum(go(cfg,N,0.0)[0] for _ in range(1500)); print(f'  {nm:28s} N={N}: {ok}/1500')
T=1000
print('\ncorrect % / wrong-but-flagged % / silent-wrong %  (1000 trials, +-1.5 points)')
for N in (1,8):
    for sig in (0.05,0.08,0.12):
        print(f'N={N} sigma {sig}')
        for nm,cfg in cfgs:
            ok=fl=si=0
            for _ in range(T):
                c,f=go(cfg,N,sig)
                if c: ok+=1
                elif f: fl+=1
                else: si+=1
            print(f'  {nm:28s} {100*ok/T:5.1f} / {100*fl/T:5.1f} / {100*si/T:5.1f}')
print('\nripple depth per addition (snapped steps):', {'B210':2*(4+3),'B30':3*(3+3),'B6':6*(2+3),'A':1})
