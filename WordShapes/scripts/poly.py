"""Set before running (your idea, written down first):
 H1: words with more WordNet senses (polysemy) match worse across languages (rank-correlation between sense count and mean rank > 0), also within the same part of speech.
 H2: 'zooming out' helps: category-level shapes (centroid of member words) match their counterpart category in other languages better than single words do,
     including the size/gradable adjectives that fail as single words. Categories are my hand-made groups, written before running."""
import numpy as np, io, contextlib, re, collections
from scipy.stats import spearmanr
buf = io.StringIO()
with contextlib.redirect_stdout(buf): exec(open('xling3.py').read())
# --- polysemy from WordNet index files
cnt = collections.defaultdict(dict)
for pos in ('noun','verb','adj'):
    for l in open(f'/home/claude/emb/wn/nltk_data/corpora/wordnet/index.{pos}', encoding='utf8'):
        if l.startswith(' '): continue
        p = l.split(); cnt[p[0]][pos] = int(p[2])
names = [x[0] for x in LANG['es'][1]]
mean_rank = {}
for w in names:
    rs = [LANG[l][2][[x[0] for x in LANG[l][1]].index(w)] for l in LANG if w in [x[0] for x in LANG[l][1]]]
    mean_rank[w] = np.mean(rs)
poly = {w: sum(cnt[w].values()) if w in cnt else None for w in names}
ws = [w for w in names if poly[w]]
rho, p = spearmanr([poly[w] for w in ws], [mean_rank[w] for w in ws]); print('all words: n=%d Spearman(senses, mean rank) = %.2f (p=%.3f)' % (len(ws), rho, p))
for pos in ('noun','verb','adj'):
    sub = [w for w in ws if max(cnt[w], key=cnt[w].get)==pos]
    if len(sub) > 8:
        r, p = spearmanr([poly[w] for w in sub], [mean_rank[w] for w in sub]); print('  %s only: n=%d rho=%.2f (p=%.3f); median senses %.0f; median rank %.0f' % (pos, len(sub), r, p, np.median([poly[w] for w in sub]), np.median([mean_rank[w] for w in sub])))
hi = [w for w in ws if poly[w] >= 8]; lo = [w for w in ws if poly[w] <= 3]
print('  >=8 senses: n=%d median rank %.0f | <=3 senses: n=%d median rank %.0f' % (len(hi), np.median([mean_rank[w] for w in hi]), len(lo), np.median([mean_rank[w] for w in lo])))
print('  most polysemous, mean rank:', sorted([(poly[w], w, round(mean_rank[w])) for w in ws], reverse=True)[:8])
# --- category zoom-out
cats = {'colors':'red blue green white black','family':'mother father child man woman king queen friend','animals':'dog cat horse bird fish','body':'hand head blood body voice','time':'day night year time','nature':'water fire sun moon tree river sea mountain stone wind rain snow',
 'feelings':'love sad happy fear anger joy','size and speed':'large small long short high low heavy fast slow','strength and state':'strong weak rich poor clean dirty full empty sick','eating and drinking':'eat drink milk bread','motion':'run come go walk','making':'build break cut write read','places':'house city country school church garden bridge road'}
res_all = {}
for lang in ('es','fr','de'):
    C, items, rank, anc = LANG[lang]; en = [x[0] for x in items]
    anc_names = [en[i] for i in anc]
    EE = np.stack([x[3] for x in items]); EE /= np.linalg.norm(EE,axis=1)[:,None]; FF = np.stack([x[4] for x in items])
    SE = EE@EE[anc].T; SF = FF@FF[anc].T
    mem = {c: [en.index(w) for w in v.split() if w in en] for c,v in cats.items()}; mem = {c:m for c,m in mem.items() if len(m)>=3}
    cs = list(mem)
    def cshape(c, S, masked): 
        keep = [k for k,a in enumerate(anc) if a not in masked]; return S[mem[c]][:,keep].mean(0)
    M = np.zeros((len(cs),len(cs)))
    for i,a in enumerate(cs):
        for j,b in enumerate(cs):
            masked = set(mem[a]) | set(mem[b]); x = cshape(a, SE, masked); y = cshape(b, SF, masked); x=x-x.mean(); y=y-y.mean(); M[i,j] = x@y/np.linalg.norm(x)/np.linalg.norm(y)
    r1 = np.mean([np.argmax(M[i])==i for i in range(len(cs))]); ranks = {c: 1+int(np.sum(M[i]>M[i,i])) for i,c in enumerate(cs)}
    # single-word P@1 restricted to same word set vs category-level
    words = [w for c in cs for w in cats[c].split() if w in en]; wr = np.mean([rank[en.index(w)]==1 for w in words]); wr5 = np.mean([rank[en.index(w)]<=5 for w in words])
    print(f'{lang}: categories {len(cs)} | category-level P@1 {r1:.2f} (chance {1/len(cs):.2f}) | same words as singles: P@1 {wr:.2f} among 139, P@5 {wr5:.2f}')
    print('   category ranks:', {c: ranks[c] for c in cs})
    print('   size&speed category corr %.2f vs best wrong %.2f' % (M[cs.index('size and speed'),cs.index('size and speed')], np.max(np.delete(M[cs.index('size and speed')], cs.index('size and speed')))))
