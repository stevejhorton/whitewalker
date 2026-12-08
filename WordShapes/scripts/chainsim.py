"""Chained operations on clock hands, with and without snapping (Steve 2026-12-08). BEHAVIOURAL model, not a circuit simulation.
Six clocks T = 2,3,5,7,11,13 (range 30,030). State of each clock = a hand phase. Per operation the phase picks up independent noise sigma_op = 0.02 rad (about 1.1 degrees: phase shifter / multiplier error).
Ops: add a constant a: phi += 2*pi*a/T + noise. Multiply by a small integer constant c: phi = c*phi + noise (angle multiplication also multiplies the accumulated noise by c).
Decision (WTA over the T matched-filter scores with comparator noise sigma_c = 0.01 of amplitude) gives the one-hot residue; snapping = decide, then reset the hand to the exact position of the decided residue (one-hot lookup rows apply constants exactly).
Policies: P no snapping until the final decode; S1 snap after every operation; S10 snap every 10 operations.
Chains: ADD only (x <- x + a); AFFINE (alternate x <- c*x, c random in {2,3}, then x <- x + a).
Metric: fraction of trials where all six residues are correct at the end (2000 trials).
Pre-registered: H1: P (adds only) falls below 50% all-clocks-correct between n=50 and n=150; H2: S1 stays >= 95% to n=200 (adds); H3: AFFINE: P fails (< 50%) within 8 steps, S1 stays >= 90% to 50 steps.
Reported even if wrong."""
import numpy as np
rng=np.random.default_rng(21); Ts=[2,3,5,7,11,13]; NT=2000; SOP=0.02; SC=0.01
def wta(phi,T):
    n=np.arange(T); S=np.cos(2*np.pi*n[None,:]/T-phi[:,None])+rng.normal(0,SC,(phi.shape[0],T)); return S.argmax(1)
def run(chain,policy,checkpoints):
    nmax=max(checkpoints); r=np.zeros((NT,len(Ts)),int); phi=np.zeros((NT,len(Ts)))
    out={}
    for step in range(1,nmax+1):
        if chain=='ADD' or step%2==0:
            a=rng.integers(0,30030,NT)
            for k,T in enumerate(Ts): r[:,k]=(r[:,k]+a)%T; phi[:,k]+=2*np.pi*(a%T)/T+rng.normal(0,SOP,NT)
        else:
            c=rng.choice([2,3],NT)
            for k,T in enumerate(Ts): r[:,k]=(r[:,k]*c)%T; phi[:,k]=c*phi[:,k]+rng.normal(0,SOP,NT)
        # r tracks the TRUE residue; the hand is snapped to the decided residue, which may differ from truth after an error
        if policy.startswith('S') and step%int(policy[1:])==0:
            for k,T in enumerate(Ts): phi[:,k]=2*np.pi*wta(phi[:,k],T)/T
        if step in checkpoints:
            ok=np.ones(NT,bool)
            for k,T in enumerate(Ts): ok&=(wta(phi[:,k],T)==r[:,k])
            out[step]=ok.mean()
    return out
for chain,cps in (('ADD',[1,5,10,20,50,100,150,200]),('AFFINE',[2,4,6,8,10,20,50])):
    print(f'\n{chain} chain: fraction of trials with all six residues correct after n operations')
    print('  n      '+'  '.join(f'{p:>6s}' for p in ('P','S1','S10')))
    res={p:run(chain,p,set(cps)) for p in ('P','S1','S10')}
    for n in cps: print(f'  {n:<5d} '+'  '.join(f'{res[p].get(n,float("nan")):6.1%}' for p in ('P','S1','S10')))
