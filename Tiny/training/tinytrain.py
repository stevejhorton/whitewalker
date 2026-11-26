#!/usr/bin/env python3
"""tinytrain - train a TINY-2 style character transformer on any text -> text task.

Same network as TINY 2.1 (RMS-norm, 4 heads, ReLU MLP, learned positions, tied
embedding table, no biases, 97-letter vocabulary, 128-letter context) and the same
TNY2 weight file, so the result runs on the C program (tiny.c) unchanged.
Needs only JAX (CPU is fine):  pip install jax jaxlib numpy

  python3 tinytrain.py check  --task tasks/logtriage.py
  python3 tinytrain.py train  --task tasks/logtriage.py --steps 4000 --out net.npz
  python3 tinytrain.py eval   --task tasks/logtriage.py --model net.npz
  python3 tinytrain.py export --model net.npz --out TINY.BIN
  python3 tinytrain.py ask    --model net.npz "some question"
  python3 tinytrain.py ask    --model TINY.BIN "what is the capital of peru"

A task is a python file with:
  sample(rng) -> (question, answer)       one random training example (ASCII 32..126)
  test_sets() -> {name: [(question, reference_answer), ...]}   held-out checks
  correct(generated, reference) -> bool   optional (default: exact match)

Training recipe copied from the upstream train2.py (AdamW 0.9/0.98, wd 0.01 on
matrices, warm-up 200 steps, cosine to 3%, clip 1.0, loss only on the answer letters)."""
import argparse, importlib.util, json, math, os, random, struct, sys, time
import numpy as np
import jax, jax.numpy as jnp

# Symbol set and window are properties of a model, kept in cfg and applied with configure().
# ascii mode: VOCAB 97 (0 pad, 1 separator, 2.. printable ' '..'~')
# byte  mode: VOCAB 258 (0 pad, 1 separator, 2..257 = byte values 0..255)
VOCAB, CTX, MAXQ, BYTE = 97, 128, 72, False


def configure(cfg):
    global VOCAB, CTX, MAXQ, BYTE
    CTX = int(cfg.get('CTX', 128))
    BYTE = bool(cfg.get('BYTE', False))
    VOCAB = 258 if BYTE else 97
    MAXQ = CTX * 9 // 16


# ------------------------------------------------------------------ letters
def encode(s):
    """str (or bytes in byte mode) -> token ids. No separators added except '\\n' in ascii mode."""
    if BYTE:
        b = s if isinstance(s, (bytes, bytearray)) else s.encode('latin-1')
        return [x + 2 for x in b]
    out = []
    for c in s:
        o = ord(c)
        if c == '\n':
            out.append(1)
        elif 32 <= o <= 126:
            out.append(o - 30)
        else:
            raise ValueError('character %r is outside ASCII 32..126 (use --bytes for other data)' % c)
    return out


def decode(ids):
    if BYTE:
        return bytes(i - 2 for i in ids if i > 1).decode('latin-1')
    return ''.join(chr(i + 30) for i in ids if i > 1)


def qa_ids(q, a):
    return encode(q) + [1] + encode(a) + [1]


# ------------------------------------------------------------------ model
def init(key, D=96, L=4, H=4, HID=256, CTX=128, BYTE=False):
    assert D % H == 0
    configure(dict(CTX=CTX, BYTE=BYTE))
    ks = jax.random.split(key, 2 + 6 * L)
    nrm = jax.random.normal
    p = {'emb': 0.05 * nrm(ks[0], (VOCAB, D)), 'pos': 0.05 * nrm(ks[1], (CTX, D)),
         'gf': jnp.ones(D), 'blocks': []}
    for i in range(L):
        k = ks[2 + 6 * i: 8 + 6 * i]
        sd, sh = 0.5 / math.sqrt(D), 0.5 / math.sqrt(HID)
        p['blocks'].append(dict(
            g1=jnp.ones(D), q=sd * nrm(k[0], (D, D)), k=sd * nrm(k[1], (D, D)),
            v=sd * nrm(k[2], (D, D)), o=sd * nrm(k[3], (D, D)), g2=jnp.ones(D),
            f1=sd * nrm(k[4], (HID, D)), f2=sh * nrm(k[5], (D, HID))))
    return p, dict(D=D, L=L, H=H, HID=HID, CTX=CTX, BYTE=BYTE)


def n_params(p):
    return sum(int(np.prod(a.shape)) for a in jax.tree_util.tree_leaves(p))


