import numpy as np
D=np.array([5,7,8,9,11]);rng=np.random.default_rng(1)
def run(n,sig,T=6000):
    H=7*n;vals=np.arange(-H,H+1)
    hard=soft=0
    L=int(np.log2(n))
    for _ in range(T):
        x=rng.integers(-7,8,n);w=rng.integers(-1,2,n);y=int((x*w).sum())
        res_h=[];ph=[]
        for m in D:
            a=(w*x)%m
            for l in range(L):
                a=(a[0::2]+a[1::2])%m
                noise=sig*rng.standard_normal(len(a))
                if l<L-1 or True:
                    pass
                step=np.rint(noise*m/(2*np.pi)).astype(int)
                if l<L-1:
                    a=(a+step)%m
                else:
                    last_h=(a+step)%m          # hard: snap last
                    last_phase=2*np.pi*a/m+noise  # soft: keep analog phase
            res_h.append(int(last_h[0]));ph.append(float(last_phase[0]))
        # hard detector: score = lanes agreeing, first max (lowest value) wins
        sc=sum((vals%m==r).astype(int) for m,r in zip(D,res_h))
        hard+= vals[np.argmax(sc)]==y
        s2=sum(np.cos(p-2*np.pi*vals/m) for m,p in zip(D,ph))
        soft+= vals[np.argmax(s2)]==y
    return hard/T,soft/T
for sig in (0.10,0.12,0.14,0.16,0.18):
    print(sig,run(16,sig))
