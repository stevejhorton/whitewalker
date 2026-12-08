"""Snap-every-k and small-moduli sweep (Steve 2026-12-08: do larger clocks inject more noise; can we use more small clocks and fewer large ones; how rarely can we snap).
Same 16->16->16 chain as chain3/4 (snapped switch-add tree, detector array best-match, ReLU/requantize as wiring), single copy, no vote.
Changes: (1) the 4-level add tree is split into snap groups (g1,g2,..), e.g. (1,1,1,1)=snap every level, (2,2), (3,1), (4,). Inside a group the adds are NOT snapped, so the noise at the group's snap site is the sum of every add node in its subtree: variance (2^g - 1) * sigma_op^2 (a TREE, not a chain; my earlier 'k ops cost sqrt(k)' held only for a serial chain, which I got wrong).
(2) Two noise models. R: sigma_op is phase noise in RADIANS, same for every clock, so the margin pi/m shrinks as m grows (what all earlier rows assumed). S: noise is fixed in STEP units (level spacing), sigma_steps = sigma_op*8/(2*pi) (equal to R at m=8), so every clock has the same 0.5-step margin. Steps = rint(noise in steps).
(3) Tasks. A: weights in [-3,3], x in [-7,7], half-span 336 (as before). B: ternary weights [-1,1], half-span 112, requantize step 16. Moduli sets compared at equal task.
Pre-registered (whole 16-vector exact, 400 trials, +-3 points):
H1 noise-free: every set with lcm >= 2*half+1 is 100%. [3,4,5,7] (lcm 420) on task A is NOT: 82-93% (only positive |dot| > 84 aliases).
H2 R model, k=1, task A, sigma_op 0.12: baseline [5,7,8,9,11] about 48% (BJ); [3,5,7,8] 50-70%; [3,4,5,7,8] at least 5 points above [3,5,7,8].
H3 R model, k=1, sigma_op 0.12: best small set beats baseline by >= 5 points on task A; on task B [3,4,5,7] (max 7, 4 clocks) >= 85% and >= 10 points above baseline.
H4 S model, k=1, sigma_op 0.10 (task A): baseline >= 97%; [3,5,7,8] 70-90% (no redundancy to correct; no margin benefit).
H5 Snap grouping: the tolerable sigma_op (whole-vector 90%) falls by about sqrt(2^g-1): k=2 about 0.58x of k=1 (+-25%), k=4 about 0.26x (+-30%); snap sites per clock 15, 5, 3, 1. So sites x (2^g-1) is about constant (15, 15, 21, 15) and kT/C capacitance does not fall by snapping less.
Reported even if wrong."""
import numpy as np, math, sys, time
rng=np.random.default_rng(83)
d=16
TASK={'A':(3,7),'B':(1,7)}
SETS={'A':{'base':[5,7,8,9,11],'min4':[3,5,7,8],'min4r':[3,4,5,7,8],'s89':[3,5,7,8,9],'n9':[4,5,7,9],'s7':[3,4,5,7]},
      'B':{'base':[5,7,8,9,11],'s7':[3,4,5,7],'min4':[3,5,7,8],'s7r':[3,4,5,7,8]}}
GROUPS={1:(1,1,1,1),2:(2,2),3:(3,1),4:(4,)}
def lcm_list(L):
    l=1
    for m in L: l=l*m//math.gcd(l,m)
    return l
def copy_vals(w,x,D,cand,sig,model,groups):
    R=w.shape[0]; score=np.zeros((R,len(cand)),np.int8)
    for m in D:
        s=(w*x)%m
        for g in groups:
            for _ in range(g): s=(s[:,0::2]+s[:,1::2])%m
            if sig>0:
                nn=sig*math.sqrt(2**g-1)*rng.standard_normal(s.shape)
                st=np.rint(nn*m/(2*np.pi)) if model=='R' else np.rint(nn*8/(2*np.pi))
                s=(s+st.astype(int))%m
        score+=(s[:,0][:,None]==(cand[None,:]%m))
    return cand[score.argmax(1)]
def layer(W,X,D,cand,sig,model,groups):
    T=X.shape[0]; n=W.shape[0]; w=np.tile(W,(T,1)); x=np.repeat(X,n,axis=0)
    return copy_vals(w,x,D,cand,sig,model,groups).reshape(T,n)
def run(task,D,sig,model,groups,T=400):
    wm,xm=TASK[task]; half=d*wm*xm; cand=np.arange(-half,half+1); q=half//7
    f=lambda y: np.minimum(7,np.maximum(y,0)//q)
    W1=rng.integers(-wm,wm+1,(d,d)); W2=rng.integers(-wm,wm+1,(d,d)); X=rng.integers(-xm,xm+1,(T,d))
    y2i=f(X@W1.T)@W2.T
    h=f(layer(W1,X,D,cand,sig,model,groups)); y2=layer(W2,h,D,cand,sig,model,groups)
    return (y2==y2i).mean()*100,(y2==y2i).all(1).mean()*100
if __name__=='__main__':
    t0=time.time()
    print('H1 noise-free (whole-vector %), lcm vs 2*half+1')
    for task in 'AB':
        wm,xm=TASK[task]; need=2*d*wm*xm+1
        for nm,D in SETS[task].items():
            print(f'  task {task} {nm:5s} {str(D):18s} lcm {lcm_list(D):6d} need {need}: {run(task,D,0.0,"R",GROUPS[1],300)[1]:5.1f}')
    print('time',round(time.time()-t0,1)); sys.stdout.flush()
    SIG=(0.03,0.05,0.07,0.09,0.12,0.16)
    for model in ('R','S'):
        for task in 'AB':
            for k in (1,2,3,4):
                print(f'\nmodel {model} task {task} groups {GROUPS[k]}  whole-vector % by sigma_op {SIG}')
                for nm,D in SETS[task].items():
                    r=[run(task,D,s,model,GROUPS[k])[1] for s in SIG]
                    print(f'  {nm:5s} {str(D):16s} '+' '.join(f'{v:5.1f}' for v in r)); sys.stdout.flush()
    print('time',round(time.time()-t0,1))
