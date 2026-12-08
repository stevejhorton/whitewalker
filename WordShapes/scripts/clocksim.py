"""Noise simulation of a clock-based adder readout (Steve 2026-12-08): can extra clocks on more rows fix the thin margin of the paper's periods [2,5,10,100]?
Model: sum s in 0..99. Each clock T holds its hand at angle phi_T = 2*pi*s/T + eps_T, eps ~ N(0, sigma^2) radians, independent per clock (phase noise on the signal).
Readout: score(n) = sum_T cos(2*pi*n/T - phi_T) for every candidate n (one crossbar column per n, weights cos/sin(2*pi*n/T)); answer = argmax. Optional extra additive noise on each column score.
Clock sets: A = paper [2,5,10,100]; B = A + [3,7,11,13]; C = [2,3,5,7,11,13] (no slow clock); D = [3,7,11,13,17,19,23,29]; E = [2,5,10] only (no slow clock, too few to be unique).
Pre-registered:
 H1: at the sigma where A makes errors > 10%, B and C make fewer errors than A.
 H2: C (six fast coprime clocks, no slow one) beats A at every sigma.
 H3: more clocks help with diminishing returns: D vs C improvement smaller than C vs A.
 H4: error under column-score noise follows the same order as under phase noise.
Reported even if wrong."""
import numpy as np
rng=np.random.default_rng(0); N=100; n=np.arange(N)
sets={'A paper [2,5,10,100]':[2,5,10,100],'B A+[3,7,11,13]':[2,5,10,100,3,7,11,13],'C [2,3,5,7,11,13]':[2,3,5,7,11,13],'D [3,7,11,13,17,19,23,29]':[3,7,11,13,17,19,23,29],'E [2,5,10]':[2,5,10]}
def err(Ts,sig,ssig=0.0,trials=4000):
    Ts=np.array(Ts,float); s=rng.integers(0,N,trials)
    phi=2*np.pi*s[:,None]/Ts[None,:]+rng.normal(0,sig,(trials,len(Ts)))
    W=2*np.pi*n[:,None]/Ts[None,:]                       # N x K candidate angles
    sc=np.cos(W[None,:,:]-phi[:,None,:]).sum(2)          # trials x N
    if ssig: sc=sc+rng.normal(0,ssig,sc.shape)
    return np.mean(sc.argmax(1)!=s)
print('noiseless margin (best wrong score vs 4.0 style) per set, as fraction of max score:')
for k,Ts in sets.items():
    s=np.sum([np.cos(2*np.pi*n/T) for T in Ts],axis=0); o=np.sort(s)[::-1]; print(f'  {k:28s} clocks {len(Ts):2d} rows(cos+sin pairs x2) {4*len(Ts):2d}  margin {(o[0]-o[1])/len(Ts):.2f}')
print('\nPHASE NOISE: wrong-answer rate by sigma (radians)')
sig=[0.05,0.1,0.2,0.3,0.5,0.8]; print(' '*30+' '.join(f'{x:6.2f}' for x in sig))
for k,Ts in sets.items(): print(f'{k:30s}'+' '.join(f'{err(Ts,x):6.1%}' for x in sig))
print('\nCOLUMN-SCORE NOISE (sigma 0 phase), wrong-answer rate by sigma_score as fraction of clocks K')
ss=[0.1,0.2,0.4,0.6,0.8,1.0]; print(' '*30+' '.join(f'{x:6.2f}' for x in ss))
for k,Ts in sets.items(): print(f'{k:30s}'+' '.join(f'{err(Ts,0.0,x*len(Ts)**0.5):6.1%}' for x in ss))
