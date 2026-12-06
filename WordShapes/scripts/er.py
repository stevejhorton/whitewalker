"""Set before running:
 H1: agent seeds (teacher, dancer) and comparative seeds (bigger, colder) form two directions with cos between them clearly below the within-group agreement.
 H2: unsupervised 2-means on all -er offsets recovers my seed labels well above 50%.
 H3: using the matching sub-direction predicts the derived word better (top-10) than the mixed -er direction.
Seeds written now, before any clustering."""
import numpy as np
code = open('sufx.py').read().split("rows = []; D = {}")[0]; exec(code)
from sklearn.cluster import KMeans
agent = 'teach sing play work paint farm swim fight build read run speak dance drive write bake ride hike rule use'.split()
comp  = 'big small fast slow high low long short old young strong weak cold hot hard great large cheap light tall'.split()
pl = pairsby['er']; bs = [b for b,f in pl]
lab = {}
for b,f in pl:
    if b in agent: lab[b]=0
    elif b in comp: lab[b]=1
print('seeds found: agent', sum(v==0 for v in lab.values()), 'comp', sum(v==1 for v in lab.values()))
for t in 'GF':
    A = np.stack([V[t][vi[b]] for b,f in pl]); B = np.stack([V[t][vi[f]] for b,f in pl]); O = B-A; Ln = np.linalg.norm(O,axis=1); On = O/Ln[:,None]
    ia = [i for i,(b,f) in enumerate(pl) if lab.get(b)==0]; ic = [i for i,(b,f) in enumerate(pl) if lab.get(b)==1]
    ma = On[ia].mean(0); mc = On[ic].mean(0); na, nc = np.linalg.norm(ma), np.linalg.norm(mc)
    print(t, 'agent agree %.2f comp agree %.2f | cos(agent dir, comp dir) %.2f | mixed -er agree %.2f' % (np.mean(On[ia]@(ma/na)), np.mean(On[ic]@(mc/nc)), (ma/na)@(mc/nc), np.mean(On@(On.mean(0)/np.linalg.norm(On.mean(0))))))
    km = KMeans(2, n_init=20, random_state=0).fit(On); c = km.labels_
    seeds = ia+ic; y = np.array([0]*len(ia)+[1]*len(ic)); pred = c[seeds]; acc = max(np.mean(pred==y), np.mean(pred!=y))
    print('  2-means vs my seeds: accuracy %.2f (chance 0.50), cluster sizes %s' % (acc, np.bincount(c)))
    ag_cl = np.bincount(c[ia]).argmax()
    for k in (0,1):
        mem = [pl[i][1] for i in range(len(pl)) if c[i]==k]; rng.shuffle(mem); print('  cluster', k, '(agent-like)' if k==ag_cl else '(comparative-like)', mem[:14])
    # generative test on seeds, LOO
    for nm,idxs,own in (('agent',ia,ma),('comp',ic,mc)):
        h_own=h_mix=h_oth=0
        oth = mc if nm=='agent' else ma
        mix_tot = On.sum(0)
        for i in idxs:
            for tag,tot in (('own',On[idxs].sum(0)-On[i]),('mix',mix_tot-On[i]),('oth',(On[ic].sum(0) if nm=='agent' else On[ia].sum(0)))):
                d = tot/np.linalg.norm(tot); q = A[i]+Ln.mean()*d; q/=np.linalg.norm(q); s = V[t]@q; s[vi[pl[i][0]]]=-9
                hit = vi[pl[i][1]] in np.argpartition(-s,10)[:10]
                if tag=='own': h_own+=hit
                elif tag=='mix': h_mix+=hit
                else: h_oth+=hit
        print('  top10 for %s seeds (n=%d): own sub-direction %.2f | mixed -er %.2f | the OTHER sub-direction %.2f' % (nm,len(idxs),h_own/len(idxs),h_mix/len(idxs),h_oth/len(idxs)))
