"""Do language shapes deviate from English in language-specific ways? Written before running.
 dev_l(word, anchor) = z-scored foreign similarity minus z-scored English similarity (anchors = the ~107 translated words, own anchor masked).
 shared = mean of the 3 deviations (English-vs-rest: corpus/model/translation effect). specific_l = dev_l minus mean of the other two languages' deviations.
 H1: the deviations of different languages are positively correlated with each other (shared English-side component).
 H2: specific parts are small; the top 'specific' associations will mostly be translation/polysemy artifacts, not culture. I will list examples and judge them, not assume."""
import numpy as np, io, contextlib
buf = io.StringIO()
with contextlib.redirect_stdout(buf): exec(open('xling4.py').read())
langs = ('es','fr','de'); pool = None; Z = {}
common_anc = None
for l in langs:
    C, items, rank, anc = LANG[l]; names = [x[0] for x in items]; an = [names[i] for i in anc]
    common_anc = an if common_anc is None else [a for a in common_anc if a in an]
common_words = None
for l in langs:
    names = [x[0] for x in LANG[l][1]]; common_words = names if common_words is None else [w for w in common_words if w in names]
for l in langs:
    C, items, rank, anc = LANG[l]; names = [x[0] for x in items]; an = [names[i] for i in anc]
    EE = np.stack([x[3] for x in items]); EE /= np.linalg.norm(EE,axis=1)[:,None]; FF = np.stack([x[4] for x in items])
    SE = EE@EE[anc].T; SF = FF@FF[anc].T; cols = [an.index(a) for a in common_anc]
    for w in common_words:
        i = names.index(w); keep = [k for k,a in enumerate(common_anc) if a != w]
        e = SE[i, cols]; f = SF[i, cols]
        ze = np.full(len(cols), np.nan); zf = np.full(len(cols), np.nan)
        ze[keep] = (e[keep]-e[keep].mean())/e[keep].std(); zf[keep] = (f[keep]-f[keep].mean())/f[keep].std()
        Z.setdefault(w, {})[l] = zf - ze
W = [w for w in common_words]; D = {l: np.stack([Z[w][l] for w in W]) for l in langs}   # words x anchors
ok = ~np.isnan(D['es']) & ~np.isnan(D['fr']) & ~np.isnan(D['de'])
def c(a,b): return np.corrcoef(a[ok], b[ok])[0,1]
print('cells', ok.sum(), '| corr of deviations: es-fr %.2f es-de %.2f fr-de %.2f' % (c(D['es'],D['fr']), c(D['es'],D['de']), c(D['fr'],D['de'])))
spec = {l: D[l] - np.mean([D[j] for j in langs if j!=l], axis=0) for l in langs}
sh = np.mean([D[l] for l in langs], axis=0)
print('share of deviation variance: shared part %.2f' % (np.nanvar(sh[ok])/np.mean([np.nanvar(D[l][ok]) for l in langs])), '| language-specific parts %s' % [round(float(np.nanvar(spec[l][ok])/np.nanvar(D[l][ok])),2) for l in langs])
print('corr of specific parts across languages (should be ~ -0.5 by construction if pure noise):', round(float(np.corrcoef(spec['es'][ok], spec['fr'][ok])[0,1]),2))
def top(w, l, k=3):
    i = W.index(w); s = spec[l][i]; idx = np.argsort(-np.nan_to_num(s, nan=-9))[:k]; low = np.argsort(np.nan_to_num(s, nan=9))[:k]
    return [common_anc[j] for j in idx], [common_anc[j] for j in low]
for w in ['pain','hurt','fear','joy','anger','truth','doctor','church','teacher','soldier','money','work','war','peace','friend','death','life','love','body','door']:
    if w not in W: continue
    print(f'{w:8s}', ' | '.join(f'{l}: +{",".join(top(w,l)[0])} / -{",".join(top(w,l)[1])}' for l in langs))
