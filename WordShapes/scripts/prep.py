import numpy as np, re, os, glob, collections
rng = np.random.default_rng(123)
V = 5000; D = 64

# ---- corpus: one token list per document ----
docs = []
for fn in sorted(glob.glob('brown/brown/c[a-r]*')):
    toks = []
    for tok in open(fn, encoding='latin-1').read().split():
        w = tok.rsplit('/', 1)[0].lower()
        if w.isalpha() and w.isascii():
            toks.append(w)
    if toks: docs.append(toks)
print("documents:", len(docs), " tokens:", sum(map(len, docs)))

# ---- embeddings (top-50k word lists saved earlier) ----
def load(path):
    W, X = [], []
    with open(path, encoding='utf8') as f:
        next(f)
        for line in f:
            p = line.rstrip().split(" ")
            W.append(p[0]); X.append(np.asarray(p[1:], dtype=np.float32))
    return {w: i for i, w in enumerate(W)}, np.vstack(X)
gi, gv = load('glove100.txt'); fi, fv = load('ft300.txt')

cnt = collections.Counter(w for d in docs for w in d)
vocab = [w for w, _ in cnt.most_common() if w in gi and w in fi][:V - 1]
vocab = ['<unk>'] + vocab
wid = {w: i for i, w in enumerate(vocab)}
print("vocab:", len(vocab), " coverage of tokens: %.3f" % (sum(cnt[w] for w in vocab[1:]) / sum(cnt.values())))

# ---- split by document ----
perm = rng.permutation(len(docs)); n = len(docs)
split = {'train': perm[:int(.8*n)], 'val': perm[int(.8*n):int(.9*n)], 'test': perm[int(.9*n):]}
ids = {k: np.concatenate([[wid.get(w, 0) for w in docs[i]] for i in v]).astype(np.int32) for k, v in split.items()}
print({k: len(v) for k, v in ids.items()})

# ---- starting embedding matrices ----
def pca_to(X, k):
    Xc = X - X.mean(0)
    _, _, Vt = np.linalg.svd(Xc, full_matrices=False)
    return Xc @ Vt[:k].T

def unit_c(X):
    X = X - X.mean(0)
    return X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-9)

G = np.stack([gv[gi[w]] for w in vocab[1:]]).astype(np.float64)
F = np.stack([fv[fi[w]] for w in vocab[1:]]).astype(np.float64)
Gp, Fp = pca_to(G, D), pca_to(F, D)
Ug, Uf = unit_c(G), unit_c(F)
S_bar = 0.5 * (Ug @ Ug.T + Uf @ Uf.T)                 # consensus word-to-word cosine table
w_, U_ = np.linalg.eigh(S_bar)
top = np.argsort(w_)[::-1][:D]
Cp = U_[:, top] * np.sqrt(np.maximum(w_[top], 0))      # classical MDS from similarities only
print("MDS eigenvalues (top 5):", np.round(w_[top][:5], 2), " share of positive variance in top 64: %.2f" %
      (w_[top].sum() / w_[w_ > 0].sum()))
perm_w = rng.permutation(len(Gp))
Sp = Gp[perm_w]                                        # same vectors, wrong words

target_rms = 0.1                                       # random-init scale, shared by every condition
def scale(M, seed):
    r = np.random.default_rng(seed)
    out = np.vstack([r.normal(0, target_rms, (1, D)), M / np.sqrt((M**2).mean()) * target_rms])  # <unk> row random
    return out.astype(np.float32)

init = {'R': np.random.default_rng(7).normal(0, target_rms, (len(vocab), D)).astype(np.float32),
        'G': scale(Gp, 1), 'F': scale(Fp, 2), 'S': scale(Sp, 3), 'C': scale(Cp, 4)}
np.savez('data.npz', vocab=np.array(vocab), **{f'ids_{k}': v for k, v in ids.items()}, **{f'init_{k}': v for k, v in init.items()})

# sanity: do the starting geometries agree with each other where they should?
def simtab(M): M = M[1:] - M[1:].mean(0); M = M / np.linalg.norm(M, axis=1, keepdims=True); return M
I = rng.integers(1, len(vocab) - 1, 100000); J = rng.integers(1, len(vocab) - 1, 100000)
def pair(M): X = simtab(M); return (X[I-1] * X[J-1]).sum(1)
base = pair(init['G'])
for k in 'RFSC':
    print(f"pairwise-cosine correlation with G-init:  {k}: {np.corrcoef(base, pair(init[k]))[0,1]:+.3f}")
