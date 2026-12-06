import numpy as np, json
src = open('library.py').read().split("pairs = json.load")[0]; exec(src)
allw = [w for w in gi if w in fi and w.isalpha() and w.islower()]
S = set(allw); bases = [w for w in common[:3000] if len(w) >= 3]
pairs = [(b, w) for b in bases for w in allw if w != b and w.startswith(b) and 1 <= len(w)-len(b) <= 6]
print(len(pairs), 'pairs from', len(set(p[0] for p in pairs)), 'bases')
rng2 = np.random.default_rng(7); idx = rng2.choice(len(pairs), 80, replace=False)
sample = [pairs[i] for i in idx]
json.dump(pairs, open('ext_pairs.json','w')); json.dump(sample, open('ext_sample.json','w'))
print(' '.join(f'{a}>{b}' for a,b in sample))
