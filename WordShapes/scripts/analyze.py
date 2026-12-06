import json, glob, numpy as np
runs = {}
for f in glob.glob('runs/*.json'):
    r = json.load(open(f)); runs[(r['cond'], r['seed'])] = r
conds = [c for c in 'RGFSCPM' if any(k[0] == c for k in runs)]
seeds = sorted({k[1] for k in runs if all((c, k[1]) in runs for c in conds)})
print("complete seeds:", seeds, " conditions:", conds)
cv = lambda c, s: dict(runs[(c, s)]['curve'])
chk = [100, 300, 500, 1000]
names = {'R': 'random', 'G': 'GloVe', 'F': 'fastText', 'S': 'scrambled GloVe', 'C': 'shared structure only', 'P': 'shape, rotated to random', 'M': 'random, nudged to shape'}

print("\nvalidation loss (nats/token), mean +- sd over seeds")
print("%-24s" % "start" + "".join("%14s" % f"step {s}" for s in chk) + "%14s" % "test @1000")
for c in conds:
    row = "%-24s" % names[c]
    for s in chk:
        x = np.array([cv(c, sd)[s] for sd in seeds]); row += "%14s" % f"{x.mean():.3f}±{x.std():.3f}"
    t = np.array([runs[(c, sd)]['test'] for sd in seeds]); row += "%14s" % f"{t.mean():.3f}±{t.std():.3f}"
    print(row)

print("\npaired difference vs random (negative = better), per seed then mean")
for c in conds:
    if c == 'R': continue
    row = "%-24s" % names[c]
    for s in chk:
        dd = np.array([cv(c, sd)[s] - cv('R', sd)[s] for sd in seeds])
        row += "%20s" % (" ".join(f"{x:+.2f}" for x in dd) + f" | {dd.mean():+.3f}")
    print(row)

def steps_to(curve, target):
    pts = sorted(curve.items())
    for (s0, l0), (s1, l1) in zip(pts, pts[1:]):
        if l1 <= target:
            return s0 + (s1 - s0) * (l0 - target) / (l0 - l1 + 1e-12)
    return float('inf')
print("\nsteps needed to reach each seed's own random-start step-500 loss")
for c in conds:
    st = [steps_to(cv(c, sd), cv('R', sd)[500]) for sd in seeds]
    print("%-24s" % names[c], " ".join("%7.0f" % x for x in st), " | mean %.0f" % np.mean(st))
