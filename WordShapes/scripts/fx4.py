"""Steve's independent-pairs version. Fixed random network f (8 numbers in -> 8 out, weights never changed). For each pair draw a NEW random input vector x; token 1 of the pair = x, token 2 = f(x) (the 'expected response').
A=x1, B=f(x1); C=x2, D=f(x2); ... Y=x13, Z=f(x13). Collision = any two of the token values closer than 0.05 (distance in 8-d), including output-vs-later-input.
Pre-registered: with 8 numbers per token there are NO collisions in 26 values (random 8-d points are far apart); collisions appear only with very few numbers per token (1-2).
Also: smoothness - a tiny change in input (0.01) changes the output by a similar tiny amount (output change / input change around 1 or less), so the pairs are NOT independent in the sense that nearby inputs give nearby outputs."""
import numpy as np
np.set_printoptions(precision=3,suppress=True,linewidth=150)
def make(rng,d,gain=2.0,h=32):
    W1=rng.normal(0,gain/np.sqrt(d),(d,h)); b1=rng.normal(0,0.3,h); W2=rng.normal(0,gain/np.sqrt(h),(h,d)); b2=rng.normal(0,0.3,d)
    return lambda x: np.tanh(np.tanh(x@W1+b1)@W2+b2)
rng=np.random.default_rng(11); d=8; f=make(rng,d); L=[chr(65+i) for i in range(26)]
vals=[]; print('token : numbers (first 4 of 8)        |  token : numbers (what the net output)')
for k in range(13):
    x=rng.uniform(-1,1,d); y=f(x); vals+= [x,y]
    print(f'  {L[2*k]}   : {x[:4]}     ->     {L[2*k+1]}   : {y[:4]}')
V=np.array(vals); D=np.linalg.norm(V[:,None]-V[None],axis=2); np.fill_diagonal(D,9)
print(f'\nclosest two of the 26 token values: {D.min():.3f} apart (collision threshold 0.05) -> {"COLLISION" if D.min()<0.05 else "no collisions"}')
print('\nhow many independent pairs before the first collision (median over 500 networks, cap 2000 pairs), by numbers per token:')
for dd in (1,2,3,4,8):
    res=[]
    for s in range(500):
        r=np.random.default_rng(100+s); ff=make(r,dd); P=[]; n=0
        while n<2000:
            x=r.uniform(-1,1,dd); y=ff(x)
            if any(np.linalg.norm(x-p)<0.05 for p in P) or np.linalg.norm(x-y)<0.05 or any(np.linalg.norm(y-p)<0.05 for p in P): break
            P+= [x,y]; n+=1
        res.append(n)
    print(f'  {dd} numbers per token: {int(np.median(res))} pairs')
# smoothness
r=np.random.default_rng(5); rat=[]
for _ in range(2000):
    x=r.uniform(-1,1,8); e=r.normal(0,1,8); e*=0.01/np.linalg.norm(e); rat.append(np.linalg.norm(f(x+e)-f(x))/0.01)
print(f'\nsmoothness: moving an input by 0.01 moves its output by {np.median(rat):.2f} x that (median), 90th percentile {np.percentile(rat,90):.2f} x')
