#!/usr/bin/env python3
"""Watch a model learn: ask the same questions of snapshots saved during training.
   cd ../training && python3 tinytrain.py train --task tasks/teach_qa.py --steps 2500 --out teach.npz \
        --snaps 0,25,50,100,200,400,800,1500,2500 --snap-dir snaps
   cd ../teaching && python3 watch_it_learn.py ../training/snaps ../training/tasks/teach_qa.py > LEARNING.md
Needs JAX (the trainer). Accuracy columns use the task's held-out sets and int8-rounded weights."""
import glob, os, sys, importlib.util
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'training'))
import tinytrain as tt

snapdir, taskpath = sys.argv[1], sys.argv[2]
task = tt.load_task(taskpath)
probes = list(getattr(task, 'PROBES', []))
notes = getattr(task, 'PROBE_NOTES', {})
files = sorted(glob.glob(os.path.join(snapdir, 'step_*.npz')))
rows, acc = [], []
for f in files:
    step = int(os.path.basename(f)[5:10])
    p, cfg = tt.load_model(f)
    ans = tt.answer_many(tt.fake_quant(p), cfg, probes)
    rows.append((step, [ans[q] for q in probes]))
    acc.append((step, tt.evaluate(task, p, cfg)))
names = list(acc[0][1])
P = print
P('# Watching Tiny learn\n')
P('The same network, saved at several points during training. Step 0 is the untrained network (random numbers). '
  'Each question is asked fresh at every checkpoint; nothing else changes.\n')
for i, q in enumerate(probes):
    P('**`%s`**%s\n' % (q, ('  *(%s)*' % notes[q]) if q in notes else ''))
    P('| training step | the network says |')
    P('|---|---|')
    for step, outs in rows:
        o = outs[i].replace('|', '\\|') or '(nothing)'
        P('| %d | `%s` |' % (step, o))
    P('')
P('## Accuracy on held-out questions\n')
P('Exact-match share of each test set, at each checkpoint. "seen" sets reuse wording or number pairs that appear in '
  'training; "new_phrasing" and "unseen_pairs" use wording or number pairs that never appeared. '
  'The gap between them is the difference between memorising and generalising.\n')
P('| step | ' + ' | '.join(names) + ' |')
P('|---|' + '---|' * len(names))
for step, a in acc:
    P('| %d | ' % step + ' | '.join('%.0f%%' % (100 * a[n]) for n in names) + ' |')
