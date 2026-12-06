"""Two checks. Written before running.
 1. mother/father (and family words): predicted by Steve to match in most languages. I expect rank 1-3 in all three.
 2. Is German 'teach' a hub (artifact) or a real association? Hub test: for each anchor, how often it is the top 'language-specific' association across all pool words, and its mean cosine to everything.
    If the German teach anchor is an outlier on BOTH measures, that points to an odd vector (hub). If the association is selective (pain, fear, joy, peace but not, say, door/bread), that is closer to Steve's reading. Report the numbers either way."""
import numpy as np, io, contextlib, collections
buf = io.StringIO()
with contextlib.redirect_stdout(buf): exec(open('cult.py').read())
# 1. family words
for l in langs:
    C, items, rank, anc = LANG[l]; names = [x[0] for x in items]; rk = dict(zip(names, rank)); tr = dict(zip(names, [x[1] for x in items]))
    print(l, {w: (tr[w], int(rk[w])) for w in ['mother','father','child','king','queen','woman','man','friend','brother' ] if w in rk})
# 2. hubness
for l in langs:
    cnt = collections.Counter(); tot = 0
    for i,w in enumerate(W):
        s = np.nan_to_num(spec[l][i], nan=-9); cnt[common_anc[int(np.argmax(s))]] += 1; tot += 1
    print(l, 'most frequent top-specific anchors across', tot, 'words:', cnt.most_common(5))
# cosine hubness of German/Spanish/French 'teach' anchors vs other anchors inside each foreign space
for l in langs:
    C, items, rank, anc = LANG[l]; names = [x[0] for x in items]; FF = np.stack([x[4] for x in items]); an = [names[i] for i in anc]
    m = FF@FF[anc].T                                  # words x anchors
    hub = {a: float(np.mean(np.delete(m[:, j], anc[j]))) for j,a in enumerate(an)}
    r = sorted(hub, key=lambda a:-hub[a]); print(l, 'anchor mean-cosine to all words: top', [(a, round(hub[a],2)) for a in r[:4]], '| teach rank', r.index('teach')+1, 'of', len(r), 'value %.2f' % hub['teach'], '| median %.2f' % np.median(list(hub.values())))
# selectivity: German deviation toward 'teach' per word, show the highest and lowest
l='de'; j = common_anc.index('teach'); vals = [(float(spec[l][i][j]), w) for i,w in enumerate(W) if not np.isnan(spec[l][i][j])]; vals.sort()
print('German: words most pulled TOWARD teach (vs other languages):', [w for v,w in vals[-12:]][::-1]); print('German: most pushed AWAY:', [w for v,w in vals[:10]])
