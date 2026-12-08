"""Two-layer chain with the switch-add tree (Steve 2026-12-08): x (16 ints in [-7,7]) -> L1 (16x16 fixed signed weights in [-3,3]) -> detector array best-match + ReLU/requantize wiring -> 16 activations in 0..7 -> L2 (16x16) -> detector readout -> y2.
Each layer = BG matvec (snapped switch-add tree, per-snap phase noise sigma) + BH detector array. Clock set D [5,7,8,9,11]. Hidden: h = min(7, max(y1,0)//48). Ties in the detector: first winner (arbitrary). One hidden value feeds all 16 outputs, so a wrong hidden activation spreads.
Pre-registered: H1 noise-free exact end to end. H2 per-hidden-unit exact (after the requantize) >= 99% at sigma 0.08 and 94% +-3 at sigma 0.12. H3 final outputs: element-wise exact >= 97% at sigma 0.08; between 40% and 60% at sigma 0.12; whole-vector exact (all 16 outputs) 18% +-8 at sigma 0.12. H4 element-wise final correct at 0.12 is about half the single-layer rate (ratio 0.5 +-0.15). Reported even if wrong. 1500 trials, 16 hidden + 16 outputs each."""
import numpy as np, math
rng=np.random.default_rng(71)
from math import erfc, sqrt
Q=lambda z:0.5*erfc(z/sqrt(2)); perr=lambda m,s: 0.0 if s==0 else 2*Q((np.pi/m)/s)
def row_residues(w,x,ms,sig):
    out=[]
    for m in ms:
        s=(w*x)%m; e=perr(m,sig)
        while s.shape[1]>1:
            n=s.shape[1]//2*2; a=(s[:,0:n:2]+s[:,1:n:2])%m
            if e>0: a=(a+(rng.random(a.shape)<e)*rng.choice([-1,1],a.shape))%m
            s=np.concatenate([a,s[:,n:]],axis=1) if s.shape[1]%2 else a
        out.append(s[:,0])
    return out
def detect(res,ms,half):
    cand=np.arange(-half,half+1); R=len(res[0]); score=np.zeros((R,len(cand)),np.int8)
    for m,r in zip(ms,res): score+=(r[:,None]==(cand[None,:]%m))
    return cand[score.argmax(1)]
D=[5,7,8,9,11]; d=16; half=336; step=half//7
f=lambda y: np.minimum(7,np.maximum(y,0)//step)
def layer(W,X,sig):
    T=X.shape[0]; n=W.shape[0]
    w=np.tile(W,(T,1)); x=np.repeat(X,n,axis=0)
    res=row_residues(w,x,D,sig); y=detect(res,D,half).reshape(T,n); return y
def run(sig,T):
    W1=rng.integers(-3,4,(d,d)); W2=rng.integers(-3,4,(d,d))
    X=rng.integers(-7,8,(T,d))
    y1i=X@W1.T; h_i=f(y1i); y2i=h_i@W2.T                      # ideal integer pipeline
    y1=layer(W1,X,sig); h=f(y1); y2=layer(W2,h,sig)
    h_ok=(h==h_i).mean()*100; y1_ok=(y1==y1i).mean()*100
    # single-layer-2 reference: feed the IDEAL hidden through the noisy layer
    y2s=layer(W2,h_i,sig); single=(y2s==y2i).mean()*100
    el=(y2==y2i).mean()*100; vec=(y2==y2i).all(1).mean()*100
    rms=np.sqrt(((y2-y2i)**2).mean())/y2i.std()
    return y1_ok,h_ok,single,el,vec,rms
print('noise-free:',[round(v,1) for v in run(0.0,500)])
print('\n sigma   L1 exact  hidden(after f)  L2 alone  final element  whole vector  rel RMS err')
for sig in (0.05,0.08,0.10,0.12):
    r=run(sig,1500); print(f'  {sig:4.2f}    {r[0]:5.1f}      {r[1]:5.1f}          {r[2]:5.1f}      {r[3]:5.1f}         {r[4]:5.1f}        {r[5]:.2f}')
print('\ndepth per layer: 4 snapped add levels + 2 detector steps; two layers = 12')
