"""Can shapes break a model out of a training hole?  (tiny model, lr 3e-3, shape start C, 300 healthy steps, then DAMAGE, then 600 steps)
Damage A (embedding collapse): at step 300 project the embedding table onto its top 3 principal components (keeping the mean).
Damage B (attention reset):    at step 300 redraw every layer's attention weights (wqkv, wo) from the init distribution.
Interventions at the moment of damage: none | reset (put the embedding table back to the shape layout) | penalty (lam 300 shape-keeping penalty on 2,048 sampled words per step, until the end)
Reference: undamaged run continued. Same batches for every intervention within a seed. Seeds 0,1.
Pre-registered:
 H1: under A, reset and penalty each beat 'none' by >= 0.10 nats at +300 steps.
 H2: under B, neither reset nor penalty beats 'none' by more than 0.03 nats at +300 steps (shapes only constrain the layout, B is a middle-layer hole).
 H3: under A, reset recovers faster than penalty alone (lower loss at +100 steps).
Reported even if they fail."""
import sys
src = open("train3.py").read().split("\nif __name__ ==")[0]; exec(src)       # model, data, St (shape table), score(), etc.
SUB = 2048
def mk_step(lam):
    @jax.jit
    def stp(p, m, v, w, lr, t, sub):
        f = lambda q: loss_fn(q, w) + (lam * pen_sub(q['emb'], sub) if lam > 0 else 0.0)
        l, g = jax.value_and_grad(f)(p)
        gn = jnp.sqrt(sum((x ** 2).sum() for x in jax.tree_util.tree_leaves(g))); g = jax.tree_util.tree_map(lambda x: x * jnp.minimum(1.0, 1.0 / (gn + 1e-9)), g)
        m = jax.tree_util.tree_map(lambda a_, b: 0.9 * a_ + 0.1 * b, m, g); v = jax.tree_util.tree_map(lambda a_, b: 0.999 * a_ + 0.001 * b * b, v, g)
        p = jax.tree_util.tree_map(lambda x, a_, b: x - lr * (a_ / (1 - 0.9 ** t)) / (jnp.sqrt(b / (1 - 0.999 ** t)) + 1e-8), p, m, v)
        return p, m, v, l
    return stp
def pen_sub(emb, sub):
    X = emb[sub]; X = X - X.mean(0); X = X / (jnp.linalg.norm(X, axis=1, keepdims=True) + 1e-9)
    return jnp.mean((X @ X.T - St[sub - 1][:, sub - 1]) ** 2)
def damage(p, kind, seed):
    p = jax.tree_util.tree_map(lambda x: x, p)
    if kind == 'A':
        E = np.asarray(p['emb']); mu = E.mean(0); U, s, Vt = np.linalg.svd(E - mu, full_matrices=False)
        p['emb'] = jnp.asarray(((U[:, :3] * s[:3]) @ Vt[:3] + mu).astype(np.float32))
    if kind == 'B':
        k = jax.random.split(jax.random.PRNGKey(900 + seed), 2 * L)
        for i, lp in enumerate(p['layers']):
            lp['wqkv'] = 0.02 * jax.random.normal(k[2 * i], lp['wqkv'].shape); lp['wo'] = 0.02 * jax.random.normal(k[2 * i + 1], lp['wo'].shape)
    return p
def go(seed, PRE=300, POST=600, every=50):
    V_ = len(d['vocab'])
    rng = np.random.default_rng(1000 + seed); N = PRE + POST; starts = rng.integers(0, len(ids_tr) - T - 1, (N, B)); subs = rng.integers(1, V_, (N, SUB))
    p = init_params(d['init_C'], seed); z = lambda q: jax.tree_util.tree_map(jnp.zeros_like, q); m, v = z(p), z(p); stp0 = mk_step(0.0)
    for s in range(1, PRE + 1):
        w = jnp.asarray(ids_tr[starts[s-1][:, None] + np.arange(T + 1)]); p, m, v, l = stp0(p, m, v, w, 3e-3 * min(1.0, s / 50), jnp.float32(s), jnp.asarray(subs[s-1]))
    pre = float(evaluate(p, VAL)); print(f'seed {seed}: pre-damage val {pre:.3f}', flush=True)
    out = {'pre': pre, 'runs': {}}
    plans = [('ref', None, 'none')] + [(f'{k}_{i}', k, i) for k in 'AB' for i in ('none', 'reset', 'penalty')]
    for name, kind, itv in plans:
        q = damage(p, kind, seed) if kind else p
        if itv == 'reset': q['emb'] = jnp.asarray(d['init_C'])
        stp = mk_step(300.0 if itv == 'penalty' else 0.0); m, v = z(q), z(q)
        cur = [(0, float(evaluate(q, VAL)))]
        for s in range(PRE + 1, N + 1):
            w = jnp.asarray(ids_tr[starts[s-1][:, None] + np.arange(T + 1)])
            q, m, v, l = stp(q, m, v, w, 3e-3, jnp.float32(s - PRE + 50), jnp.asarray(subs[s-1]))      # warm Adam bias terms fresh, no re-warmup of lr
            if (s - PRE) % every == 0: cur.append((s - PRE, float(evaluate(q, VAL))))
        out['runs'][name] = cur; print(f'  {name:10s} +0 {cur[0][1]:.2f}  +100 {cur[2][1]:.3f}  +300 {cur[6][1]:.3f}  +600 {cur[-1][1]:.3f}', flush=True)
    json.dump(out, open(f'escape_{seed}.json', 'w'))
if __name__ == '__main__':
    V_ = len(d['vocab']); go(int(sys.argv[1]))
