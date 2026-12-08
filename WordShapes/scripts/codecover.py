"""Row BN: how often does best-match readout (detector array) correct ONE wrong clock (+-1 residue)?
For a clock set D and half-span H, for every value v in -H..H, every clock c and error +-1: the detector scores = number of agreeing clocks; strict = true value is the unique maximum; lowest-index = true value wins with the sim's tie-break (argmax, lowest value first). Also weighted by the actual dot-product spread (Gaussian, std 34.6 for task A, 11.5 for ternary task B: 16 inputs, w uniform, x uniform -7..7).
Guarantee (stated before running): if the lcm of every 3 moduli exceeds the span width-1 (2H), no other value can agree with v on 3 clocks, the true value scores K-1 and every other candidate at most K-2: unique single-error correction. Pre-registered: task B (2H=224) with [5,7,8,9,11] (smallest triple lcm 280) is 100%; task A (2H=672) is not, 45-60% strict over the span and clock 9 is the worst."""
import numpy as np, math, itertools
def cover(D,H,std=None):
    vals=np.arange(-H,H+1); R=np.stack([vals%m for m in D],1); N=len(vals)
    w=np.ones(N) if std is None else np.exp(-vals**2/(2*std**2)); w=w/w.sum()
    strict=low=0.0; per={m:[0.0,0.0] for m in D}; tot=0.0
    for i in range(N):
        for ci,m in enumerate(D):
            for dl in (1,-1):
                r=R[i].copy(); r[ci]=(r[ci]+dl)%m
                sc=(R==r).sum(1); b=sc.max(); win=np.where(sc==b)[0]
                s=(len(win)==1 and win[0]==i); l=(win[0]==i)
                strict+=w[i]*s; low+=w[i]*l; per[m][0]+=w[i]*s; per[m][1]+=w[i]
    n=2*len(D)  # error cases per value, weights sum to 1 per case
    return 100*strict/(2*len(D)),100*low/(2*len(D)),{m:round(100*a/b,1) for m,(a,b) in per.items()}
tri=lambda D,H:min(math.lcm(*t) for t in itertools.combinations(D,3))
for name,D,H,std in [('A base',[5,7,8,9,11],336,34.6),('B base (ternary)',[5,7,8,9,11],112,11.5),('A [3,5,7,8]',[3,5,7,8],336,34.6),('B [3,4,5,7]',[3,4,5,7],112,11.5),('B [3,4,5,7,8]',[3,4,5,7,8],112,11.5),('A [3,5,7,8,9]',[3,5,7,8,9],336,34.6)]:
    a=cover(D,H); b=cover(D,H,std)
    print(f'{name:18s} {str(D):16s} 2H={2*H} smallest triple lcm {tri(D,H):5d}  full span strict {a[0]:5.1f} lowest-idx {a[1]:5.1f} | weighted strict {b[0]:5.1f} lowest-idx {b[1]:5.1f}  per clock(strict,full) {a[2]}')
