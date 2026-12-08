"""Range scaling (Steve 2026-12-08: do sparse clocks, with more of them, make wrong answers less likely as numbers grow?). Answers 0..999, same readout as clocksim.py.
Result, wrong answers at phase noise 0.1/0.2/0.3/0.5 rad: paper-style [2,5,10,100,1000] 0.1/21.6/49.3/78.3 %; six small coprime 0.0/0.3/6.9/38.7 %; eight small coprime 0.0/0.0/0.0/5.5 %; ten small coprime 0.0/0.0/0.0/1.0 %.
Gap between neighbouring hand positions: T=2 180 deg, T=5 72, T=13 27.7, T=100 3.6, T=1000 0.36."""
import numpy as np
rng=np.random.default_rng(2)
def err(Ts,sig,N,trials=1500):
    Ts=np.array(Ts,float); n=np.arange(N); s=rng.integers(0,N,trials)
    phi=2*np.pi*s[:,None]/Ts[None,:]+rng.normal(0,sig,(trials,len(Ts))); W=2*np.pi*n[:,None]/Ts[None,:]; bad=0
    for a in range(0,trials,250):
        sc=np.cos(W[None]-phi[a:a+250,None,:]).sum(2); bad+=np.sum(sc.argmax(1)!=s[a:a+250])
    return bad/trials
sets={'paper-style':[2,5,10,100,1000],'6 coprime':[2,3,5,7,11,13],'8 coprime':[2,3,5,7,11,13,17,19],'10 coprime':[2,3,5,7,11,13,17,19,23,29]}
for k,T in sets.items(): print(f'{k:14s}'+' '.join(f'{err(T,x,1000):6.1%}' for x in (0.1,0.2,0.3,0.5)))
