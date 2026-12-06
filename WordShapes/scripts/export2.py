import numpy as np, io, contextlib, json
buf = io.StringIO()
with contextlib.redirect_stdout(buf): exec(open('xling3.py').read())
cats = {'colors':'red blue green white black','family':'mother father child man woman king queen friend','animals':'dog cat horse bird fish','body':'hand head blood body voice','time':'day night year time','nature':'water fire sun moon tree river sea mountain stone wind rain snow',
 'feelings':'love sad happy fear anger joy','size and speed':'large small long short high low heavy fast slow','strength and state':'strong weak rich poor clean dirty full empty sick','eating and drinking':'eat drink milk bread','motion':'run come go walk','making':'build break cut write read','places':'house city country school church garden bridge road'}
members = {w for v in cats.values() for w in v.split()}
C0,items0,rank0,anc0 = LANG['es']; en0 = [x[0] for x in items0]; an0 = [en0[i] for i in anc0]
def anchors(l): C,items,rank,anc = LANG[l]; return [items[i][0] for i in anc]
common_anc = [a for a in an0 if a in anchors('fr') and a in anchors('de') and a not in members]
EE0 = np.stack([x[3] for x in items0]); EE0/=np.linalg.norm(EE0,axis=1)[:,None]; SE0 = EE0@EE0[anc0].T
mem0 = {c:[en0.index(w) for w in v.split() if w in en0] for c,v in cats.items()}
var = {a: np.std([SE0[mem0[c]][:,an0.index(a)].mean() for c in cats]) for a in common_anc}
spokes = sorted(sorted(common_anc, key=lambda a:-var[a])[:24])
out = {'spokes': spokes, 'words': {}, 'members': {c:v.split() for c,v in cats.items()}}
for lang in ('es','fr','de'):
    C,items,rank,anc = LANG[lang]; en=[x[0] for x in items]; fr_=[x[1] for x in items]; an=[en[i] for i in anc]
    EE = np.stack([x[3] for x in items]); EE/=np.linalg.norm(EE,axis=1)[:,None]; FF = np.stack([x[4] for x in items]); SE = EE@EE[anc].T; SF = FF@FF[anc].T
    mem = {c:[en.index(w) for w in v.split() if w in en] for c,v in cats.items()}; cs = list(cats)
    keepall = [k for k,a in enumerate(an) if a not in members]
    def sh(S, c, keep): return S[mem[c]][:,keep].mean(0)
    # correlation matrix over anchors that are in neither category's membership (all non-member anchors suffice: members are dropped globally)
    shE = {c: sh(SE,c,keepall) for c in cs}; shF = {c: sh(SF,c,keepall) for c in cs}
    def z(v): return (v-v.mean())/v.std()
    M = np.array([[float(np.corrcoef(shE[a], shF[b])[0,1]) for b in cs] for a in cs])
    for i,c in enumerate(cs):
        d = out['words'].setdefault(c, {}); zE = dict(zip([an[k] for k in keepall], z(shE[c]))); zF = dict(zip([an[k] for k in keepall], z(shF[c])))
        wrong = max(M[i,j] for j in range(len(cs)) if j!=i); rk = 1+int(np.sum(M[i] > M[i,i]))
        d[lang] = {'tr': ', '.join(fr_[j] for j in mem[c][:5]) + ('…' if len(mem[c])>5 else ''), 'rank': rk, 'corr': round(float(M[i,i]),2), 'n': len(cs), 'wrong': round(float(wrong),2), 'picks': [cs[j] for j in np.argsort(-M[i])[:3]],
                   'en': [round(float(zE.get(s,0)),2) for s in spokes], 'fo': [round(float(zF.get(s,0)),2) for s in spokes]}
d0 = json.load(open('xling_view.json')); d0['groups'] = out
json.dump(d0, open('xling_view2.json','w'), ensure_ascii=False)
print(len(spokes), spokes); print({c: [out['words'][c][l]['rank'] for l in ('es','fr','de')] for c in cats})
