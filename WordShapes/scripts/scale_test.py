#!/usr/bin/env python3
"""Does the shape jumpstart survive longer training and a bigger model?   (WordShapes, scale test; JAX, CPU or GPU)

Question: in the tiny runs the shape-start model led a random start by 0.56 nats at step 50 and 0.14 at step 1,000. Does the lead keep shrinking
toward zero with a bigger model and many more steps, or does it level off above zero?

Conditions (everything else identical, same batches per seed):
  R   random embeddings, trained freely
  C   embeddings initialised from the shape table (classical MDS of the consensus word-to-word cosines), trained freely
  CP  same start as C, plus a penalty that keeps the word-to-word cosines near the shape table (sampled pairs each step), strength --lam

Pre-registered (write your own over this if you disagree, before running):
  H1: the gap R - C at the last checkpoint is smaller than at the first checkpoint (the lead shrinks).
  H2: the gap is still > 0.03 nats at the last checkpoint (the lead does not vanish).
  H3: CP is at least as good as C at the last checkpoint.
  Read the curve, not one number: print table + results JSON are written to --out.

Inputs you provide:
  --corpus   one big plain-text file (e.g. WikiText-103 raw train). Lower-cased, tokens = [a-z']+ ; first 90% train, next 5% val, last 5% test.
  --glove    word2vec-text GloVe (gensim 'glove-wiki-gigaword-100' saved with save_word2vec_format)  [header line + 'word v1 v2 ...']
  --ft       word2vec-text fastText ('fasttext-wiki-news-subwords-300'); optional (omit to use GloVe alone)
Example:
  python scale_test.py --corpus wiki.train.raw --glove glove100.txt --ft ft300.txt --vocab 10000 --dim 256 --layers 6 --heads 8 \
      --ctx 128 --batch 64 --steps 20000 --eval_every 1000 --seeds 0,1,2 --lam 300 --out scale_out
Cost note: per-step time is dominated by the transformer; start with --steps 3000 on a small model to check everything runs.
"""
import argparse, json, os, re, time, collections
from functools import partial
import numpy as np, jax, jax.numpy as jnp

ap = argparse.ArgumentParser()
ap.add_argument('--corpus', required=True); ap.add_argument('--glove', required=True); ap.add_argument('--ft', default=None)
ap.add_argument('--vocab', type=int, default=5000); ap.add_argument('--dim', type=int, default=64); ap.add_argument('--layers', type=int, default=2)
ap.add_argument('--heads', type=int, default=4); ap.add_argument('--ctx', type=int, default=32); ap.add_argument('--batch', type=int, default=32)
ap.add_argument('--steps', type=int, default=1000); ap.add_argument('--eval_every', type=int, default=100); ap.add_argument('--lr', type=float, default=3e-3)
ap.add_argument('--seeds', default='0'); ap.add_argument('--lam', type=float, default=300.0); ap.add_argument('--pairs', type=int, default=2048)
ap.add_argument('--conds', default='R,C,CP'); ap.add_argument('--max_tokens', type=int, default=0, help='cap corpus tokens (0 = all)')
ap.add_argument('--out', default='scale_out')
a = ap.parse_args(); D, L, H, T, B, V = a.dim, a.layers, a.heads, a.ctx, a.batch, a.vocab
os.makedirs(a.out, exist_ok=True)

# ---------- data ----------
def load_vec(p):
    W, X = [], []
    with open(p, encoding='utf8') as f:
        next(f)
        for l in f:
            q = l.rstrip().split(' '); W.append(q[0]); X.append(np.asarray(q[1:], dtype=np.float32))
    return {w: i for i, w in enumerate(W)}, np.vstack(X)
gi, gv = load_vec(a.glove); fi, fv = load_vec(a.ft) if a.ft else (None, None)
toks = re.findall(r"[a-z']+", open(a.corpus, encoding='utf8', errors='ignore').read().lower())
if a.max_tokens: toks = toks[:a.max_tokens]
cnt = collections.Counter(toks)
vocab = ['<unk>'] + [w for w, _ in cnt.most_common() if w in gi and (fi is None or w in fi)][:V - 1]
wid = {w: i for i, w in enumerate(vocab)}; V = len(vocab)
ids = np.array([wid.get(w, 0) for w in toks], dtype=np.int32); n = len(ids)
tr, va, te = ids[:int(.9 * n)], ids[int(.9 * n):int(.95 * n)], ids[int(.95 * n):]
print(f'tokens {n:,}  vocab {V}  coverage {np.mean(ids > 0):.3f}', flush=True)

