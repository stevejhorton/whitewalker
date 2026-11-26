#!/usr/bin/env python3
"""Build a self-contained HTML page of attention heatmaps (layer x head) for a few questions.
   python3 attention_view.py [--model ../tiny21_port/TINY.BIN] [--out attention.html] [questions ...]
Row = the character being read at that moment (and the letter the model predicts next);
column = an earlier character it can look at. Brighter = more attention. Open in any browser."""
import argparse, json
import numpy as np
import minitiny as m

DEFAULT = ['what is the capital of peru', 'is a whale a fish', 'what is 7 times 8', 'which country borders spain',
           'what comes after friday']

ap = argparse.ArgumentParser()
ap.add_argument('questions', nargs='*')
ap.add_argument('--model', default='../tiny21_port/TINY.BIN')
ap.add_argument('--out', default='attention.html')
a = ap.parse_args()
W = m.load(a.model)
L, H = W['L'], W['H']
items = []
for q in (a.questions or DEFAULT):
    text, _, _ = m.answer(W, q)
    seq = [m.tok(W, c) for c in q] + [1] + [m.tok(W, c) for c in text] + [1]
    r = m.Run(W)
    att = [[np.zeros((len(seq), len(seq))) for _ in range(H)] for _ in range(L)]
    for p, t in enumerate(seq):
        tr = {}
        r.step(t, trace=tr)
        for l in range(L):
            for h in range(H):
                att[l][h][p, :p + 1] = tr['layers'][l]['att'][h]
    items.append(dict(q=q, answer=text, labels=[m.show(W, t) for t in seq], nq=len(q) + 1,
                      att=[[np.round(att[l][h], 2).tolist() for h in range(H)] for l in range(L)]))
html = open('attention_template.html').read().replace('/*DATA*/', json.dumps(items)).replace('/*LH*/', json.dumps([L, H]))
open(a.out, 'w').write(html)
print('wrote', a.out, len(html) // 1024, 'KB')
