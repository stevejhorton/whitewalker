"""KCL count-and-fold accumulate: remove the switch-add tree by letting the crossbar sum currents (Steve 2026-12-08, the common-ladder idea: multiply once / pick the weight by wiring, let KCL do the accumulate).
Per clock m and output row: input x_j's one-hot line L is wired to the node through a conductance proportional to t = (w_ij*L) mod m (so a cell is a fixed set of m resistors chosen by wiring; no switch). A node sums a group of g inputs: S = sum_j t_ij (an integer 0..g(m-1), one residue step = 1 unit). Fold: one-hot residue = round(S + noise) mod m, done by a flash of g(m-1)+1 comparators with periodic wiring. Group outputs (d/g snapped residues) are added by the ordinary switch-add tree (noise-free here, to isolate the analog node).
Analog error per node: readout noise N(0, sc^2) in step units, plus static per-cell conductance mismatch eps ~ N(0, delta^2): S = sum (1+eps) t.
Decode: CRT range check (as BG). Set D = [5,7,8,9,11], d=64, 2000 trials (+-1.5 points).
Pre-registered: H1 with sc = delta = 0 exact. H2 tolerable readout noise for >=98% first-try correct is about 0.14 steps (+-0.03) for every group size g, so in fraction of full scale g(m-1) it shrinks with g: >= 0.5% FS at g=2 and <= 0.1% FS at g=16 (m=11 full scale). H3 tolerable mismatch delta (readout noise 0) is about 1.2% at g=4 (+-0.5%) and falls as g grows (<= 0.7% at g=16). H4 part counts per output row (d=64, set D): comparators about 2.3k for any g, switches 5.1k at g=4, 2.4k at g=8, 0 at g=64, vs 21.4k switches for the all-switch tree. Reported even if wrong."""
import numpy as np, math
rng=np.random.default_rng(67)
exec(open('matvec.py').read().split("sets={")[0].split("rng=")[0])   # imports only
import numpy as np, math
def crt_c(rs,ms):
    M=math.prod(ms); x=np.zeros_like(rs[0],dtype=object)
    for r,m in zip(rs,ms): Mi=M//m; x=x+r.astype(object)*(Mi*pow(Mi,-1,m))
    x=x%M; return np.where(x>M//2,x-M,x).astype(np.int64)
def run(ms,d,g,sc,delta,T):
    half=21*d; w=rng.integers(-3,4,(T,d)); x=rng.integers(-7,8,(T,d)); y=(w*x).sum(1); res=[]
    for m in ms:
        t=(w*x)%m                                     # (T,d) product residues (the wiring picks these)
        eps=rng.normal(0,delta,t.shape) if delta>0 else 0
        tt=(t*(1+eps)).reshape(T,d//g,g).sum(2)         # node sums
        if sc>0: tt=tt+rng.normal(0,sc,tt.shape)
        r=np.rint(tt).astype(np.int64)%m               # fold to one-hot residue
        res.append(r.sum(1)%m)                         # ordinary exact add of the group residues
    v=crt_c(res,ms); return (v==y).mean()*100
D=[5,7,8,9,11]; d=64; T=2000
print('H1 exact:',run(D,d,4,0,0,1000))
print('\nfirst-try correct % vs readout noise sc (steps), set D, d=64')
print('  g     sc: 0.05  0.10  0.15  0.20  0.30    full scale (steps, m=11)')
for g in (2,4,8,16,64):
    print(f'  {g:3d}      '+'  '.join(f'{run(D,d,g,sc,0,T):5.1f}' for sc in (0.05,0.10,0.15,0.20,0.30))+f'    {g*10}')
print('\nfirst-try correct % vs static cell mismatch delta (readout noise 0)')
print('  g   delta: 0.3%  1%    2%    4%')
for g in (2,4,8,16,64):
    print(f'  {g:3d}         '+'  '.join(f'{run(D,d,g,0,dl,T):5.1f}' for dl in (0.003,0.01,0.02,0.04)))
sw_tree=63*sum(m*m for m in D); sm=sum(m*m for m in D); K=sum(m-1 for m in D)
print(f'\nparts per output row (d=64, set D); all-switch tree = {sw_tree} switches')
for g in (2,4,8,16,64):
    nodes=d//g; comp=nodes*(g*K+len(D)); sw=(nodes-1)*sm; res=d*sum(D)
    print(f'  g={g:3d}: comparators {comp}, switches {sw}, cell resistors {res}')
