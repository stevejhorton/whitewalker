"""Set before running (thresholds fixed now, from earlier group means, not tuned on the labelled sample):
 rule: real extension = cos(base,w)>0.22 AND ( ext is a known suffix with offset alignment>0.25  OR  ext is a word with sum-score cos(w, v(base)+v(ext))>0.30 ).
 H1: cart/cargo/caravan/carousel get rejected, cars/carriage/wooden kept; labelled-sample accuracy does not drop.
 H2: a base's 30 nearest neighbours contain its own extensions far more often than chance, most for rich families."""
import numpy as np, json, collections
src = open('library.py').read().split("pairs = json.load")[0]; exec(src)
pairs = json.load(open('ext_pairs.json')); sample = json.load(open('ext_sample.json'))
exec(open('score.py').read().split("def auc")[0].split("sample = json.load")[1].split('\n',1)[1])  # gets Fz, lab
S = set(w for w in gi if w in fi and w.isalpha() and w.islower())
suf = ['s','es','ed','ing','er','ers','ly','ness','y','en','ion','al','ful','less','ment','ish','able']
M = {'G':(G,gi,muG,PG),'F':(F,fi,muF,PF)}
def v(t,w): X,i,m,P = M[t]; return vec(X,i,m,P,w)
# suffix directions from bases NOT in the labelled sample
smp = set(a for a,b in sample); sd = {}
for e in suf:
    bs = [w for w in common[:4000] if w+e in S and w not in smp][:200]
    if len(bs) < 15: continue
    for t in 'GF':
        o = np.stack([v(t,b+e)-v(t,b) for b in bs]); o /= np.linalg.norm(o,axis=1)[:,None]; m = o.mean(0); sd[(t,e)] = m/np.linalg.norm(m)
known = sorted(set(e for _,e in sd)); print('suffixes with direction:', known)
def judge(a, b):
    cs = np.mean([v(t,a)@v(t,b) for t in 'GF'])
    if cs <= 0.22: return False, 'far'
    e = b[len(a):]
    if e in known:
        al = np.mean([((v(t,b)-v(t,a))/np.linalg.norm(v(t,b)-v(t,a)))@sd[(t,e)] for t in 'GF'])
        return al > 0.25, 'suffix %.2f'%al
    if e in S and len(e)>=2:
        sm = []
        for t in 'GF':
            s_ = v(t,a)+v(t,e); sm.append(v(t,b)@(s_/np.linalg.norm(s_)))
        return np.mean(sm) > 0.30, 'part %.2f'%np.mean(sm)
    return False, 'no-rule'
y = np.array(lab); old = np.array([np.mean([v(t,a)@v(t,b) for t in 'GF'])>0.22 for a,b in sample])
res = [judge(a,b) for a,b in sample]; new = np.array([r[0] for r in res])
print('labelled sample: cos-only acc %.2f | filtered acc %.2f' % (np.mean(old==(y==1)), np.mean(new==(y==1))))
print('  filtered: kept-true %.2f, accidents let through %.2f' % (np.mean(new[y==1]), np.mean(new[y==0])))
print('  rejected-but-true:', [f'{a}>{b}({r[1]})' for (a,b),r,l in zip(sample,res,lab) if l==1 and not r[0]])
print('  accepted-but-accident:', [f'{a}>{b}({r[1]})' for (a,b),r,l in zip(sample,res,lab) if l==0 and r[0]])
for t_ in ['car>cars','car>cart','car>cargo','car>caravan','car>carousel','car>carriage','wood>wooden','wood>woodland','wood>woodpecker','air>airport','pay>payment','water>waterfall','art>artist']:
    a,b = t_.split('>'); print(' ',t_, judge(a,b))
# H2 neighbour test
print('--- neighbours ---')
voc = [w for w in gi if w in fi and w.isalpha() and w.islower()]
VG = np.stack([v('G',w) for w in voc]); VF = np.stack([v('F',w) for w in voc]); VV = (VG+VF)/2; VV /= np.linalg.norm(VV,axis=1)[:,None]
vi = {w:i for i,w in enumerate(voc)}
fams = collections.defaultdict(list)
for a,b in pairs:
    if judge(a,b)[0]: fams[a].append(b)
rows = []
for a,l in fams.items():
    ext_all = [w for w in voc if w!=a and w.startswith(a)]
    if len(ext_all) < 6: continue
    nn = np.argsort(-(VV@VV[vi[a]]))[1:31]; hit = sum(voc[j].startswith(a) for j in nn)
    chance = 30*len(ext_all)/len(voc); rows.append((len(l), a, hit, chance))
rows.sort(reverse=True)
print('rich families (true ext, base, hits in 30 nn, chance):'); [print(' ',r[0],r[1],r[2],'%.2f'%r[3]) for r in rows[:8]]
big = [r for r in rows if r[0]>=6]; small = [r for r in rows if r[0]<=2]
print('mean hits in 30nn: rich(>=6 true ext) %.1f (n=%d)  poor(<=2) %.1f (n=%d)  chance ~%.1f' % (np.mean([r[2] for r in big]), len(big), np.mean([r[2] for r in small]), len(small), np.mean([r[3] for r in rows])))
