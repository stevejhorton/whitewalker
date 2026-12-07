"""Pre-registered: general 'thing' words (thing, something, stuff, object, entity, way, kind, part, one) are hubs: higher mean cosine to
all other words AND more top-10 neighbour appearances than frequency-matched control words (rows within +-25%), in both GloVe and fastText.
Hub = mean uncentered cosine to 8k other words; N10 = how many of those 8k have the word in their top-10."""
import numpy as np
def load(p, n=8001):
    W, X = [], []
    with open(p, encoding='utf8') as f:
        next(f)
        for i, l in enumerate(f):
            if i >= n: break
            q = l.rstrip().split(" "); W.append(q[0]); X.append(np.asarray(q[1:], dtype=np.float32))
    X = np.vstack(X); X /= np.linalg.norm(X, axis=1, keepdims=True) + 1e-9; return W, X
cand = ['thing','things','something','stuff','object','entity','way','kind','part','one','item']
rng = np.random.default_rng(0)
for name, p in [('GloVe','glove100.txt'),('fastText','ft300.txt')]:
    W, X = load(p); idx = {w:i for i,w in enumerate(W)}
    sims = X @ X.T; np.fill_diagonal(sims, -1)
    mean = (sims.sum(1) + 1) / (len(W) - 1)
    top = np.argpartition(-sims, 10, axis=1)[:, :10]; n10 = np.bincount(top.ravel(), minlength=len(W))
    print(name)
    for c in cand:
        if c not in idx: continue
        i = idx[c]; lo, hi = int(i*0.75), min(int(i*1.25)+1, len(W))
        pool = [j for j in range(max(lo,50), hi) if j != i and W[j].isalpha()]
        ctrl = rng.choice(pool, min(60,len(pool)), replace=False)
        pm = (mean[ctrl] < mean[i]).mean(); pn = (n10[ctrl] < n10[i]).mean()
        print(f'  {c:10s} row {i:5d}  meancos {mean[i]:.3f} (ctrl {mean[ctrl].mean():.3f}, beats {pm:.0%})  N10 {n10[i]:4d} (ctrl {n10[ctrl].mean():.0f}, beats {pn:.0%})')
