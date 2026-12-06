import numpy as np, io, contextlib, json
buf = io.StringIO()
with contextlib.redirect_stdout(buf): exec(open('xling6.py').read())
d0 = json.load(open('xling_view2.json')); spokes = d0['spokes']
for w in ('ice','bear'):
    for lang in ('es','fr','de'):
        C,items,rank,anc = LANG[lang]; en=[x[0] for x in items]; fr_=[x[1] for x in items]; an=[en[i] for i in anc]
        EE = np.stack([x[3] for x in items]); EE/=np.linalg.norm(EE,axis=1)[:,None]; FF = np.stack([x[4] for x in items]); SE = EE@EE[anc].T; SF = FF@FF[anc].T
        i = en.index(w); keep = list(range(len(anc)))
        z = lambda v: (v-v.mean())/v.std(); zE = dict(zip(an, z(SE[i]))); zF = dict(zip(an, z(SF[i]))); top = np.argsort(-C[i])[:3]
        d0['words'].setdefault(w, {})[lang] = {'tr': fr_[i], 'rank': int(rank[i]), 'corr': round(float(C[i,i]),2), 'n': len(en), 'picks': [fr_[j] for j in top], 'en': [round(float(zE.get(s,0)),2) for s in spokes], 'fo': [round(float(zF.get(s,0)),2) for s in spokes]}
        print(w, lang, fr_[i], 'rank', rank[i], 'of', len(en), 'corr', round(float(C[i,i]),2))
json.dump(d0, open('xling_view3.json','w'), ensure_ascii=False)
