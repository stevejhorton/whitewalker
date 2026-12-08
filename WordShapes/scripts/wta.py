"""Per-clock winner-take-all decision (Steve 2026-12-08: does a clock readout need a conventional ADC?). BEHAVIOURAL model, not a circuit simulation.
Each clock with period T holds a hand at phase phi = 2*pi*s/T + eps (eps ~ N(0, 0.05^2) rad, the phase noise level from clocksim4). The crossbar computes T matched-filter scores cos(2*pi*n/T - phi), n = 0..T-1 (unit amplitude, range [-1, 1]).
The decision stage picks the largest score; each score carries independent comparator/WTA noise sigma_c (fraction of the amplitude: offset, thermal noise, mismatch). Output is a one-hot code, no binary conversion.
Find sigma_c* = largest sigma_c with >= 99% correct decisions, and its equivalent resolution b = log2(0.577/sigma_c) bits for a [-1,1] range with quantisation-noise-equivalent sigma.
Pre-registered: sigma_c* falls as a power law in T with exponent -2 (the neighbour score gap is 1-cos(2pi/T) ~ 2pi^2/T^2); fitted exponent within [-2.4, -1.6]. Expect T=2 about 0.3, T=13 about 0.02, T=29 about 0.004. Required bits grow by about 2 bits per doubling of T."""
import numpy as np
rng=np.random.default_rng(13)
Ts=[2,3,5,7,11,13,17,19,23,29]; grid=np.array([0.0005,0.001,0.002,0.004,0.008,0.016,0.03,0.06,0.12,0.25,0.5,1.0]); N=20000
def acc(T,sc,sphi=0.05):
    s=rng.integers(0,T,N); phi=2*np.pi*s/T+rng.normal(0,sphi,N); n=np.arange(T)
    S=np.cos(2*np.pi*n[None,:]/T-phi[:,None])+rng.normal(0,sc,(N,T)); return np.mean(S.argmax(1)==s)
res={}
print(f'{"T":>3s} {"gap 1-cos(2pi/T)":>17s} {"acc at no comparator noise":>27s} {"sigma_c* (99%)":>15s} {"bits":>5s}')
for T in Ts:
    a=np.array([acc(T,x) for x in grid]); a0=acc(T,0.0)
    if a0<0.99: ss=float('nan')
    else:
        i=np.where(a<0.99)[0]; i=i[0] if len(i) else len(grid)-1
        ss=np.exp(np.interp(0.99,[a[i],a[i-1]] if i>0 else [a[i],a[i]],[np.log(grid[i]),np.log(grid[i-1])] if i>0 else [np.log(grid[i])]*2)) if i>0 else grid[0]
    res[T]=ss; b=np.log2(0.577/ss) if ss==ss else float('nan')
    print(f'{T:3d} {1-np.cos(2*np.pi/T):17.4f} {a0:27.1%} {ss:15.4f} {b:5.1f}')
ok=[(T,v) for T,v in res.items() if v==v]
ex=np.polyfit(np.log([t for t,_ in ok]),np.log([v for _,v in ok]),1)[0]; print(f'\nfitted exponent of sigma_c* vs T: {ex:.2f} (predicted -2)')