def rms(x, g):
    return x * jax.lax.rsqrt(jnp.mean(x * x, -1, keepdims=True) + 1e-5) * g


def forward(p, cfg, idx):
    """idx (B,T) -> logits (B,T,VOCAB). Same maths as tiny.c step()."""
    B, T = idx.shape
    D, H = cfg['D'], cfg['H']
    HD = D // H
    x = p['emb'][idx] + p['pos'][:T]
    mask = jnp.tril(jnp.ones((T, T), bool))
    for b in p['blocks']:
        h = rms(x, b['g1'])
        sp = lambda t: t.reshape(B, T, H, HD).transpose(0, 2, 1, 3)
        q, k, v = sp(h @ b['q'].T), sp(h @ b['k'].T), sp(h @ b['v'].T)
        att = jnp.where(mask, (q @ k.transpose(0, 1, 3, 2)) / math.sqrt(HD), -1e30)
        a = (jax.nn.softmax(att, -1) @ v).transpose(0, 2, 1, 3).reshape(B, T, D)
        x = x + a @ b['o'].T
        h = rms(x, b['g2'])
        x = x + jax.nn.relu(h @ b['f1'].T) @ b['f2'].T
    return rms(x, p['gf']) @ p['emb'].T


def loss_fn(p, cfg, x, m):
    logits = forward(p, cfg, x[:, :-1])
    lp = jax.nn.log_softmax(logits, -1)
    nll = -jnp.take_along_axis(lp, x[:, 1:, None], -1)[..., 0]
    w = m[:, 1:]
    return (nll * w).sum() / w.sum()


def decode_batch(p, cfg, qbuf, nq):
    """Greedy answers with a key/value cache. qbuf (B,CTX) question letters + newline
    at index nq; nq (B,). Returns predictions (CTX,B)."""
    B = qbuf.shape[0]
    D, H, L = cfg['D'], cfg['H'], cfg['L']
    HD = D // H
    T = CTX

    def body(carry, pos):
        kc, vc, last = carry
        tok = jnp.where(pos <= nq, qbuf[:, pos], last)
        x = p['emb'][tok] + p['pos'][pos]
        for l, b in enumerate(p['blocks']):
            h = rms(x, b['g1'])
            q = (h @ b['q'].T).reshape(B, H, HD)
            kc = kc.at[l, :, :, pos, :].set((h @ b['k'].T).reshape(B, H, HD))
            vc = vc.at[l, :, :, pos, :].set((h @ b['v'].T).reshape(B, H, HD))
            att = jnp.einsum('bhd,bhtd->bht', q, kc[l]) / math.sqrt(HD)
            att = jnp.where(jnp.arange(T)[None, None, :] <= pos, att, -1e30)
            a = jnp.einsum('bht,bhtd->bhd', jax.nn.softmax(att, -1), vc[l]).reshape(B, D)
            x = x + a @ b['o'].T
            h = rms(x, b['g2'])
            x = x + jax.nn.relu(h @ b['f1'].T) @ b['f2'].T
        pred = jnp.argmax(rms(x, p['gf']) @ p['emb'].T, -1)
        return (kc, vc, pred), pred

    kc = jnp.zeros((L, B, H, T, HD))
    vc = jnp.zeros((L, B, H, T, HD))
    (_, _, _), preds = jax.lax.scan(body, (kc, vc, jnp.zeros(B, jnp.int32)), jnp.arange(T - 1))
    return preds


_DEC = {}


def answer_many(p, cfg, qs, bs=64):
    key = json.dumps(cfg, sort_keys=True)
    if key not in _DEC:
        _DEC[key] = jax.jit(lambda pp, qb, nq: decode_batch(pp, cfg, qb, nq))
    fn = _DEC[key]
    out = {}
    uniq = list(dict.fromkeys(qs))
    for i in range(0, len(uniq), bs):
        grp = uniq[i:i + bs]
        n = len(grp)
        qb = np.zeros((bs, CTX), np.int32)
        nq = np.zeros(bs, np.int32)
        for j, q in enumerate(grp):
            ids = encode(q[:MAXQ]) + [1]
            qb[j, :len(ids)] = ids
            nq[j] = len(ids) - 1
        preds = np.asarray(fn(p, jnp.asarray(qb), jnp.asarray(nq)))
        for j, q in enumerate(grp):
            toks = []
            for pos in range(int(nq[j]), CTX - 1):
                t = int(preds[pos, j])
                if t <= 1:
                    break
                toks.append(t)
            out[q] = decode(toks)
    return out


