"""Big numbers with per-clock readout (Steve 2026-12-08: do the math in analog, convert only at the ends; how does it handle bigger numbers?).
Each clock is decoded on its own (hard decision: nearest hand position, T columns per clock), then residues are combined by the Chinese remainder theorem (CRT).
Ranges R = 1e4, 1e6, 1e9. 'needed' = first primes whose product >= R. 'redundant' = 3 more primes, used with subset-consistency decoding (redundant residue number system):
 try every subset of k=len(needed) moduli, CRT it, keep candidates < R, pick the one agreeing with the most clocks.
Decoders: (a) hard, needed only (any wrong residue = wrong answer); (b) hard + 3 redundant moduli; (c) joint soft over all candidates (only R=1e4, columns = R).
Phase noise eps ~ N(0, sigma^2) rad per clock: hard residue = (s + round(T*eps/2pi)) mod T.
Pre-registered: H1: (a) degrades quickly with R because every extra clock is another chance of a wrong residue and the big moduli are fragile; H2: (b) beats (a) at every R; H3: (c) beats (b) at R=1e4 (soft averaging is stronger than hard votes) but needs 1e4 columns; H4: at sigma 0.1 all decoders are near-perfect at R=1e4.
Reported even if wrong."""
import numpy as np, itertools, math
rng=np.random.default_rng(3)
P=[2,3,5,7,11,13,17,19,23,29,31,37,41,43]
def needed(R):
    k=1
    while math.prod(P[:k])<R: k+=1
    return k
def crt(res,mods):
    M=math.prod(mods); x=0
    for r,m in zip(res,mods): Mi=M//m; x+=r*Mi*pow(Mi,-1,m)
    return x%M
def run(R,sig,trials,redundant=3,joint=False):
    k=needed(R); mods=P[:k+redundant]; K=len(mods); res_a=res_b=res_c=0
    s=np.array([int(x) for x in rng.integers(0,R,trials)],dtype=object)
    eps=rng.normal(0,sig,(trials,K)); sh=np.rint(eps*np.array(mods)[None,:]/(2*np.pi)).astype(int)
    combos=list(itertools.combinations(range(K),k))
    for t in range(trials):
        r=[(int(s[t])+sh[t,j])%mods[j] for j in range(K)]
        xa=crt(r[:k],mods[:k]); res_a+= (xa%math.prod(mods[:k])==s[t]) and xa<R
        best=-1;bx=None
        for c in combos:
            ms=[mods[j] for j in c]; x=crt([r[j] for j in c],ms)
            if x>=R: continue
            sc=sum(1 for j in range(K) if x%mods[j]==r[j])
            if sc>best: best=sc;bx=x
        res_b+= (bx==s[t])
    out=[res_a/trials,res_b/trials]
    if joint:
        n=np.arange(R); Ts=np.array(mods,float); W=2*np.pi*n[:,None]/Ts[None,:]; ok=0
        for a in range(0,trials,100):
            idx=np.arange(a,min(a+100,trials)); phi=2*np.pi*np.array([int(s[i]) for i in idx])[:,None]/Ts[None,:]+eps[idx]
            sc=np.cos(W[None]-phi[:,None,:]).sum(2); ok+=np.sum(sc.argmax(1)==np.array([int(s[i]) for i in idx]))
        out.append(ok/trials)
    return k,mods,out
for R in (10**4,10**6,10**9):
    k,mods,_=run(R,0.1,5)
    print(f'\nR={R:.0e}: needed {k} clocks {mods[:k]}, +3 redundant {mods[k:]}')
    print('  sigma   (a) hard needed   (b) hard + 3 redundant'+('   (c) joint soft' if R==10**4 else ''))
    for sg in (0.05,0.1,0.2,0.3):
        _,_,o=run(R,sg,400,joint=(R==10**4))
        print(f'  {sg:5.2f}   {o[0]:10.1%}        {o[1]:10.1%}'+(f'          {o[2]:6.1%}' if len(o)>2 else ''))
