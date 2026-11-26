"""A small, readable Tiny forward pass in numpy (no JAX), for teaching.
Same maths as tiny.c step(), but with float key/value caches, so numbers can differ from the C
program in the 3rd decimal. Loads TNY2/TNY3 files. Everything the model knows is in `W`."""
import struct
import numpy as np


def load(path):
    b = open(path, 'rb').read()
    magic = b[:4]
    assert magic in (b'TNY2', b'TNY3')
    D, L, H, HID = struct.unpack_from('<4h', b, 4)
    ctx, byte, off = 128, False, 12
    if magic == b'TNY3':
        ctx, nv, mode = struct.unpack_from('<3h', b, 12)
        byte, off = mode == 1, 18
    V = 258 if byte else 97
    pos = [off]

    def table(r, c):                      # int8 rows + one float scale per row -> floats
        w = np.empty((r, c), np.float32)
        for i in range(r):
            s = struct.unpack_from('<f', b, pos[0])[0]
            w[i] = np.frombuffer(b, np.int8, c, pos[0] + 4) * s
            pos[0] += 4 + c
        return w

    def gains():
        g = np.frombuffer(b, '<f4', D, pos[0]).copy()
        pos[0] += 4 * D
        return g

    W = dict(D=D, L=L, H=H, HID=HID, ctx=ctx, byte=byte, V=V)
    W['emb'], W['pos'] = table(V, D), table(ctx, D)
    W['blocks'] = []
    for _ in range(L):
        blk = dict(g1=gains())
        for n in 'qkvo':
            blk[n] = table(D, D)
        blk['g2'] = gains()
        blk['f1'] = table(HID, D)
        blk['f2'] = table(D, HID)
        W['blocks'].append(blk)
    W['gf'] = gains()
    return W


def tok(W, ch):      return ord(ch) + 2 if W['byte'] else ord(ch) - 30
def char(W, t):      return chr(t - 2) if W['byte'] else chr(t + 30)
def show(W, t):      return '<end>' if t == 1 else '<pad>' if t == 0 else char(W, t)


def rmsnorm(x, g):
    return x / np.sqrt(np.mean(x * x) + 1e-5) * g


def softmax(z):
    e = np.exp(z - z.max())
    return e / e.sum()


class Run:
    """Feeds one token at a time, keeping keys/values of earlier tokens, and records what happened."""

    def __init__(self, W):
        self.W = W
        self.k = [[] for _ in range(W['L'])]
        self.v = [[] for _ in range(W['L'])]
        self.n = 0

    def step(self, t, trace=None):
        W, D, H = self.W, self.W['D'], self.W['H']
        HD = D // H
        p = self.n
        x = W['emb'][t] + W['pos'][p]
        if trace is not None:
            trace['emb'], trace['pos'], trace['x0'] = W['emb'][t].copy(), W['pos'][p].copy(), x.copy()
            trace['layers'] = []
        for l, b in enumerate(W['blocks']):
            h = rmsnorm(x, b['g1'])
            q = b['q'] @ h
            self.k[l].append(b['k'] @ h)
            self.v[l].append(b['v'] @ h)
            K, V = np.array(self.k[l]), np.array(self.v[l])          # (p+1, D)
            att = np.zeros((H, p + 1), np.float32)
            out = np.zeros(D, np.float32)
            for hh in range(H):
                sl = slice(hh * HD, (hh + 1) * HD)
                a = softmax(K[:, sl] @ q[sl] / np.sqrt(HD))
                att[hh] = a
                out[sl] = a @ V[:, sl]
            attn_delta = b['o'] @ out
            x_mid = x + attn_delta
            h2 = rmsnorm(x_mid, b['g2'])
            pre = b['f1'] @ h2
            act = np.maximum(pre, 0)
            mlp_delta = b['f2'] @ act
            x_new = x_mid + mlp_delta
            if trace is not None:
                trace['layers'].append(dict(att=att, attn_delta=attn_delta, mlp_active=int((pre > 0).sum()),
                                            mlp_delta=mlp_delta, x_in=x.copy(), x_out=x_new.copy()))
            x = x_new
        scores = W['emb'] @ rmsnorm(x, W['gf'])
        if trace is not None:
            trace['scores'] = scores
        self.n += 1
        return scores


def answer(W, question, trace_last=False, max_len=None):
    """Greedy answer. Returns (text, trace of the step that picks the FIRST answer letter, steps list)."""
    r = Run(W)
    max_len = max_len or W['ctx']
    toks = [tok(W, c) for c in question]
    first = None
    for t in toks:
        r.step(t)
    first = {}
    scores = r.step(1, trace=first)         # the end-of-question marker: its output is the first answer letter
    out, steps = [], []
    while r.n < max_len:
        t = int(np.argmax(scores))
        pr = softmax(scores)
        steps.append((show(W, t), float(pr[t])))
        if t <= 1:
            break
        out.append(char(W, t))
        scores = r.step(t)
    return ''.join(out), first, steps
