import numpy as np, json, collections
src = open('library.py').read().split("pairs = json.load")[0]; exec(src)
pairs = json.load(open('ext_pairs.json')); T = 0.22
fam = collections.defaultdict(lambda: {'t':[], 'a':[]})
for a,b in pairs:
    g = vec(G,gi,muG,PG,a)@vec(G,gi,muG,PG,b); f = vec(F,fi,muF,PF,a)@vec(F,fi,muF,PF,b); s=(g+f)/2
    fam[a]['t' if s>T else 'a'].append((b, round(float(s),2)))
tot_t = sum(len(v['t']) for v in fam.values()); tot_a = sum(len(v['a']) for v in fam.values())
print('pairs', tot_t+tot_a, 'true-like', tot_t, 'accident-like', tot_a)
big = sorted(fam.items(), key=lambda kv: -len(kv[1]['t']))[:8]
for k,v in big: print('FAMILY', k, len(v['t']), [w for w,_ in sorted(v['t'], key=lambda x:-x[1])[:7]])
atoms = [(k, len(v['a'])) for k,v in fam.items() if len(v['t'])==0 and len(v['a'])>=4]
atoms.sort(key=lambda x:-x[1]); print('bases with only accident extensions:', atoms[:14])
mix = sorted([(k,len(v['t']),len(v['a'])) for k,v in fam.items() if len(v['t'])>=3 and len(v['a'])>=3], key=lambda x:-(x[1]+x[2]))[:6]
print('mixed (true,accident):', mix)
for k in ['wood','car','water','man']:
    if k in fam: print(k, 'TRUE', [w for w,_ in sorted(fam[k]['t'],key=lambda x:-x[1])[:8]], 'ACC', [w for w,_ in fam[k]['a'][:8]])
