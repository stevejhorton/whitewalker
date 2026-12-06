import numpy as np, io, contextlib, json
buf = io.StringIO()
with contextlib.redirect_stdout(buf): exec(open('xling3.py').read())
T_words = [r.split()[0] for r in T_.split('|')]; show = T_words + ['water','sun','moon','cat','cold','break','run']
en_all = [x[0] for x in LANG['es'][1]]
anc_names = None; data = {}
# common anchor list across languages: use es order (anchor names via items)
def anchors(lang): C,items,rank,anc = LANG[lang]; return [items[i][0] for i in anc]
common_anc = [a for a in anchors('es') if a in anchors('fr') and a in anchors('de')]
# variance of english shape across test words to pick spokes
C,items,rank,anc = LANG['es']; en = [x[0] for x in items]
EE = np.stack([x[3] for x in items]); EE/=np.linalg.norm(EE,axis=1)[:,None]; an = [en[i] for i in anc]
SE = EE@EE[anc].T
cand = [a for a in common_anc if a not in show]
var = {a: SE[[en.index(w) for w in T_words if w in en], an.index(a)].std() for a in cand}
spokes = sorted(sorted(cand, key=lambda a:-var[a])[:24], key=lambda a: a)
out = {'spokes': spokes, 'words': {}, 'lang': {'es':'Spanish','fr':'French','de':'German'}}
for lang in ('es','fr','de'):
    C,items,rank,anc = LANG[lang]; en = [x[0] for x in items]; fr_ = [x[1] for x in items]; an = [en[i] for i in anc]
    EE = np.stack([x[3] for x in items]); EE/=np.linalg.norm(EE,axis=1)[:,None]; FF = np.stack([x[4] for x in items])
    SE = EE@EE[anc].T; SF = FF@FF[anc].T
    for w in show:
        if w not in en: continue
        i = en.index(w); d = out['words'].setdefault(w, {})
        keep = [k for k,a in enumerate(anc) if en[a]!=w]
        def z(v): v = v[keep]; return (v-v.mean())/v.std()
        zE = dict(zip([an[k] for k in keep], z(SE[i]))); zF = dict(zip([an[k] for k in keep], z(SF[i])))
        top = np.argsort(-C[i])[:3]
        d[lang] = {'tr': fr_[i], 'rank': int(rank[i]), 'corr': round(float(C[i,i]),2), 'n': len(en), 'picks': [fr_[j] for j in top],
                   'en': [round(float(zE.get(s,0)),2) for s in spokes], 'fo': [round(float(zF.get(s,0)),2) for s in spokes]}
json.dump(out, open('xling_view.json','w'), ensure_ascii=False)
print(len(out['words']), 'words;', len(spokes), 'spokes:', spokes)
