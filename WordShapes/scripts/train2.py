"""Steve's idea: lay words out by their shapes, FREEZE that layout, drop in middle weights that respect it, train only the middle.
Pre-registered before running (same tiny transformer, lr 3e-3, 1000 steps, batch 32, same batches per seed, seeds 0,1,2):
 Conditions (embedding table is frozen in all, tied to the output layer):
  R_f  random layout, standard init        C_f  shape layout (init_C), standard init
  S_f  scrambled-shape layout (control)    C_fo shape layout + orthogonal ("shape-preserving") middle init
  R_fo random layout + orthogonal init (control for the init effect)
 H1: C_f beats R_f and S_f in val loss at 1000 steps (the layout alone helps even when it can never move).
 H2: C_fo beats C_f by more than R_fo beats R_f (orthogonal middle helps MORE when the layout means something).
 H3: frozen C_f ends within 0.05 nats of trainable-embedding C (earlier run) -- else freezing costs real quality.
 Orthogonal init: every square weight = 0.5 * random orthogonal; w1 = 0.5 * semi-orthogonal (D x 4D), w2 = w1.T. Chosen once, not tuned.
 Win = gap bigger than seed spread (3 seeds), reported even if H1-H3 fail."""
import sys
src = open('train.py').read().split("if __name__")[0]
exec(src)
from scipy.stats import ortho_group

def orth_init(p, seed):
    rng = np.random.default_rng(777 + seed)
    def Q(n): return ortho_group.rvs(n, random_state=rng)
    for lp in p['layers']:
        lp['wqkv'] = jnp.asarray(0.5 * np.concatenate([Q(D), Q(D), Q(D)], 1), dtype=jnp.float32)
        lp['wo'] = jnp.asarray(0.5 * Q(D), dtype=jnp.float32)
        w1 = 0.5 * Q(4 * D)[:D, :]                     # D x 4D, rows orthonormal
        lp['w1'] = jnp.asarray(w1, dtype=jnp.float32); lp['w2'] = jnp.asarray(w1.T, dtype=jnp.float32)
    return p

@partial(jax.jit)
def step_f(p, m, v, w, lr, t):
    l, g = jax.value_and_grad(loss_fn)(p, w)
    g = dict(g); g['emb'] = jnp.zeros_like(g['emb'])      # frozen layout
    gn = jnp.sqrt(sum((x ** 2).sum() for x in jax.tree_util.tree_leaves(g)))
    g = jax.tree_util.tree_map(lambda x: x * jnp.minimum(1.0, 1.0 / (gn + 1e-9)), g)
    m = jax.tree_util.tree_map(lambda a, b: 0.9 * a + 0.1 * b, m, g)
    v = jax.tree_util.tree_map(lambda a, b: 0.999 * a + 0.001 * b * b, v, g)
    p = jax.tree_util.tree_map(lambda x, a, b: x - lr * (a / (1 - 0.9 ** t)) / (jnp.sqrt(b / (1 - 0.999 ** t)) + 1e-8), p, m, v)
    return p, m, v, l

def run2(name, seed, steps, lr=3e-3, every=100):
    emb = {'R': 'R', 'C': 'C', 'S': 'S'}[name[0]]
    p = init_params(d['init_' + emb], seed)
    if name.endswith('o'): p = orth_init(p, seed)
    m = jax.tree_util.tree_map(jnp.zeros_like, p); v = jax.tree_util.tree_map(jnp.zeros_like, p)
    rng = np.random.default_rng(1000 + seed); starts = rng.integers(0, len(ids_tr) - T - 1, (steps, B))
    curve = [(0, float(evaluate(p, VAL)))]; tm = time.time()
    for s in range(1, steps + 1):
        w = jnp.asarray(ids_tr[starts[s-1][:, None] + np.arange(T + 1)])
        p, m, v, l = step_f(p, m, v, w, lr * min(1.0, s / 50), jnp.float32(s))
        if s % every == 0: curve.append((s, float(evaluate(p, VAL))))
    assert np.allclose(np.asarray(p['emb']), d['init_' + emb], atol=1e-6)   # really frozen
    return {'cond': name, 'seed': seed, 'curve': curve, 'test': float(evaluate(p, TEST)), 'secs': time.time() - tm}

if __name__ == '__main__':
    conds, seeds, steps = sys.argv[1].split(','), [int(x) for x in sys.argv[2].split(',')], int(sys.argv[3])
    os.makedirs('runs2', exist_ok=True)
    for sd in seeds:
        for c in conds:
            r = run2(c, sd, steps); json.dump(r, open(f'runs2/{c}_{sd}.json', 'w'))
            print(c, sd, 'val@end %.3f test %.3f %.0fs' % (r['curve'][-1][1], r['test'], r['secs']), flush=True)
