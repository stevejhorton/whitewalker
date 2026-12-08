"""Numeric version of Steve's f(x) machine. NO argmax, no letters.
f = fixed random network, 8 numbers in -> 8 numbers out (one hidden layer of 32, tanh, weights random and NEVER changed).
Token A gets a random starting vector v0. Token B's value is whatever f(v0) outputs, token C's value is f(that), and so on for 26 tokens.
By construction f maps each token's value exactly onto the next token's value, with zero training.
Questions: (1) do the 26 values stay distinct (a 'collision' = two tokens whose vectors are nearly identical, cosine > 0.99 or distance < 0.05), or does the chain settle into a fixed point / short cycle?
(2) how often, over 2,000 random networks, do all 26 stay distinct, and how does that depend on the weight scale (gain)?
Pre-registered: gain 0.5 mostly collapses (fixed point), gain 1.0 sometimes, gain 3.0 (chaotic) mostly stays distinct."""
import numpy as np
d,h=8,32
def make(rng,gain):
    W1=rng.normal(0,gain/np.sqrt(d),(d,h)); b1=rng.normal(0,0.3,h); W2=rng.normal(0,gain/np.sqrt(h),(h,d)); b2=rng.normal(0,0.3,d)
    return lambda x: np.tanh(np.tanh(x@W1+b1)@W2+b2)
def orbit(f,v0,n=26):
    V=[v0]
    for _ in range(n-1): V.append(f(V[-1]))
    return np.array(V)
def distinct(V,tol=0.05):
    D=np.linalg.norm(V[:,None]-V[None],axis=2); np.fill_diagonal(D,9); return D.min()>=tol, D.min()
rng=np.random.default_rng(7); f=make(rng,2.0); v0=rng.uniform(-1,1,d); V=orbit(f,v0); ok,mn=distinct(V)
np.set_printoptions(precision=3,suppress=True,linewidth=140)
print('token | input numbers (first 4 of 8)        | output numbers (first 4 of 8) = next token\'s input')
for i in range(8):
    print(f'  {i:2d}  | {V[i][:4]}  ->  {f(V[i])[:4]}')
print('  ...')
print(f' 25  | {V[25][:4]}')
print(f'smallest distance between any two of the 26 token vectors: {mn:.3f}  ({"all distinct" if ok else "COLLISION"})')
print('\nover 2,000 random networks: share with all 26 values distinct (min distance >= 0.05)')
for gain in (0.5,1.0,2.0,3.0):
    r=np.random.default_rng(1); c=0; fp=0
    for _ in range(2000):
        f=make(r,gain); V=orbit(f,r.uniform(-1,1,d)); ok,_=distinct(V); c+=ok; fp+=np.linalg.norm(V[-1]-V[-2])<1e-3
    print(f'  gain {gain}: {c/2000:.0%} distinct | {fp/2000:.0%} settle onto a fixed point')
