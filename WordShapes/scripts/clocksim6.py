"""Analog coarse-magnitude readout (Steve 2026-12-08): tee each clock's output into a crossbar row that builds the number from the residues.
Chinese remainder in fractional form: x/M = frac( sum_i u_i ), u_i = (y_i * r_i mod m_i)/m_i, y_i = (M/m_i)^-1 mod m_i, M = product of the moduli.
Hardware reading: each clock's residue (one-hot, after its snap) drives a fixed lookup row giving u_i in [0,1) (a crossbar), the rows are summed (currents add), and the sum's fractional part is taken (sawtooth, or an ADC that drops integer bits).
Analog error: each u_i carries absolute noise sigma_u (fraction of full scale, covers weight tolerance, summing noise and ADC). Coarse estimate xt = M * frac(sum u_i).
Exact recovery: the small moduli (product L) give the exact residue of x mod L; take the integer nearest xt that is congruent to that residue mod L. Succeeds if |xt - x| < L/2.
M = 2*3*5*7*11*13*17*19*23*29 = 6,469,693,230 (answers up to 6.5 billion). Residues assumed correct (clock decoding errors were studied in clocksim4).
Pre-registered: success >= 99% needs about M*sigma_u*sqrt(10)*3 < L/2, i.e. sigma_u < L/(6*sqrt(10)*M).
 L = 30,030 (6 small moduli): sigma_u < 2e-7; L = 9,699,690 (8): < 8e-5; L = 223,092,870 (9 moduli, 2..23): < 1.8e-3.
Predicted table: 99% at the thresholds above and collapse about 10x beyond them. Reported even if wrong."""
import numpy as np, math
rng=np.random.default_rng(7)
mods=[2,3,5,7,11,13,17,19,23,29]; M=math.prod(mods); y=[pow(M//m,-1,m) for m in mods]
def trial(L_mods,sig,n=4000):
    L=math.prod(L_mods); ok=0; err=[]
    x=rng.integers(0,M,n,dtype=np.int64)
    S=np.zeros(n)
    for m,yy in zip(mods,y):
        r=x%m; u=((yy*r)%m)/m; S+=u+rng.normal(0,sig,n)
    xt=M*(S-np.floor(S))
    rl=x%L   # exact residue mod L from the small-modulus clocks
    nn=rl+L*np.rint((xt-rl)/L); nn=np.mod(nn,M)
    return np.mean(nn==x), np.median(np.abs(((xt-x)+M/2)%M-M/2))
for Lm in (mods[:6],mods[:8],mods[:9]):
    L=math.prod(Lm); print(f'\nL={L:,} (moduli up to {Lm[-1]}), predicted threshold sigma_u ~ {L/(6*math.sqrt(10)*M):.1e}')
    print('  sigma_u    exact answer    median coarse error (in counts)   as fraction of M')
    for sg in (1e-7,1e-6,1e-5,1e-4,1e-3,1e-2):
        a,e=trial(Lm,sg); print(f'  {sg:7.0e}   {a:10.1%}      {e:14,.0f}                 {e/M:.1e}')
