"""Shape library. Set before running:
 H1: a small dictionary of shared direction atoms explains the offsets of relation types it never saw, far better than random atoms
     or atoms learned from mismatched (shuffled) pairs.
 H2: a library learned in GloVe explains fastText relations nearly as well as fastText's own (after the rotation from before).
 H3: each relation type leans on a few atoms (glyph-like), more than shuffled pairs do."""
import numpy as np, json, re, collections
from sklearn.decomposition import MiniBatchDictionaryLearning
rng = np.random.default_rng(0)
def load(p):
    W, X = [], []
    with open(p, encoding='utf8') as f:
        next(f)
        for l in f:
            q = l.rstrip().split(" "); W.append(q[0]); X.append(np.asarray(q[1:], dtype=np.float32))
    return {w: i for i, w in enumerate(W)}, np.vstack(X).astype(np.float64)
gi, G = load('glove100.txt'); fi, F = load('ft300.txt')
ok = re.compile(r'^[a-z]{3,}$')
common = [w for w in gi if ok.match(w) and w in fi][:5000]
K0 = 50
def basis(X, idx):
    A = X[[idx[w] for w in common]]; mu = A.mean(0)
    _, _, Vt = np.linalg.svd(A - mu, full_matrices=False); return mu, Vt[:K0].T
muG, PG = basis(G, gi); muF, PF = basis(F, fi)
def vec(X, idx, mu, P, w):
    j = idx.get(w, idx.get(w.lower()))
    if j is None: return None
    v = (X[j] - mu) @ P; return v / (np.linalg.norm(v) + 1e-12)
# rotation GloVe-space -> fastText-space from the 5000 common words
A = np.stack([vec(G, gi, muG, PG, w) for w in common]); B = np.stack([vec(F, fi, muF, PF, w) for w in common])
U, _, Vt = np.linalg.svd(A.T @ B); R = U @ Vt

pairs = json.load(open('pairs.json')); keep = []
for p in pairs:
    va, vb = vec(G, gi, muG, PG, p['a']), vec(G, gi, muG, PG, p['b'])
    fa, fb = vec(F, fi, muF, PF, p['a']), vec(F, fi, muF, PF, p['b'])
    if any(x is None for x in (va, vb, fa, fb)): continue
    og, of = vb - va, fb - fa
    if np.linalg.norm(og) < 1e-6 or np.linalg.norm(of) < 1e-6: continue
    keep.append((p, og / np.linalg.norm(og), of / np.linalg.norm(of)))
types = list(dict.fromkeys(p['type'] for p, _, _ in keep))
ty = np.array([types.index(p['type']) for p, _, _ in keep])
OG = np.stack([k[1] for k in keep]); OF = np.stack([k[2] for k in keep])
print(len(keep), "pairs;", {t: int((ty == i).sum()) for i, t in enumerate(types)})

NZ = 3
def fit(O, K, seed=0):
    d = MiniBatchDictionaryLearning(n_components=K, transform_algorithm='omp', transform_n_nonzero_coefs=NZ,
                                    fit_algorithm='cd', alpha=0.3, batch_size=256, max_iter=60, random_state=seed)
    d.fit(O); D = d.components_; return D / (np.linalg.norm(D, axis=1, keepdims=True) + 1e-12)
def omp_codes(O, D, nz=NZ):                          # greedy sparse coding with a fixed dictionary
    C = np.zeros((len(O), len(D)))
    for n, o in enumerate(O):
        r = o.copy(); S = []
        for _ in range(nz):
            k = int(np.argmax(np.abs(D @ r))); 
            if k in S: break
            S.append(k); c, *_ = np.linalg.lstsq(D[S].T, o, rcond=None); r = o - D[S].T @ c
        C[n, S] = c
    return C
def ev(O, D):                                        # explained variance of unit offsets
    C = omp_codes(O, D); return float(np.mean(1 - ((O - C @ D) ** 2).sum(1)))
def rand_dict(K): D = rng.normal(size=(K, K0)); return D / np.linalg.norm(D, axis=1, keepdims=True)

# ---- sweep of dictionary size, leave-one-type-out ----
def shuffled(O, ty_):                                # offsets from a paired with a wrong b (relation destroyed, word categories kept)
    out = []
    for i in range(len(O)):
        out.append(None)
    return None
