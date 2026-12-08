"""Steve's 'f(x) machine' idea: read each token's default successor off a RANDOM network (argmax of its output for input token a), assign that as 'next after a', change weights only on collisions.
Test on 26 tokens (A-Z), 5,000 random networks of two kinds:
 UNTIED: separate random input embedding, 2-layer MLP, separate random output matrix.   TIED: residual stream, small random layers, output = embedding table (as in our tiny transformer).
Measured: distinct successors out of 26 (collisions = 26 - distinct), fixed points (a->a), longest collision-free chain a->f(a)->f(f(a))..., P(a full 26-chain exists).
Pre-registered (before running): UNTIED behaves like a random function: about 16.5 distinct (n(1-1/e)), longest chain about 6-7, never a 26-chain. TIED is different: argmax returns the input itself for most tokens (copy), i.e. no collisions but the wrong answer for every successor.
Theory for a uniformly random function on 26 points: P(single 26-cycle) = 25!/26^26 ~ 2.5e-12."""
import numpy as np, math
n,d=26,64; rng=np.random.default_rng(0)
gelu=lambda x:0.5*x*(1+np.tanh(0.79788456*(x+0.044715*x**3)))
def untied():
    E=rng.normal(0,1,(n,d)); W1=rng.normal(0,1/np.sqrt(d),(d,4*d)); W2=rng.normal(0,1/np.sqrt(4*d),(4*d,d)); O=rng.normal(0,1/np.sqrt(d),(d,n))
    return np.argmax(gelu(E@W1)@W2@O,1)
def tied():
    E=rng.normal(0,0.1,(n,d)); h=E.copy()
    for _ in range(2):
        W1=rng.normal(0,0.02,(d,4*d)); W2=rng.normal(0,0.02,(4*d,d)); h=h+gelu(h@W1)@W2
    return np.argmax(h@E.T,1)
def stats(f):
    distinct=len(set(f)); fixed=int(np.sum(f==np.arange(n)))
    best=0
    for s in range(n):
        seen=[s]; x=s
        while f[x] not in seen: x=f[x]; seen.append(x)
        best=max(best,len(seen))
    return distinct,fixed,best
for name,gen in (('UNTIED',untied),('TIED',tied)):
    R=np.array([stats(gen()) for _ in range(5000)])
    print(f'{name}: distinct successors {R[:,0].mean():.1f}/26 (random function: {n*(1-1/math.e):.1f}) | fixed points {R[:,1].mean():.1f}/26 (random function: 1.0) | longest chain {R[:,2].mean():.1f} (max {R[:,2].max()}) | 26-chain found in {(R[:,2]==26).sum()} of 5000')
print('P(random function is one 26-chain/cycle) = %.1e -> expected random networks to search: %.1e'%(math.factorial(25)/26**26,26**26/math.factorial(25)))