def unit_c(X): X = X - X.mean(0); return X / (np.linalg.norm(X, axis=1, keepdims=True) + 1e-9)
Ug = unit_c(np.stack([gv[gi[w]] for w in vocab[1:]]).astype(np.float64))
S = Ug @ Ug.T
if fi is not None:
    Uf = unit_c(np.stack([fv[fi[w]] for w in vocab[1:]]).astype(np.float64)); S = 0.5 * (S + Uf @ Uf.T)   # consensus shape table
S = S.astype(np.float32)
w_, U_ = np.linalg.eigh(S.astype(np.float64)); top = np.argsort(w_)[::-1][:D]
Cp = U_[:, top] * np.sqrt(np.maximum(w_[top], 0))                       # classical MDS from similarities only
RMS = 0.1
def scale(M, seed): r = np.random.default_rng(seed); return np.vstack([r.normal(0, RMS, (1, D)), M / np.sqrt((M ** 2).mean()) * RMS]).astype(np.float32)
INIT = {'R': np.random.default_rng(7).normal(0, RMS, (V, D)).astype(np.float32), 'C': scale(Cp, 4)}; INIT['CP'] = INIT['C']
print('MDS share of positive variance in top %d dims: %.2f' % (D, w_[top].sum() / w_[w_ > 0].sum()), flush=True)

def windows(x, cap=None):
    m = (min(len(x), cap or len(x)) - 1) // T; return np.stack([x[i * T:i * T + T + 1] for i in range(m)])
VAL, TEST = jnp.asarray(windows(va, 60000)), jnp.asarray(windows(te, 200000))
St = jnp.asarray(S)
rng0 = np.random.default_rng(5); PI = rng0.integers(0, V - 1, 300000); PJ = rng0.integers(0, V - 1, 300000); k = PI != PJ; PI, PJ = PI[k], PJ[k]
def shape_score(E):
    E = np.asarray(E, dtype=np.float64)[1:]; E = E - E.mean(0); E /= (np.linalg.norm(E, axis=1, keepdims=True) + 1e-9)
    return float(np.corrcoef((E[PI] * E[PJ]).sum(1), S[PI, PJ])[0, 1])

# ---------- model (same tiny pre-LN transformer, tied embeddings) ----------
def ln(x, g, b): m = x.mean(-1, keepdims=True); v = ((x - m) ** 2).mean(-1, keepdims=True); return (x - m) / jnp.sqrt(v + 1e-5) * g + b
def init_params(emb, seed):
    k = jax.random.split(jax.random.PRNGKey(seed), 3 + 4 * L); s = 0.02
    p = {'emb': jnp.asarray(emb), 'pos': s * jax.random.normal(k[0], (T, D)), 'lnf': (jnp.ones(D), jnp.zeros(D)), 'layers': []}
    for l in range(L):
        q1, q2, q3, q4 = k[3 + 4 * l: 7 + 4 * l]
        p['layers'].append({'ln1': (jnp.ones(D), jnp.zeros(D)), 'ln2': (jnp.ones(D), jnp.zeros(D)), 'wqkv': s * jax.random.normal(q1, (D, 3 * D)),
                            'wo': s * jax.random.normal(q2, (D, D)), 'w1': s * jax.random.normal(q3, (D, 4 * D)), 'b1': jnp.zeros(4 * D),
                            'w2': s * jax.random.normal(q4, (4 * D, D)), 'b2': jnp.zeros(D)})
    return p