# ------------------------------------------------------------------ weight file (TNY2)
def quantize_rows(w):
    w = np.asarray(w, np.float32)
    s = np.maximum(np.abs(w).max(1, keepdims=True) / 127.0, 1e-8)
    return np.clip(np.round(w / s), -127, 127).astype(np.int8), s[:, 0].astype('<f4')


def fake_quant(p):
    """The same weights rounded exactly as the exporter does (to test the int8 file)."""
    def rq(w):
        q, s = quantize_rows(w)
        return jnp.asarray(q.astype(np.float32) * s[:, None])
    out = {'emb': rq(p['emb']), 'pos': rq(p['pos']), 'gf': p['gf'], 'blocks': []}
    for b in p['blocks']:
        out['blocks'].append({k: (rq(v) if v.ndim == 2 else v) for k, v in b.items()})
    return out


def export_bin(p, cfg, path):
    with open(path, 'wb') as f:
        classic = cfg.get('CTX', 128) == 128 and not cfg.get('BYTE', False)
        if classic:                       # old TNY2 file: runs on the original DOS program too
            f.write(b'TNY2' + struct.pack('<4h', cfg['D'], cfg['L'], cfg['H'], cfg['HID']))
        else:                             # TNY3: adds window, symbol count and symbol mode
            f.write(b'TNY3' + struct.pack('<7h', cfg['D'], cfg['L'], cfg['H'], cfg['HID'],
                                          cfg['CTX'], 258 if cfg['BYTE'] else 97, 1 if cfg['BYTE'] else 0))

        def table(w):
            q, s = quantize_rows(w)
            for r in range(q.shape[0]):
                f.write(struct.pack('<f', float(s[r])))
                f.write(q[r].tobytes())

        def gains(g):
            f.write(np.asarray(g, '<f4').tobytes())

        table(p['emb']); table(p['pos'])
        for b in p['blocks']:
            gains(b['g1'])
            for n in 'qkvo':
                table(b[n])
            gains(b['g2']); table(b['f1']); table(b['f2'])
        gains(p['gf'])
    return os.path.getsize(path)


def load_bin(path):
    b = open(path, 'rb').read()
    assert b[:4] in (b'TNY2', b'TNY3'), 'not a TNY2/TNY3 file'
    D, L, H, HID = struct.unpack_from('<4h', b, 4)
    ctx, byte = 128, False
    off = [12]
    if b[:4] == b'TNY3':
        ctx, nv, mode = struct.unpack_from('<3h', b, 12)
        byte = mode == 1
        assert nv == (258 if byte else 97)
        off = [18]
    configure(dict(CTX=ctx, BYTE=byte))

    def table(r, c):
        w = np.empty((r, c), np.float32)
        for i in range(r):
            s = struct.unpack_from('<f', b, off[0])[0]
            w[i] = np.frombuffer(b, np.int8, c, off[0] + 4).astype(np.float32) * s
            off[0] += 4 + c
        return jnp.asarray(w)

    def gains():
        g = np.frombuffer(b, '<f4', D, off[0]).copy()
        off[0] += 4 * D
        return jnp.asarray(g)

    p = {'emb': table(VOCAB, D), 'pos': table(CTX, D), 'blocks': []}
    for _ in range(L):
        blk = {'g1': gains()}
        for n in 'qkvo':
            blk[n] = table(D, D)
        blk['g2'] = gains()
        blk['f1'] = table(HID, D)
        blk['f2'] = table(D, HID)
        p['blocks'].append(blk)
    p['gf'] = gains()
    assert off[0] == len(b), 'size mismatch'
    return p, dict(D=D, L=L, H=H, HID=HID, CTX=ctx, BYTE=byte)


def save_model(p, cfg, path):
    flat = {'cfg': np.array(json.dumps(cfg)), 'emb': np.asarray(p['emb']), 'pos': np.asarray(p['pos']),
            'gf': np.asarray(p['gf'])}
    for i, b in enumerate(p['blocks']):
        for k, v in b.items():
            flat['b%d_%s' % (i, k)] = np.asarray(v)
    np.savez(path, **flat)


