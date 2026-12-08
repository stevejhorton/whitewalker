"""Reverse pyramid: adder tree per bank (carry-save) with ONE carry-resolution pass at the bottom, vs the sequential loop with a carry extraction after every add (banks.py, row BE). (Steve 2026-12-08)
Tree: per bank and per clock (guard included), N operand residues are added pairwise, log2(N) levels, every add snapped. Bank sum s_j is allowed to exceed the digit base B up to R_ext = B*g (needs N <= g). Then one pass low to high: add carry_in (snapped), extract carry by the divide-by-modulus steps on a copy until only the guard clock remains, reset guard by carry*B (snapped), pass carry up (it can be up to N-1, not just 0/1).
Loop L = BE method for comparison. Noise: snap +-1 with prob 2Q((pi/m)/sigma); operand encoding noise-free; 1000 trials per cell (+-1.5 points).
Pre-registered: H1 noise-free exact for P at N=5 (all four configs), N=7 (B30,B210,A), N=10 (B210,A). H2 at sigma 0.12, N=5: P beats L by >=10 points for B210 (its mod-11 guard is snapped far fewer times); B30 and B6 both >=98% for P and L (difference <=2 points); single bank A: P = L within 3 points (no carries, same number of adds). H3 critical path in snapped steps, L naive = N*nb*(K+3) and P = ceil(log2 N) + nb*(K+3): B30 90 vs 21, B6 150 vs 33, B210 70 vs 17 at N=5. Reported even if wrong."""
import numpy as np, math
from math import erfc, sqrt
rng=np.random.default_rng(59)
Q=lambda z:0.5*erfc(z/sqrt(2))
def perr(m,sig): return 0.0 if sig==0 else 2*Q((np.pi/m)/sig)
def snp(s,m,sig): return (s+rng.choice([-1,1]))%m if rng.random()<perr(m,sig) else s
def crt(rs,ms):
    M=math.prod(ms); x=0
    for r,m in zip(rs,ms): Mi=M//m; x+=r*Mi*pow(Mi,-1,m)
    return x%M
def extract(T,info,g,B,sig):
    C=dict(T)
    for mk in info:
        r=C.pop(mk); C={m:snp(((s-r)*pow(mk,-1,m))%m,m,sig) for m,s in C.items()}
    c=C[g]; T[g]=snp((T[g]-c*B)%g,g,sig); return T,c
def bank_add(T,a,cin,info,g,B,sig):
    T={m:snp((T[m]+a[m])%m,m,sig) for m in T}
    if cin: T={m:snp((T[m]+cin)%m,m,sig) for m in T}
    return extract(T,info,g,B,sig)
def tree_sum(vals,m,sig):
    while len(vals)>1:
        nxt=[snp((vals[i]+vals[i+1])%m,m,sig) for i in range(0,len(vals)-1,2)]
        if len(vals)%2: nxt.append(vals[-1])
        vals=nxt
    return vals[0]
def run(info,g,nb,N,sig,mode):
    B=math.prod(info); Rng=B**nb; cl=info+[g]
    nums=[int(rng.integers(0,Rng//N)) for _ in range(N)]; tot=sum(nums)
    if mode=='L':
        T=[{m:0 for m in cl} for _ in range(nb)]
        for x in nums:
            cin=0
            for j in range(nb):
                d=(x//B**j)%B; T[j],cin=bank_add(T[j],{m:d%m for m in cl},cin,info,g,B,sig)
    else:
        T=[{m:tree_sum([((x//B**j)%B)%m for x in nums],m,sig) for m in cl} for j in range(nb)]
        cin=0
        for j in range(nb):
            if cin: T[j]={m:snp((T[j][m]+cin)%m,m,sig) for m in cl}
            T[j],cin=extract(T[j],info,g,B,sig)
    val=0
    for j in range(nb): val+=crt([T[j][m] for m in info],info)*B**j
    return val==tot
def run_single(info,N,sig):
    R=math.prod(info); nums=[int(rng.integers(0,R//N)) for _ in range(N)]; tot=sum(nums)
    L={m:0 for m in info}
    for x in nums: L={m:snp((L[m]+x%m)%m,m,sig) for m in info}
    Tt={m:tree_sum([x%m for x in nums],m,sig) for m in info}
    return (crt([L[m] for m in info],info)==tot, crt([Tt[m] for m in info],info)==tot)
cfgs=[('B210 [2,3,5,7]+11 x2',([2,3,5,7],11,2)),('B30  [2,3,5]+7 x3',([2,3,5],7,3)),('B6   [2,3]+5 x6',([2,3],5,6))]
A=[2,3,5,7,11,13]
print('H1 noise-free (1500 each):')
for N,names in ((5,('B210','B30','B6','A')),(7,('B210','B30','A')),(10,('B210','A'))):
    for nm,cfg in cfgs:
        if nm.split()[0] in names: print(f'  P {nm:22s} N={N}: {sum(run(*cfg[:2],cfg[2],N,0.0,"P") for _ in range(1500))}/1500')
    if 'A' in names: print(f'  P {"A single 2..13":22s} N={N}: {sum(run_single(A,N,0.0)[1] for _ in range(1500))}/1500')
T=1000
print('\nsuccess %  loop L / pyramid P')
for N in (5,7):
    for sig in (0.08,0.12):
        print(f'N={N} sigma {sig}')
        for nm,cfg in cfgs:
            if N==7 and nm.startswith('B6'): continue
            l=100*sum(run(*cfg[:2],cfg[2],N,sig,'L') for _ in range(T))/T; p=100*sum(run(*cfg[:2],cfg[2],N,sig,'P') for _ in range(T))/T
            print(f'  {nm:22s} {l:5.1f} / {p:5.1f}')
        r=[run_single(A,N,sig) for _ in range(T)]
        print(f'  {"A single 2..13":22s} {100*sum(a for a,b in r)/T:5.1f} / {100*sum(b for a,b in r)/T:5.1f}')
print('\ncritical path, snapped steps (N=5): loop naive N*nb*(K+3) vs pyramid ceil(log2 N)+nb*(K+3)')
for nm,K,nb in (('B210',4,2),('B30',3,3),('B6',2,6)): print(f'  {nm}: {5*nb*(K+3)} vs {math.ceil(math.log2(5))+nb*(K+3)}')
print('carry cascade cells (clock updates in the unrolled divide triangle): K(K+1)/2 per bank:',{k:k*(k+1)//2 for k in (2,3,4)})