MASK = jnp.tril(jnp.ones((T, T), bool))
def forward(p, x):
    h = p['emb'][x] + p['pos'][None]
    for lp in p['layers']:
        y = ln(h, *lp['ln1']); q, k, v = jnp.split(y @ lp['wqkv'], 3, -1)
        sp = lambda z: z.reshape(z.shape[0], T, H, D // H).transpose(0, 2, 1, 3); q, k, v = sp(q), sp(k), sp(v)
        att = jnp.where(MASK, (q @ k.transpose(0, 1, 3, 2)) / jnp.sqrt(D / H), -1e9); att = jax.nn.softmax(att, -1)
        h = h + (att @ v).transpose(0, 2, 1, 3).reshape(h.shape[0], T, D) @ lp['wo']
        y = ln(h, *lp['ln2']); h = h + jax.nn.gelu(y @ lp['w1'] + lp['b1']) @ lp['w2'] + lp['b2']
    return ln(h, *p['lnf']) @ p['emb'].T
def lm_loss(p, w): return -jnp.take_along_axis(jax.nn.log_softmax(forward(p, w[:, :-1]), -1), w[:, 1:, None], -1).mean()
def penalty(emb, sub):
    X = emb[sub]; X = X - X.mean(0); X = X / (jnp.linalg.norm(X, axis=1, keepdims=True) + 1e-9)
    return jnp.mean((X @ X.T - St[sub - 1][:, sub - 1]) ** 2)         # S has no <unk> row, so shift index by 1
def make_step(lam):
    @jax.jit
    def stp(p, m, v, w, lr, t, sub):
        f = lambda q: lm_loss(q, w) + (lam * penalty(q['emb'], sub) if lam > 0 else 0.0)
        l, g = jax.value_and_grad(f)(p)
        gn = jnp.sqrt(sum((x ** 2).sum() for x in jax.tree_util.tree_leaves(g))); g = jax.tree_util.tree_map(lambda x: x * jnp.minimum(1.0, 1.0 / (gn + 1e-9)), g)
        m = jax.tree_util.tree_map(lambda u, b: 0.9 * u + 0.1 * b, m, g); v = jax.tree_util.tree_map(lambda u, b: 0.999 * u + 0.001 * b * b, v, g)
        p = jax.tree_util.tree_map(lambda x, u, b: x - lr * (u / (1 - 0.9 ** t)) / (jnp.sqrt(b / (1 - 0.999 ** t)) + 1e-8), p, m, v)
        return p, m, v, l
    return stp
@jax.jit
def evaluate(p, W):
    cs = 125 if len(W) >= 125 else len(W); return jnp.mean(jnp.stack([lm_loss(p, W[i:i + cs]) for i in range(0, (len(W) // cs) * cs, cs)]))

def run(cond, seed):
    lam = a.lam if cond == 'CP' else 0.0; stp = make_step(lam); p = init_params(INIT[cond], seed)
    m = jax.tree_util.tree_map(jnp.zeros_like, p); v = jax.tree_util.tree_map(jnp.zeros_like, p)
    rng = np.random.default_rng(1000 + seed); curve = [(0, float(evaluate(p, VAL)))]; s0 = shape_score(p['emb']); tm = time.time()
    for s in range(1, a.steps + 1):
        st = rng.integers(0, len(tr) - T - 1, a.batch); w = jnp.asarray(tr[st[:, None] + np.arange(T + 1)])
        sub = jnp.asarray(rng.integers(1, V, min(a.pairs, V - 1)))
        p, m, v, l = stp(p, m, v, w, a.lr * min(1.0, s / 50), jnp.float32(s), sub)
        if s % a.eval_every == 0:
            curve.append((s, float(evaluate(p, VAL)))); print(f'  {cond} seed {seed} step {s} val {curve[-1][1]:.3f}  ({time.time() - tm:.0f}s)', flush=True)
    r = {'cond': cond, 'seed': seed, 'curve': curve, 'test': float(evaluate(p, TEST)), 'shape_start': s0, 'shape_end': shape_score(p['emb']),
         'args': vars(a), 'secs': time.time() - tm}
    json.dump(r, open(f'{a.out}/{cond}_{seed}.json', 'w')); return r

if __name__ == '__main__':
    res = collections.defaultdict(list)
    for sd in [int(x) for x in a.seeds.split(',')]:
        for c in a.conds.split(','): res[c].append(run(c, sd))
    print('\n=== mean validation loss by step (lower is better) ===')
    steps = [s for s, _ in res[a.conds.split(',')[0]][0]['curve']]
    print('step      ' + ''.join(f'{c:>9s}' for c in res) + ('   gap R-C' if 'R' in res and 'C' in res else ''))
    M = {c: np.mean([[y for _, y in r['curve']] for r in rs], 0) for c, rs in res.items()}
    for i, s in enumerate(steps):
        print(f'{s:<10d}' + ''.join(f'{M[c][i]:9.3f}' for c in res) + (f'{M["R"][i] - M["C"][i]:10.3f}' if 'R' in M and 'C' in M else ''))
    for c, rs in res.items(): print(f'{c}: test {np.mean([r["test"] for r in rs]):.3f}  shape score {np.mean([r["shape_start"] for r in rs]):.2f} -> {np.mean([r["shape_end"] for r in rs]):.2f}')
