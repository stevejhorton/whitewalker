"""Set before running: H1: instrument seeds (freezer, mixer, printer) and person seeds (teacher, dancer) are separable (LOO nearest-mean acc > 0.8) with direction cos clearly < within-group agreement.
 H2: unsupervised sub-clustering of agent-like -er pairs (accident-filtered by base~word cos>0.22) yields a cluster dominated by instruments. I judge clusters by eye afterwards, noting what I see."""
import numpy as np
code = open('sufx.py').read().split("rows = []; D = {}")[0]; exec(code)
from sklearn.cluster import KMeans
people = 'teach sing play work paint farm swim fight build read run dance drive write bake ride hike'.split()
tools = 'freeze cook dry mix print scan open cut heat charge blend toast grind sweep staple time record'.split()
comp  = 'big small fast slow high low long short old young strong weak cold hot hard great large cheap light tall'.split()
pl = pairsby['er']
for t in 'GF':
    A = np.stack([V[t][vi[b]] for b,f in pl]); B = np.stack([V[t][vi[f]] for b,f in pl]); O = B-A; On = O/np.linalg.norm(O,axis=1)[:,None]
    ix = {b:i for i,(b,f) in enumerate(pl)}
    P = [ix[b] for b in people if b in ix]; T = [ix[b] for b in tools if b in ix]; C = [ix[b] for b in comp if b in ix]
    mp, mt = On[P].mean(0), On[T].mean(0)
    # LOO nearest mean, person vs tool
    ok = 0; n = 0
    for grp,lab in ((P,0),(T,1)):
        for i in grp:
            a = On[[j for j in P if j!=i]].mean(0); b = On[[j for j in T if j!=i]].mean(0); s = On[i]@a - On[i]@b; ok += (s>0)==(lab==0); n += 1
    print(t, 'n people', len(P), 'tools', len(T), '| cos(person dir, tool dir) %.2f | person agree %.2f tool agree %.2f | LOO person-vs-tool acc %.2f' % (mp@mt/np.linalg.norm(mp)/np.linalg.norm(mt), np.mean(On[P]@(mp/np.linalg.norm(mp))), np.mean(On[T]@(mt/np.linalg.norm(mt))), ok/n))
    cp = On[C].mean(0); print('   cos(tool dir, comparative dir) %.2f   cos(person dir, comparative dir) %.2f' % (mt@cp/np.linalg.norm(mt)/np.linalg.norm(cp), mp@cp/np.linalg.norm(mp)/np.linalg.norm(cp)))
    # unsupervised: agent-like by closeness to person/tool vs comparative direction, accident-filtered
    cs = np.array([A[i]@B[i] for i in range(len(pl))])
    agent_like = [i for i in range(len(pl)) if cs[i]>0.22 and On[i]@((mp+mt)/np.linalg.norm(mp+mt)) > On[i]@(cp/np.linalg.norm(cp))]
    print('   agent-like, filtered:', len(agent_like), 'of', len(pl))
    for k in (3,):
        km = KMeans(k, n_init=20, random_state=0).fit(On[agent_like]); 
        for c in range(k):
            mem = [pl[agent_like[j]][1] for j in range(len(agent_like)) if km.labels_[j]==c]; rng.shuffle(mem)
            print('   cluster', c, len(mem), mem[:16])
