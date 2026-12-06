import numpy as np, json, re, sys
from scipy.linalg import logm, expm

rng = np.random.default_rng(0)

def load(path):
    words, vecs = [], []
    with open(path, encoding="utf8") as f:
        next(f)
        for line in f:
            p = line.rstrip().split(" ")
            words.append(p[0]); vecs.append(np.asarray(p[1:], dtype=np.float32))
    return words, np.vstack(vecs)

gw, gv = load("glove100.txt")
fw, fv = load("ft300.txt")
gi = {w: i for i, w in enumerate(gw)}
fi = {w: i for i, w in enumerate(fw)}
ok = re.compile(r"^[a-z]{3,}$")
common = [w for w in gw if ok.match(w) and w in fi]          # GloVe order ~ frequency
print("common vocab:", len(common))
A_all = gv[[gi[w] for w in common]].astype(np.float64)       # GloVe, 100-d
B_all = fv[[fi[w] for w in common]].astype(np.float64)       # fastText, 300-d
print("dims:", A_all.shape[1], B_all.shape[1])

def prep(X, k, fit_idx):
    """center, PCA to k dims (fit on fit_idx), unit-normalize rows"""
    mu = X[fit_idx].mean(0)
    Xc = X - mu
    U, S, Vt = np.linalg.svd(Xc[fit_idx], full_matrices=False)
    Z = Xc @ Vt[:k].T
    Z /= np.linalg.norm(Z, axis=1, keepdims=True) + 1e-12
    return Z

def procrustes(A, B, proper=False):
    U, S, Vt = np.linalg.svd(A.T @ B)
    if proper and np.linalg.det(U @ Vt) < 0:
        U[:, -1] *= -1
    return U @ Vt

def retrieval(Ar, B, ks=(1, 10)):
    S = Ar @ B.T
    ranks = (S > np.diag(S)[:, None]).sum(1)   # 0 = correct word is top-1
    return {f"P@{k}": float((ranks < k).mean()) for k in ks}, float(np.diag(S).mean())

N = len(common)
n_fit, n_test = 5000, 2000
fit_idx = np.arange(0, n_fit)
test_idx = np.arange(n_fit, n_fit + n_test)               # held-out words, never used to fit

results = {}
for k in (3, 10, 25, 50, 100):
    A = prep(A_all, k, fit_idx); B = prep(B_all, k, fit_idx)
    R = procrustes(A[fit_idx], B[fit_idx])
    r, cs = retrieval(A[test_idx] @ R, B[test_idx])
    # controls: no rotation (arbitrary axes) and rotation fit on shuffled pairing
    r0, cs0 = retrieval(A[test_idx], B[test_idx])
    perm = rng.permutation(n_fit)
    Rs = procrustes(A[fit_idx][perm], B[fit_idx])
    rs, css = retrieval(A[test_idx] @ Rs, B[test_idx])
    results[k] = dict(aligned=r, cos=cs, no_rotation=r0, cos_no_rot=cs0, shuffled=rs, cos_shuf=css)
    print(f"k={k:3d}  aligned P@1={r['P@1']:.3f} P@10={r['P@10']:.3f} cos={cs:.3f} | "
          f"no-rot P@1={r0['P@1']:.3f} cos={cs0:.3f} | shuffled-fit P@1={rs['P@1']:.3f} cos={css:.3f}")
print("chance P@1 =", 1 / n_test)

json.dump(results, open("metrics.json", "w"), indent=1)

# ---------- data for the 3D view (k=50), display words excluded from the fit ----------
K = 50
show = ["king", "queen", "man", "woman", "brother", "sister", "boy", "girl",
        "cat", "dog", "apple", "orange", "car", "truck"]
pairs = [["man", "woman"], ["king", "queen"], ["brother", "sister"], ["boy", "girl"]]
missing = [w for w in show if w not in common]
print("missing display words:", missing)
sidx = [common.index(w) for w in show]
fit2 = np.array([i for i in range(n_fit) if i not in set(sidx)])
A = prep(A_all, K, fit2); B = prep(B_all, K, fit2)
R = procrustes(A[fit2], B[fit2], proper=True)
L = logm(R)
print("logm imag max:", np.abs(L.imag).max() if np.iscomplexobj(L) else 0.0)
L = np.real(L)
Rt = lambda t: expm(t * L)
print("check Rt(1) vs R:", np.abs(Rt(1) - R).max())

# 3D basis: top-3 PCs of B's display words
Bs = B[sidx]; mu = Bs.mean(0)
_, _, Vt = np.linalg.svd(Bs - mu, full_matrices=False)
P = Vt[:3].T
proj = lambda X: (X - mu) @ P
frames = [np.round(proj(A[sidx] @ Rt(t)), 4).tolist() for t in np.linspace(0, 1, 11)]
Bp = np.round(proj(Bs), 4).tolist()

# honest per-word numbers at t=0 and t=1 in the full 50-d space, held-out words
def cos(a, b): return float((a * b).sum(-1) / (np.linalg.norm(a) * np.linalg.norm(b)))
perword = {}
Aall_rot = A @ R
for w, i in zip(show, sidx):
    sims = Aall_rot[i] @ B[:n_fit + n_test].T
    rank = int((sims > Aall_rot[i] @ B[i]).sum())
    perword[w] = dict(cos0=cos(A[i], B[i]), cos1=cos(Aall_rot[i], B[i]), rank_among_7000=rank)
print({w: (round(v['cos0'], 2), round(v['cos1'], 2), v['rank_among_7000']) for w, v in perword.items()})

# relationship-arrow agreement: does man->woman in GloVe (rotated) point the same way as in fastText?
for a, b in pairs:
    ia, ib = common.index(a), common.index(b)
    va = Aall_rot[ib] - Aall_rot[ia]; vb = B[ib] - B[ia]
    print(f"arrow {a}->{b}: cos(glove_rot, fasttext) = {cos(va, vb):.2f}  | unrotated = {cos(A[ib]-A[ia], vb):.2f}")

out = dict(words=show, pairs=pairs, A_frames=frames, B=Bp, metrics=results,
           perword=perword, n_fit=len(fit2), n_test=n_test, k=K,
           dimsA=int(A_all.shape[1]), dimsB=int(B_all.shape[1]), vocab=N)
json.dump(out, open("viz_data.json", "w"))
