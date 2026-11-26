#!/usr/bin/env python3
"""Follow ONE letter through the network with real numbers.
   python3 walkthrough.py [--model ../tiny21_port/TINY.BIN] [--q "what is the capital of peru"]
Prints markdown. The traced step is the one that produces the FIRST letter of the answer."""
import argparse
import numpy as np
import minitiny as m

ap = argparse.ArgumentParser()
ap.add_argument('--model', default='../tiny21_port/TINY.BIN')
ap.add_argument('--q', default='what is the capital of peru')
a = ap.parse_args()
W = m.load(a.model)
text, tr, steps = m.answer(W, a.q)
D, H, L = W['D'], W['H'], W['L']
n = len(a.q) + 1                                    # positions 0..n-1: question letters then <end>
labels = list(a.q) + ['<end>']
f = lambda v, k=6: ' '.join('%+.2f' % x for x in v[:k])
nrm = lambda v: float(np.sqrt(np.mean(v * v)))

P = print
P('# One letter through Tiny\n')
P('Question: `%s`   Model answer: `%s`\n' % (a.q, text))
P('The network was never given the answer. It gets the question one character at a time, then the '
  '`<end>` marker, and the output of that last step is a score for every possible next character. '
  'This page traces that last step: how it picks **`%s`**, the first letter of the answer.\n' % steps[0][0])
P('Size: %d layers, %d numbers per character (width), %d attention heads, %d units in each layer\'s '
  'little network. Every weight is one byte.\n' % (L, D, H, W['HID']))

P('## 1. Letters become numbers\n')
P('Each character has a token id (its position in a 97-symbol alphabet). The network owns a table with one row of '
  '%d numbers per symbol: the **embedding**. A second table gives each *position* its own row, so it knows order.\n' % D)
P('| pos | char | token id |')
P('|---|---|---|')
for i, c in enumerate(labels[-6:], start=n - 6):
    t = 1 if c == '<end>' else m.tok(W, c)
    P('| %d | `%s` | %d |' % (i, c, t))
P('\n(last six of %d positions shown)\n' % n)
P('For the traced step the token is `<end>` at position %d. First %d of its %d embedding numbers:\n' % (n - 1, 6, D))
P('```\nembedding  %s ...\nposition   %s ...\nsum (x)    %s ...\n```\n' % (f(tr['emb']), f(tr['pos']), f(tr['x0'])))
P('The sum `x` is the network\'s working picture of "end-of-question at position %d". Its typical size (RMS) is %.2f.\n' % (n - 1, nrm(tr['x0'])))

for l, ly in enumerate(tr['layers']):
    P('## %d. Layer %d of %d\n' % (l + 2, l + 1, L))
    P('**Attention: look back at earlier letters.** Each of the %d heads decides how much to listen to each earlier '
      'character (weights sum to 1). Top three per head:\n' % H)
    P('| head | strongest | 2nd | 3rd |')
    P('|---|---|---|---|')
    for h in range(H):
        order = np.argsort(-ly['att'][h])[:3]
        cells = ['`%s` @%d  %.0f%%' % (labels[i], i, 100 * ly['att'][h][i]) for i in order]
        P('| %d | %s |' % (h, ' | '.join(cells)))
    P('\nThe heads pull information from those letters and add it to `x` (size of the change: %.2f, against %.2f for `x` itself).\n'
      % (nrm(ly['attn_delta']), nrm(ly['x_in'])))
    P('**The little network: think about it.** %d of %d units switched on (the rest were clipped to zero by the ReLU). '
      'Their combined push on `x` has size %.2f.\n' % (ly['mlp_active'], W['HID'], nrm(ly['mlp_delta'])))
    P('After the layer: first numbers of `x`  %s ...\n' % f(ly['x_out']))

P('## %d. Scores for the next letter\n' % (L + 2))
P('The final `x` is compared with every row of the embedding table (the same table that turned letters into numbers, '
  'used backwards). A higher score means that letter fits better as the next one. Softmax turns scores into probabilities.\n')
sc = tr['scores']
pr = np.exp(sc - sc.max()); pr /= pr.sum()
P('| rank | letter | score | probability |')
P('|---|---|---|---|')
for r, t in enumerate(np.argsort(-sc)[:6]):
    P('| %d | `%s` | %.2f | %.1f%% |' % (r + 1, m.show(W, int(t)), sc[t], 100 * pr[t]))
P('\nThe winner is appended to the text and the whole process runs again for the next letter. '
  'Letter by letter, with the model\'s confidence at each:\n')
P('| ' + ' | '.join('`%s`' % c for c, _ in steps) + ' |')
P('|' + '---|' * len(steps))
P('| ' + ' | '.join('%.0f%%' % (100 * p) for _, p in steps) + ' |')
P('\nThat is all a language model does: score every possible next character, pick one, repeat. '
  'Bigger models have more layers, more width and longer memory, but the loop is the same.')
