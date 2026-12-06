"""Two extra starting points, built from the SAME random matrix as condition R.
P: rotate the shared-structure embedding (C) as close to R's random vectors as possible (orthogonal Procrustes).
M: take R's random matrix and nudge it by gradient descent until its pair-to-pair cosines match the consensus table,
   stopping once the shape match is close to what a rank-64 embedding can reach at all."""
import numpy as np, jax, jax.numpy as jnp
d = np.load('data.npz'); D = 64
R = d['init_R'][1:].astype(np.float64); C = d['init_C'][1:].astype(np.float64)

# ---- consensus target table (same recipe as prep.py) ----
def load(p):
    W, X = [], []
    with open(p, encoding='utf8') as f:
        next(f)
        for l in f:
            q = l.rstrip().split(" "); W.append(q[0]); X.append(np.asarray(q[1:], dtype=np.float32))
    return {w: i for i, w in enumerate(W)}, np.vstack(X)
gi, gv = load('glove100.txt'); fi, fv = load('ft300.txt')
vocab = list(d['vocab'])[1:]
def unit_c(X):
    X = X - X.mean(0); return X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-9)
Ug = unit_c(np.stack([gv[gi[w]] for w in vocab]).astype(np.float64))
Uf = unit_c(np.stack([fv[fi[w]] for w in vocab]).astype(np.float64))
S = 0.5 * (Ug @ Ug.T + Uf @ Uf.T)

rng = np.random.default_rng(5); n = len(R)
I = rng.integers(0, n, 400000); J = rng.integers(0, n, 400000); k = I != J; I, J = I[k], J[k]
def pair_cos(X):
    X = X - X.mean(0); X = X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-9); return (X[I] * X[J]).sum(1)
tgt = S[I, J]
corr = lambda X: np.corrcoef(pair_cos(X), tgt)[0, 1]
ceiling = corr(C)
print("shape match with target: random R %.3f | shared-structure C (ceiling for 64-d) %.3f" % (corr(R), ceiling))

# ---- P: Procrustes rotation of C onto R ----
U, _, Vt = np.linalg.svd(C.T @ R); Q = U @ Vt
Pm = C @ Q
print("P: shape match %.3f, distance moved from random (relative) %.2f" % (corr(Pm), np.linalg.norm(Pm - R) / np.linalg.norm(R)))

# ---- M: nudge the random matrix ----
St = jnp.asarray(S, dtype=jnp.float32)
def loss(X):
    X = X - X.mean(0); X = X / (jnp.linalg.norm(X, axis=1, keepdims=True) + 1e-9)
    return jnp.mean((X @ X.T - St) ** 2)
gl = jax.jit(jax.value_and_grad(loss))
X = jnp.asarray(R, dtype=jnp.float32); m = jnp.zeros_like(X); v = jnp.zeros_like(X)
best = None
for it in range(1, 1201):
    l, g = gl(X)
    m = 0.9 * m + 0.1 * g; v = 0.999 * v + 0.001 * g * g
    X = X - 0.003 * (m / (1 - 0.9 ** it)) / (jnp.sqrt(v / (1 - 0.999 ** it)) + 1e-8)
    if it % 100 == 0:
        c = corr(np.asarray(X, dtype=np.float64)); mv = float(jnp.linalg.norm(X - R) / np.linalg.norm(R))
        print(f"  iter {it:4d}  loss {float(l):.5f}  shape match {c:.3f}  moved {mv:.2f}")
        if best is None and c >= 0.95 * ceiling: best = (it, np.asarray(X, dtype=np.float64), c, mv)
        if best is not None and it >= best[0]: pass
        if best is not None: break
it, Mm, c, mv = best
print(f"M chosen at iter {it}: shape match {c:.3f} ({100*c/ceiling:.0f}% of ceiling), moved {mv:.2f} of random norm")

# ---- same global scale and <unk> row as the other conditions ----
rms = 0.1
unk = d['init_R'][:1]
def pack(M): return np.vstack([unk, M / np.sqrt((M ** 2).mean()) * rms]).astype(np.float32)
np.savez('data2.npz', **{k_: d[k_] for k_ in d.files}, init_P=pack(Pm), init_M=pack(Mm))
