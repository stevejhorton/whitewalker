"""Split vs merge (Steve 2026-12-08): (1) merge two instances of the same clock bank; (2) split a big number into high and low halves, each handled by its own smaller clock bank.
Same per-clock hard decode + subset-consistency (redundant residue) decoding as clocksim4.py. Answer range about 1e9.
 S1 single bank, R=1e9: 10 needed clocks [2..29] + 3 redundant = 13 clocks.
 S3 single bank, R=1e9 with the same total clock count as the split: 10 needed + 6 redundant = 16 clocks.
 S2 split: number = hi*B + lo with B=31623; each half is a bank for range 2B=63246 (sum of two halves): 7 needed clocks [2..17] + 1 redundant [19] = 8 clocks each, 16 total. Accuracy = both halves right (carry is read from the decoded low half: one comparator, assumed noise-free here).
 S4 merge: two independent copies of S1, phases averaged per clock before the hard decision = phase noise sigma/sqrt(2) on S1's 13 clocks (26 clocks total).
Pre-registered: H1: S2 beats S3 at equal clock count (16) at every sigma >= 0.1. H2: S4 helps S1 but less than S2 helps (merging copies does not extend range or lower the biggest modulus). H3: the gain of S2 comes from its smaller largest modulus (19 vs 61 for S3).
Reported even if wrong."""
import numpy as np, itertools, math
rng=np.random.default_rng(5)
P=[2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59,61,67]
def crt(res,mods):
    M=math.prod(mods); x=0
    for r,m in zip(res,mods): Mi=M//m; x+=r*Mi*pow(Mi,-1,m)
    return x%M
def acc(R,mods,k,sig,trials):
    K=len(mods); combos=list(itertools.combinations(range(K),k)); ok=0; Ms=[math.prod(mods[j] for j in c) for c in combos]
    for t in range(trials):
        s=int(rng.integers(0,R)); sh=np.rint(rng.normal(0,sig,K)*np.array(mods)/(2*np.pi)).astype(int)
        r=[(s+int(sh[j]))%mods[j] for j in range(K)]; best=-1;bx=None
        for c in combos:
            x=crt([r[j] for j in c],[mods[j] for j in c])
            if x>=R: continue
            sc=sum(1 for j in range(K) if x%mods[j]==r[j])
            if sc>best: best=sc;bx=x
        ok+=(bx==s)
    return ok/trials
T=250; B=31623; RH=2*B
print('sigma    S1 single 13   S3 single 16   S2 split 2x8 (=16)   S4 merge 2 copies of S1 (26)')
for sg in (0.05,0.1,0.15,0.2):
    s1=acc(10**9,P[:13],10,sg,T); s3=acc(10**9,P[:16],10,sg,T); h=acc(RH,P[:8],7,sg,T); s4=acc(10**9,P[:13],10,sg/2**.5,T)
    print(f'{sg:5.2f}   {s1:10.1%}   {s3:12.1%}   {h*h:16.1%} (half {h:.1%})   {s4:10.1%}',flush=True)
