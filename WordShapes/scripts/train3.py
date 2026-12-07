"""Overlay the shapes, then train EVERYTHING, with a shape-keeping penalty (Steve's version).
Penalty = mean squared gap between the embedding table's word-to-word cosines and the consensus shape table S (GloVe+fastText), every step, all 5000x5000 pairs.
Total loss = language loss + lam * penalty.  Same model, lr 3e-3, 1000 steps, batch 32, seeds 0-2, same batches per seed.
Pre-registered before running:
 Conditions: C_r0 (shape start, lam 0 = free), C_r30, C_r300 (shape start, kept), R_r300 (RANDOM start, shape imposed by the penalty during training).
 Shape score = correlation of embedding pair-cosines with S (centered cosines), measured at start and end.
 H1: C_r0 drifts: its end shape score falls below 0.9x its start score. (Free training destroys the shapes.)
 H2: C_r300 keeps >= 0.9x start score AND test loss within 0.03 nats of C_r0 (keeping shapes is nearly free).
 H3: C_r300 beats free random R (5.275 in the earlier runs) by >= 0.10 nats.
 H4: R_r300 ends with a shape score >= 0.8x the 64-d ceiling and a loss no worse than free R. (Shapes can be imposed from a random start.)
 Reported even if they fail."""
import sys
src = open('train.py').read().split("if __name__")[0]
exec(src)
pre = open('prep2.py').read().split("rng = np.random.default_rng(5)")[0]
exec(pre)                                   # gives S (5000-1 square), corr helper pieces
St = jnp.asarray(S, dtype=jnp.float32)
rng0 = np.random.default_rng(5); n = len(St)
I = rng0.integers(0, n, 400000); J = rng0.integers(0, n, 400000); k = I != J; I, J = I[k], J[k]; tgt = S[I, J]
def score(E):
    E = np.asarray(E, dtype=np.float64)[1:]; E = E - E.mean(0); E = E / (np.linalg.norm(E, axis=1, keepdims=True) + 1e-9)
    return float(np.corrcoef((E[I] * E[J]).sum(1), tgt)[0, 1])
def penalty(emb):
    X = emb[1:]; X = X - X.mean(0); X = X / (jnp.linalg.norm(X, axis=1, keepdims=True) + 1e-9)
    return jnp.mean((X @ X.T - St) ** 2)
def make_step(lam):
    @jax.jit
    def stp(p, m, v, w, lr, t):
        f = lambda q: loss_fn(q, w) + lam * penalty(q['emb'])
        l, g = jax.value_and_grad(f)(p)
        gn = jnp.sqrt(sum((x ** 2).sum() for x in jax.tree_util.tree_leaves(g)))
        g = jax.tree_util.tree_map(lambda x: x * jnp.minimum(1.0, 1.0 / (gn + 1e-9)), g)
        m = jax.tree_util.tree_map(lambda a, b: 0.9 * a + 0.1 * b, m, g)
        v = jax.tree_util.tree_map(lambda a, b: 0.999 * a + 0.001 * b * b, v, g)
        p = jax.tree_util.tree_map(lambda x, a, b: x - lr * (a / (1 - 0.9 ** t)) / (jnp.sqrt(b / (1 - 0.999 ** t)) + 1e-8), p, m, v)
        return p, m, v, l
    return stp
def run3(name, seed, steps, lr=3e-3):
    emb, lam = name[0], float(name.split('_r')[1])
    p = init_params(d['init_' + emb], seed); stp = make_step(lam)
    m = jax.tree_util.tree_map(jnp.zeros_like, p); v = jax.tree_util.tree_map(jnp.zeros_like, p)
    rng = np.random.default_rng(1000 + seed); starts = rng.integers(0, len(ids_tr) - T - 1, (steps, B))
    s0 = score(p['emb']); tm = time.time()
    for s in range(1, steps + 1):
        w = jnp.asarray(ids_tr[starts[s-1][:, None] + np.arange(T + 1)])
        p, m, v, l = stp(p, m, v, w, lr * min(1.0, s / 50), jnp.float32(s))
    return {'cond': name, 'seed': seed, 'shape_start': s0, 'shape_end': score(p['emb']), 'val': float(evaluate(p, VAL)),
            'test': float(evaluate(p, TEST)), 'secs': time.time() - tm}
if __name__ == '__main__':
    conds, seeds, steps = sys.argv[1].split(','), [int(x) for x in sys.argv[2].split(',')], int(sys.argv[3])
    os.makedirs('runs3', exist_ok=True)
    for sd in seeds:
        for c in conds:
            r = run3(c, sd, steps); json.dump(r, open(f'runs3/{c}_{sd}.json', 'w'))
            print(c, sd, 'shape %.3f->%.3f  test %.3f  %.0fs' % (r['shape_start'], r['shape_end'], r['test'], r['secs']), flush=True)
