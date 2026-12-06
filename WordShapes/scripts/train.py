import os, numpy as np, jax, jax.numpy as jnp, json, sys, time
from functools import partial

D, L, H, T, B = 64, 2, 4, 32, 32
d = np.load(os.environ.get('DATA', 'data.npz'))
V = len(d['vocab'])
ids_tr, ids_va, ids_te = d['ids_train'], d['ids_val'], d['ids_test']

def windows(ids, n_tok):
    n = (min(len(ids), n_tok) - 1) // T
    return np.stack([ids[i*T:i*T+T+1] for i in range(n)])
VAL = jnp.asarray(windows(ids_va, 24000)); TEST = jnp.asarray(windows(ids_te, 10**9))

def ln(x, g, b):
    m = x.mean(-1, keepdims=True); v = ((x - m) ** 2).mean(-1, keepdims=True)
    return (x - m) / jnp.sqrt(v + 1e-5) * g + b

def init_params(emb, seed):
    k = jax.random.split(jax.random.PRNGKey(seed), 3 + 4 * L)
    p = {'emb': jnp.asarray(emb), 'pos': 0.02 * jax.random.normal(k[0], (T, D)),
         'lnf': (jnp.ones(D), jnp.zeros(D)), 'layers': []}
    for l in range(L):
        a, b_, c, e = k[3 + 4*l: 7 + 4*l]
        p['layers'].append({'ln1': (jnp.ones(D), jnp.zeros(D)), 'ln2': (jnp.ones(D), jnp.zeros(D)),
            'wqkv': 0.02 * jax.random.normal(a, (D, 3*D)), 'wo': 0.02 * jax.random.normal(b_, (D, D)),
            'w1': 0.02 * jax.random.normal(c, (D, 4*D)), 'b1': jnp.zeros(4*D),
            'w2': 0.02 * jax.random.normal(e, (4*D, D)), 'b2': jnp.zeros(D)})
    return p

MASK = jnp.tril(jnp.ones((T, T), bool))
def forward(p, x):                         # x: (b,T) ints -> logits (b,T,V)
    h = p['emb'][x] * 1.0 + p['pos'][None]
    for lp in p['layers']:
        y = ln(h, *lp['ln1'])
        q, k, v = jnp.split(y @ lp['wqkv'], 3, -1)
        sp = lambda z: z.reshape(z.shape[0], T, H, D // H).transpose(0, 2, 1, 3)
        q, k, v = sp(q), sp(k), sp(v)
        att = (q @ k.transpose(0, 1, 3, 2)) / jnp.sqrt(D / H)
        att = jnp.where(MASK, att, -1e9); att = jax.nn.softmax(att, -1)
        o = (att @ v).transpose(0, 2, 1, 3).reshape(h.shape[0], T, D)
        h = h + o @ lp['wo']
        y = ln(h, *lp['ln2'])
        h = h + jax.nn.gelu(y @ lp['w1'] + lp['b1']) @ lp['w2'] + lp['b2']
    h = ln(h, *p['lnf'])
    return h @ p['emb'].T                  # tied output embeddings

def loss_fn(p, w):
    lg = forward(p, w[:, :-1]); lp_ = jax.nn.log_softmax(lg, -1)
    return -jnp.take_along_axis(lp_, w[:, 1:, None], -1).mean()

@partial(jax.jit, static_argnums=(4,))
def step(p, m, v, w, lr, t):
    l, g = jax.value_and_grad(loss_fn)(p, w)
    gn = jnp.sqrt(sum((x ** 2).sum() for x in jax.tree_util.tree_leaves(g)))
    g = jax.tree_util.tree_map(lambda x: x * jnp.minimum(1.0, 1.0 / (gn + 1e-9)), g)
    m = jax.tree_util.tree_map(lambda a, b: 0.9 * a + 0.1 * b, m, g)
    v = jax.tree_util.tree_map(lambda a, b: 0.999 * a + 0.001 * b * b, v, g)
    p = jax.tree_util.tree_map(lambda x, a, b: x - lr * (a / (1 - 0.9 ** t)) / (jnp.sqrt(b / (1 - 0.999 ** t)) + 1e-8), p, m, v)
    return p, m, v, l

@jax.jit
def evaluate(p, W):
    return jnp.mean(jnp.stack([loss_fn(p, W[i:i+125]) for i in range(0, (len(W) // 125) * 125, 125)]))

def run(cond, seed, steps, lr, every=50, final_test=False):
    p = init_params(d[f'init_{cond}'], seed)
    m = jax.tree_util.tree_map(jnp.zeros_like, p); v = jax.tree_util.tree_map(jnp.zeros_like, p)
    rng = np.random.default_rng(1000 + seed)                    # same batches for every condition
    starts = rng.integers(0, len(ids_tr) - T - 1, (steps, B))
    curve = [(0, float(evaluate(p, VAL)))]
    tm = time.time()
    for s in range(1, steps + 1):
        w = jnp.asarray(ids_tr[starts[s-1][:, None] + np.arange(T + 1)])
        lr_s = lr * min(1.0, s / 50)
        p, m, v, l = step(p, m, v, w, lr_s, float(s)) if False else step(p, m, v, w, lr_s, jnp.float32(s))
        if s % every == 0: curve.append((s, float(evaluate(p, VAL))))
    out = {'cond': cond, 'seed': seed, 'lr': lr, 'curve': curve, 'secs': time.time() - tm}
    if final_test: out['test'] = float(evaluate(p, TEST))
    return out

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'lr':                                               # LR check on RANDOM init only, separate seed
        for lr in (1e-3, 3e-3, 1e-2):
            r = run('R', 99, 300, lr, every=100)
            print(lr, [round(c[1], 3) for c in r['curve']], round(r['secs'], 1), 's', flush=True)
    else:
        conds, seeds, steps, lr = sys.argv[2], [int(x) for x in sys.argv[3].split(',')], int(sys.argv[4]), float(sys.argv[5])
        os.makedirs('runs', exist_ok=True)
        for sd in seeds:
            for c in conds:
                r = run(c, sd, steps, lr, final_test=True)
                json.dump(r, open(f'runs/{c}_{sd}.json', 'w'))
                print(c, sd, 'val@end %.3f  test %.3f  %.0fs' % (r['curve'][-1][1], r['test'], r['secs']), flush=True)
