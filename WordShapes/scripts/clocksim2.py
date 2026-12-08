"""Half-integer and irrational clock steps (Steve 2026-12-08: 'are there half mods?'). Same readout as clocksim.py, step per count given in turns (alpha = 1/T).
Sets: integers [2,3,5,7,11,13]; half periods [1.5,2.5,3.5,5.5,6.5,10.5] (equal to mod 3,5,7,11,13,21 relabelled); golden steps frac(k*phi), k=1..6 (harmonics of ONE frequency, a bad choice); sqrt of primes frac(sqrt p); six equal steps (control).
Result at phase noise 0.2 rad: ints 0.0%, halves 0.0%, sqrt primes 0.0%, golden harmonics 17.5%, equal steps 93.6%."""
import numpy as np
rng=np.random.default_rng(1); N=100; n=np.arange(N)
def err(alpha,sig,trials=4000):
    alpha=np.array(alpha,float); s=rng.integers(0,N,trials)
    phi=2*np.pi*alpha[None,:]*s[:,None]+rng.normal(0,sig,(trials,len(alpha))); W=2*np.pi*alpha[None,:]*n[:,None]
    return np.mean(np.cos(W[None]-phi[:,None,:]).sum(2).argmax(1)!=s)
g=(1+5**.5)/2
sets={'ints':[1/T for T in (2,3,5,7,11,13)],'halves':[1/T for T in (1.5,2.5,3.5,5.5,6.5,10.5)],'golden k*phi':[(k*g)%1 for k in range(1,7)],'sqrt primes':[(p**.5)%1 for p in (2,3,5,7,11,13)],'equal steps':[1/7]*6}
for k,a in sets.items(): print(f'{k:14s}'+' '.join(f'{err(a,x):6.1%}' for x in (0.1,0.2,0.3,0.5,0.8)))
