"""Atom vs molecule. Set before running:
 H1: true compounds (firefly) have vector closer to v(a)+v(b) than accidental splits (carpet=car+pet), and both beat random pairs.
 H2: the score agrees across the two models.
Parts must be real words in vocab; hand-picked lists written before looking at scores."""
import numpy as np
src = open('library.py').read().split("pairs = json.load")[0]; exec(src)
true = 'fire fly,sun flower,book shelf,tooth brush,snow ball,foot ball,rain bow,air plane,bath room,head ache,moon light,rain coat,sun light,note book,home work,class room,birth day,black board,water fall,door bell,eye brow,finger nail,sea shell,star fish,tooth paste,hair cut,life time,play ground,sand box,bed room,cup cake,pop corn,hand bag,news paper,wood pecker,sail boat,fire place,back yard,day light,sun rise'.split(',')
acc = 'car pet,ham mer,bar gain,sand al,car go,man age,fat her,mot her,car ton,cat tle,pig ment,win dow,pan ic,can on,ten ant,pen guin,bat tery,tab let,cart oon,hat red,pin ion,dam age,pea nut,ant ler,ear ly,hear t,gar den,bas ket'.split(',')
def sc(X, idx, mu, P, a, b):
    c = vec(X, idx, mu, P, a+b); va = vec(X, idx, mu, P, a); vb = vec(X, idx, mu, P, b)
    if any(x is None for x in (c, va, vb)): return None
    s = va + vb; s /= np.linalg.norm(s); return float(c @ s)
pool = common[:3000]
def run(lst):
    g, f = [], []
    for t in lst:
        a, b = t.split()
        x, y = sc(G, gi, muG, PG, a, b), sc(F, fi, muF, PF, a, b)
        if x is not None and y is not None: g.append(x); f.append(y)
    return np.array(g), np.array(f)
tg, tf = run(true); ag, af = run(acc)
rg = []; rf = []
for _ in range(400):
    c = vec(G, gi, muG, PG, true[rng.integers(len(true))].replace(' ', ''))
    if c is None: continue
    a, b = rng.choice(pool, 2)
    va, vb = vec(G, gi, muG, PG, a), vec(G, gi, muG, PG, b); s = va+vb; rg.append(float(c @ (s/np.linalg.norm(s))))
    cf = vec(F, fi, muF, PF, true[rng.integers(len(true))].replace(' ', '')); 
    va, vb = vec(F, fi, muF, PF, a), vec(F, fi, muF, PF, b); s = va+vb
    if cf is not None: rf.append(float(cf @ (s/np.linalg.norm(s))))
print('n true', len(tg), 'n accidental', len(ag))
print('GloVe : true %.2f  accidental %.2f  random %.2f' % (tg.mean(), ag.mean(), np.mean(rg)))
print('fastT : true %.2f  accidental %.2f  random %.2f' % (tf.mean(), af.mean(), np.mean(rf)))
print('true>accidental frac (G,F):', np.mean([x>y for x in tg for y in ag]).round(2), np.mean([x>y for x in tf for y in af]).round(2))
print('cross-model corr of score (true+acc):', np.corrcoef(np.r_[tg,ag], np.r_[tf,af])[0,1].round(2))
for nm, l in (('true', true), ('acc', acc)):
    out = []
    for t in l:
        a, b = t.split(); x = sc(G,gi,muG,PG,a,b); y = sc(F,fi,muF,PF,a,b)
        if x is not None and y is not None: out.append((round((x+y)/2,2), a+b))
    out.sort(); print(nm, 'lowest', out[:4], 'highest', out[-4:])
# wood star
base = 'wood'; ext = [w for w in common if w != base and (w.startswith(base) or w.endswith(base))]
print('wood extensions in vocab:', ext[:30])
print('--- corrected: peanut moved out of accidental (pea+nut is a true compound; my list error) ---')
acc2 = [t for t in acc if t != 'pea nut']; ag2, af2 = run(acc2); tg2, tf2 = run(true + ['pea nut'])
print('G true %.2f acc %.2f | F true %.2f acc %.2f' % (tg2.mean(), ag2.mean(), tf2.mean(), af2.mean()))
print('true>acc frac:', np.mean([x>y for x in tg2 for y in ag2]).round(2), np.mean([x>y for x in tf2 for y in af2]).round(2))
# wood star over full 50k vocab, both models
ws = [w for w in gi if w in fi and w.isalpha() and w!='wood' and (w.startswith('wood') or w.endswith('wood')) and len(w)<=14]
print(len(ws), ws[:40])
for tag,(X,idx,mu,P) in (('G',(G,gi,muG,PG)),('F',(F,fi,muF,PF))):
    b = vec(X,idx,mu,P,'wood'); offs = {w: vec(X,idx,mu,P,w)-b for w in ws}
    offs = {w:o/np.linalg.norm(o) for w,o in offs.items()}
    L = list(offs); M = np.stack([offs[w] for w in L]); C = M@M.T
    print(tag,'mean pairwise cos of wood->x offsets %.2f'%((C.sum()-len(L))/(len(L)*(len(L)-1))))
    print(' nearest to wood:', sorted(ws, key=lambda w:-float(vec(X,idx,mu,P,w)@b))[:8])