def load_model(path):
    if path.lower().endswith('.bin'):
        return load_bin(path)
    z = np.load(path)
    cfg = json.loads(str(z['cfg']))
    cfg.setdefault('CTX', 128); cfg.setdefault('BYTE', False)
    configure(cfg)
    p = {'emb': jnp.asarray(z['emb']), 'pos': jnp.asarray(z['pos']), 'gf': jnp.asarray(z['gf']), 'blocks': []}
    for i in range(cfg['L']):
        p['blocks'].append({k: jnp.asarray(z['b%d_%s' % (i, k)]) for k in
                            ('g1', 'q', 'k', 'v', 'o', 'g2', 'f1', 'f2')})
    return p, cfg


# ------------------------------------------------------------------ tasks and data
def load_task(path):
    spec = importlib.util.spec_from_file_location('task', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def is_lm(task):
    return hasattr(task, 'sample_seq')


def check_task(task, n=3000, seed=0):
    rng = random.Random(seed)
    longest_q = longest = 0
    seen = set()
    for _ in range(n):
        if is_lm(task):
            line = task.sample_seq(rng)
            ids = [1] + encode(line) + [1]
            longest = max(longest, len(ids))
            seen.add(line if isinstance(line, str) else bytes(line))
        else:
            q, a = task.sample(rng)
            ids = qa_ids(q, a)
            longest_q = max(longest_q, len(q))
            longest = max(longest, len(ids))
            seen.add((q, a))
    if is_lm(task):
        print('sequence task ok: %d samples, %d distinct, longest %d symbols (window %d)' % (n, len(seen), longest, CTX))
        for name, items in task.score_sets().items():
            print('  score set %-18s %d lines' % (name, len(items)))
    else:
        print('task ok: %d samples, %d distinct, longest question %d (limit %d), longest q+a %d (limit %d)'
              % (n, len(seen), longest_q, MAXQ, longest, CTX))
        for name, items in task.test_sets().items():
            print('  test set %-18s %d items' % (name, len(items)))
    if longest_q > MAXQ or longest > CTX:
        print('  WARNING: examples over the limit are cut; shorten them or raise --ctx')


def batches(task, rng, bs):
    ex = []
    for _ in range(bs * 32):
        if is_lm(task):                       # sequence model: start marker, line, end marker; learn all of it
            ids = ([1] + encode(task.sample_seq(rng)) + [1])[:CTX]
            ex.append((ids, 1))
        else:
            q, a = task.sample(rng)
            ids = qa_ids(q[:MAXQ], a)[:CTX]
            ex.append((ids, 1 if getattr(task, 'LEARN_QUESTION', False) else len(q[:MAXQ]) + 1))
    ex.sort(key=lambda e: len(e[0]))
    chunks = [ex[i:i + bs] for i in range(0, len(ex), bs)]
    rng.shuffle(chunks)
    return chunks


def to_arrays(chunk):
    T = max(len(s) for s, _ in chunk)
    T = min(CTX, (T + 15) // 16 * 16)
    x = np.zeros((len(chunk), T), np.int32)
    m = np.zeros((len(chunk), T), np.float32)
    for i, (s, k) in enumerate(chunk):
        x[i, :len(s)] = s
        m[i, k:len(s)] = 1.0
    return jnp.asarray(x), jnp.asarray(m)


def surprise(p, cfg, lines, bs=64):
    """Per line: (mean bits, max bits, per-symbol bits). Same recipe as 'tiny -s' in C:
    [start] line [end], each symbol scored as -log2 P(symbol | earlier symbols)."""
    fwd = jax.jit(lambda pp, x: jax.nn.log_softmax(forward(pp, cfg, x), -1))
    out = [None] * len(lines)
    order = sorted(range(len(lines)), key=lambda i: len(lines[i]))
    for s0 in range(0, len(order), bs):
        idx = order[s0:s0 + bs]
        seqs = [([1] + encode(lines[i]) + [1])[:CTX] for i in idx]
        T = max(len(x) for x in seqs)
        T = min(CTX, (T + 15) // 16 * 16)
        x = np.zeros((len(seqs), T), np.int32)
        for r, sq in enumerate(seqs):
            x[r, :len(sq)] = sq
        lp = np.asarray(fwd(p, jnp.asarray(x[:, :-1])))
        for r, i in enumerate(idx):
            n = len(seqs[r])
            tgt = x[r, 1:n]
            bits = -lp[r, np.arange(n - 1), tgt] / math.log(2)
            out[i] = (float(bits.mean()), float(bits.max()), bits)
    return out


def auroc(neg, pos):
    """Probability a random anomaly scores higher than a random normal line (0.5 = coin flip)."""
    allv = sorted([(v, 0) for v in neg] + [(v, 1) for v in pos])
    rank_sum, i = 0.0, 0
    while i < len(allv):
        j = i
        while j < len(allv) and allv[j][0] == allv[i][0]:
            j += 1
        for k in range(i, j):
            if allv[k][1]:
                rank_sum += (i + j - 1) / 2 + 1
        i = j
    n1, n0 = len(pos), len(neg)
    return (rank_sum - n1 * (n1 + 1) / 2) / (n0 * n1)


def evaluate_lm(task, p, cfg, quant=True, show=0):
    pp = fake_quant(p) if quant else p
    sets = task.score_sets()
    res = {}
    base = None
    for name, lines in sets.items():
        sc = surprise(pp, cfg, lines)
        mean = [m for m, _, _ in sc]
        mx = [x for _, x, _ in sc]
        res[name] = (float(np.mean(mean)), float(np.mean(mx)), mean, mx, lines)
        if name == 'normal':
            base = res[name]
    print('%-22s %9s %9s   %s' % ('set', 'mean bits', 'max bits', 'AUROC vs normal (mean / max)'))
    for name, (m, x, mean, mx, lines) in res.items():
        if name == 'normal' or base is None:
            print('%-22s %9.3f %9.2f' % (name, m, x))
        else:
            print('%-22s %9.3f %9.2f   %.3f / %.3f' % (name, m, x, auroc(base[2], mean), auroc(base[3], mx)))
        if show and name != 'normal':
            for ln, mm in sorted(zip(lines, mean), key=lambda t: t[1])[:show]:
                print('     missed-ish (lowest scores): %.2f  %s' % (mm, ln))
    return res


def evaluate(task, p, cfg, quant=True, show=0):
    if is_lm(task):
        r = evaluate_lm(task, p, cfg, quant, show)
        return {k: v[0] for k, v in r.items()}
    pp = fake_quant(p) if quant else p
    correct = getattr(task, 'correct', lambda g, r: g.strip() == r.strip())
    res = {}
    for name, items in task.test_sets().items():
        ans = answer_many(pp, cfg, [q for q, _ in items])
        bad = [(q, ans[q], r) for q, r in items if not correct(ans[q], r)]
        res[name] = 1.0 - len(bad) / len(items)
        for q, g, r in bad[:show]:
            print('   x [%s] %s -> %s   (want: %s)' % (name, q, g, r))
    return res


def train(task, steps, out, cfg, resume=None, peak=2e-3, bs=64, log_every=100, eval_every=0, seed=0, snaps=(), snap_dir='snaps'):
    if resume:
        p, cfg = load_model(resume)
    else:
        p, cfg = init(jax.random.PRNGKey(seed), **cfg)
    print('model', cfg, 'parameters', n_params(p), flush=True)
    wd = jax.tree_util.tree_map(lambda a: 0.01 if a.ndim == 2 else 0.0, p)

    @jax.jit
    def step(p, m, v, t, lr, x, mask):
        loss, g = jax.value_and_grad(loss_fn)(p, cfg, x, mask)
        gn = jnp.sqrt(sum(jnp.sum(a * a) for a in jax.tree_util.tree_leaves(g)))
        sc = jnp.minimum(1.0, 1.0 / (gn + 1e-6))
        g = jax.tree_util.tree_map(lambda a: a * sc, g)
        b1, b2 = 0.9, 0.98
        m = jax.tree_util.tree_map(lambda m_, g_: b1 * m_ + (1 - b1) * g_, m, g)
        v = jax.tree_util.tree_map(lambda v_, g_: b2 * v_ + (1 - b2) * g_ * g_, v, g)
        t1 = t + 1.0
        p = jax.tree_util.tree_map(
            lambda p_, m_, v_, w_: p_ - lr * ((m_ / (1 - b1 ** t1)) / (jnp.sqrt(v_ / (1 - b2 ** t1)) + 1e-8) + w_ * p_),
            p, m, v, wd)
        return p, m, v, loss

    m = jax.tree_util.tree_map(jnp.zeros_like, p)
    v = jax.tree_util.tree_map(jnp.zeros_like, p)
    rng = random.Random(seed)
    pool, run, t0 = [], None, time.time()
    snaps = set(snaps)
    if snaps:
        os.makedirs(snap_dir, exist_ok=True)
        if 0 in snaps:
            save_model(p, cfg, os.path.join(snap_dir, 'step_00000.npz'))
    for s in range(steps):
        if not pool:
            pool = batches(task, rng, bs)
        x, mask = to_arrays(pool.pop())
        warm = min(1.0, (s + 1) / 200)
        lr = peak * warm * (0.03 + 0.97 * 0.5 * (1 + math.cos(math.pi * s / steps)))
        p, m, v, loss = step(p, m, v, float(s), lr, x, mask)
        run = float(loss) if run is None else 0.98 * run + 0.02 * float(loss)
        if (s + 1) in snaps:
            save_model(p, cfg, os.path.join(snap_dir, 'step_%05d.npz' % (s + 1)))
        if (s + 1) % log_every == 0:
            print('step %5d/%d  %5.0fs  lr %.5f  loss %.3f' % (s + 1, steps, time.time() - t0, lr, run), flush=True)
        if eval_every and (s + 1) % eval_every == 0:
            save_model(p, cfg, out)
            if is_lm(task):
                evaluate_lm(task, p, cfg)
            else:
                print('  EVAL', {k: round(100 * a, 1) for k, a in evaluate(task, p, cfg).items()}, flush=True)
    save_model(p, cfg, out)
    print('saved', out, '%.0fs' % (time.time() - t0), flush=True)
    return p, cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['check', 'train', 'eval', 'export', 'ask', 'score'])
    ap.add_argument('words', nargs='*')
    ap.add_argument('--task')
    ap.add_argument('--model')
    ap.add_argument('--out')
    ap.add_argument('--steps', type=int, default=4000)
    ap.add_argument('--bs', type=int, default=64)
    ap.add_argument('--lr', type=float, default=2e-3)
    ap.add_argument('--D', type=int, default=96)
    ap.add_argument('--L', type=int, default=4)
    ap.add_argument('--H', type=int, default=4)
    ap.add_argument('--HID', type=int, default=256)
    ap.add_argument('--ctx', type=int, default=128, help='window in symbols (stored in the model file)')
    ap.add_argument('--bytes', action='store_true', help='byte vocabulary (any data) instead of printable ASCII')
    ap.add_argument('--snaps', default='', help='comma list of steps to save a snapshot at (0 = untrained)')
    ap.add_argument('--snap-dir', default='snaps')
    ap.add_argument('--resume')
    ap.add_argument('--eval-every', type=int, default=0)
    ap.add_argument('--show', type=int, default=0)
    ap.add_argument('--float', action='store_true', help='evaluate without int8 rounding')
    a = ap.parse_args()
    configure(dict(CTX=a.ctx, BYTE=a.bytes))
    if a.cmd == 'check':
        check_task(load_task(a.task))
    elif a.cmd == 'train':
        train(load_task(a.task), a.steps, a.out, dict(D=a.D, L=a.L, H=a.H, HID=a.HID, CTX=a.ctx, BYTE=a.bytes),
              a.resume, a.lr, a.bs, eval_every=a.eval_every,
              snaps=[int(x) for x in a.snaps.split(',') if x], snap_dir=a.snap_dir)
    elif a.cmd == 'eval':
        p, cfg = load_model(a.model)
        task = load_task(a.task)
        if is_lm(task):
            evaluate_lm(task, p, cfg, quant=not a.float, show=a.show)
        else:
            for k, v in evaluate(task, p, cfg, quant=not a.float, show=a.show).items():
                print('%-20s %5.1f%%' % (k, 100 * v))
    elif a.cmd == 'score':                       # same output as:  tiny -m model -s < lines.txt
        p, cfg = load_model(a.model)
        lines = [l.rstrip('\r\n') for l in (open(a.words[0], encoding='latin-1') if a.words else sys.stdin)]
        for ln, (m, x, bits) in zip(lines, surprise(fake_quant(p), cfg, lines)):
            print('%.3f\t%.2f\t%d\t%s' % (m, x, len(bits), ln))
    elif a.cmd == 'export':
        p, cfg = load_model(a.model)
        print('wrote', a.out, export_bin(p, cfg, a.out), 'bytes')
    elif a.cmd == 'ask':
        p, cfg = load_model(a.model)
        for q in a.words:
            print(q, '->', answer_many(p, cfg, [q])[q])


if __name__ == '__main__':
    main()