# shuffled pair offsets built from words directly (GloVe space)
def shuf_offsets(vecf):
    O = []
    for t in range(len(types)):
        idx = np.where(ty == t)[0]
        a = [vecf(keep[i][0]['a']) for i in idx]; b = [vecf(keep[i][0]['b']) for i in idx]
        perm = rng.permutation(len(idx))
        for i, j in enumerate(perm):
            o = b[j] - a[i]; O.append(o / (np.linalg.norm(o) + 1e-12))
    return np.stack(O)
OGs = shuf_offsets(lambda w: vec(G, gi, muG, PG, w))
print("\nHeld-out relation types: explained variance of their offsets (mean over 21 held-out types)")
print("  K   library(learned on other types)   random atoms   atoms from shuffled pairs   PCA top-3")
res = {}
for K in (8, 16, 24, 32, 48):
    e_lib, e_ran, e_shf, e_pca = [], [], [], []
    for t in range(len(types)):
        tr, te = ty != t, ty == t
        D = fit(OG[tr], K); e_lib.append(ev(OG[te], D))
        e_ran.append(ev(OG[te], rand_dict(K)))
        Ds = fit(OGs[tr], K); e_shf.append(ev(OG[te], Ds))
        _, _, Vt = np.linalg.svd(OG[tr], full_matrices=False); e_pca.append(ev(OG[te], Vt[:3]))
    res[K] = (np.mean(e_lib), np.std(e_lib), np.mean(e_ran), np.mean(e_shf), np.mean(e_pca), e_lib)
    print(f" {K:3d}   {np.mean(e_lib):.3f} ± {np.std(e_lib):.3f} (per type)         {np.mean(e_ran):.3f}          {np.mean(e_shf):.3f}                 {np.mean(e_pca):.3f}")
K = 24
e_lib = res[24][5]
print("\nper held-out type (K=24):", ", ".join(f"{types[t]} {e_lib[t]:.2f}" for t in range(len(types))))

# ---- transfer between models ----
DG = fit(OG, K); DF = fit(OF, K)
print(f"\nTransfer (K={K}): fastText offsets explained by")
print(f"  fastText's own library          {ev(OF, DF):.3f}")
print(f"  GloVe's library, rotated over   {ev(OF, DG @ R):.3f}")
print(f"  random atoms                    {ev(OF, rand_dict(K)):.3f}")
M = DG @ R @ DF.T; best = np.abs(M).max(1)
Mr = rand_dict(K) @ DF.T
print(f"  atom matching: GloVe atom's best match in fastText library, median |cos| {np.median(best):.2f}  (random atoms: {np.median(np.abs(Mr).max(1)):.2f})")

# ---- glyph-likeness: how concentrated is each type's use of atoms? ----
C = omp_codes(OG, DG); U_ = np.abs(C)
def concentration(Uuse):                              # participation ratio of atom usage: small = few atoms
    p = Uuse.mean(0); p = p / p.sum(); return 1 / np.sum(p ** 2)
Cs = omp_codes(OGs, DG); Us = np.abs(Cs)
print("\natoms effectively used per type (participation ratio, lower = more glyph-like), real vs shuffled pairs:")
real = [concentration(U_[ty == t]) for t in range(len(types))]; shuf = [concentration(Us[ty == t]) for t in range(len(types))]
print(f"  mean real {np.mean(real):.1f}   shuffled {np.mean(shuf):.1f}   (of {K} atoms)")

# ---- save library for glyph page ----
lib = []
for k in range(K):
    load_t = [float(U_[ty == t][:, k].mean()) for t in range(len(types))]
    order = np.argsort(-C[:, k])[:6]
    ex = [(keep[i][0]['a'], keep[i][0]['b'], keep[i][0]['type']) for i in order if C[i, k] > 0]
    lib.append(dict(id=k, usage=float((U_[:, k] > 0).mean()), loadings=load_t, examples=ex, match=float(best[k])))
json.dump(dict(types=types, atoms=lib, K=K, n_pairs=len(keep), sweep={str(k): [v[0], v[2], v[3], v[4]] for k, v in res.items()},
               transfer=dict(own=ev(OF, DF), rotated=ev(OF, DG @ R), rand=ev(OF, rand_dict(K)))), open('library.json', 'w'))
