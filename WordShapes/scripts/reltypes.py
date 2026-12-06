"""Relation-type geometry. Hypotheses set before running:
 H1: pairs of one relation type have offset vectors pointing in a shared direction (tightness well above a mismatched-pair control)
 H2: types look alike in both models (their tightness ranks and their arrangement relative to each other agree)
 H3: related types (e.g. the two capital sets) sit closer together than unrelated ones."""
import numpy as np, collections
from scipy.stats import spearmanr, pearsonr
def load(p):
    W, X = [], []
    with open(p, encoding='utf8') as f:
        next(f)
        for l in f:
            q = l.rstrip().split(" "); W.append(q[0]); X.append(np.asarray(q[1:], dtype=np.float32))
    X = np.vstack(X).astype(np.float64); X /= np.linalg.norm(X, axis=1, keepdims=True) + 1e-9
    return {w: i for i, w in enumerate(W)}, X
gi, G = load('glove100.txt'); fi, F = load('ft300.txt')
def look(idx, w): return idx.get(w, idx.get(w.lower()))
types = collections.OrderedDict(); cur = None
for line in open('questions-words.txt'):
    if line.startswith(':'): cur = line[2:].strip(); types[cur] = set(); continue
    a, b, c, d = line.split(); types[cur].update([(a, b), (c, d)])
pairs = {}
for t, ps in types.items():
    keep = [(a, b) for a, b in sorted(ps) if all(look(i, w) is not None for i in (gi, fi) for w in (a, b))]
    pairs[t] = keep
    print(f"{t:26s} pairs kept {len(keep):4d} of {len(ps)}")
rng = np.random.default_rng(0)
def offs(idx, X, ps): return np.stack([X[look(idx, b)] - X[look(idx, a)] for a, b in ps])
def unit(M): return M / (np.linalg.norm(M, axis=1, keepdims=True) + 1e-12)
def tight(O):                                   # mean cos of each offset to the mean of the others
    O = unit(O); s = O.sum(0); return np.array([o @ (s - o) / (np.linalg.norm(s - o) + 1e-12) for o in O])
res = {}
for name, idx, X in (('GloVe', gi, G), ('fastText', fi, F)):
    res[name] = {}
    for t, ps in pairs.items():
        O = offs(idx, X, ps); tt = tight(O)
        shuf = [(ps[i][0], ps[(i + 1 + rng.integers(0, len(ps) - 1)) % len(ps)][1]) for i in range(len(ps))]   # a paired with the wrong b
        tc = tight(offs(idx, X, shuf))
        res[name][t] = dict(O=O, t=tt, ctrl=tc.mean())
print("\nrelation tightness (mean cos of a pair's offset to its type's average offset); control = a paired with a wrong b")
print("%-26s %9s %9s %9s %9s %9s" % ("type", "GloVe", "ctrl", "fastText", "ctrl", "pair-rank agree"))
for t in pairs:
    g, f = res['GloVe'][t], res['fastText'][t]
    rho = spearmanr(g['t'], f['t'])[0]
    print("%-26s %9.2f %9.2f %9.2f %9.2f %9.2f" % (t, g['t'].mean(), g['ctrl'], f['t'].mean(), f['ctrl'], rho))
tg = [res['GloVe'][t]['t'].mean() for t in pairs]; tf = [res['fastText'][t]['t'].mean() for t in pairs]
print("\nrank agreement of type tightness across models (Spearman): %.2f" % spearmanr(tg, tf)[0])

# arrangement of types: cosine between each type's mean offset direction
names = list(pairs)
def arr(name):
    M = unit(np.stack([unit(res[name][t]['O']).mean(0) for t in names])); return M @ M.T
Ag, Af = arr('GloVe'), arr('fastText'); iu = np.triu_indices(len(names), 1)
print("arrangement of the 14 types agrees across models (Pearson over type-type cosines): %.2f" % pearsonr(Ag[iu], Af[iu])[0])
for name, A in (('GloVe', Ag), ('fastText', Af)):
    order = np.argsort(-A[iu])[:5]
    print(name, "closest type pairs:", "; ".join(f"{names[iu[0][k]]}~{names[iu[1][k]]} {A[iu][k]:.2f}" for k in order))

# are offsets of different types separable? leave-one-out nearest neighbour in offset space
for name in ('GloVe', 'fastText'):
    O = np.vstack([unit(res[name][t]['O']) for t in names]); y = np.concatenate([[i] * len(res[name][t]['O']) for i, t in enumerate(names)])
    S = O @ O.T; np.fill_diagonal(S, -9); nn = S.argmax(1)
    print(f"{name}: nearest-offset neighbour has the same relation type {np.mean(y[nn] == y):.1%} of the time (chance about {np.sum([ (y==k).mean()**2 for k in range(len(names))]):.1%})")
    ym = np.where(y==1, 0, y); print(f"   if the two capital sets count as one type: {np.mean(ym[nn]==ym):.1%}")
    conf = collections.Counter((names[a], names[b]) for a, b in zip(y, y[nn]) if a != b).most_common(4)
    print("   most common mix-ups:", "; ".join(f"{a} -> {b} ({n})" for (a, b), n in conf))
