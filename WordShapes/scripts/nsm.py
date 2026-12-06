"""NSM test. Written before running.
 NSM set = words that are Wierzbicka/Goddard semantic primes (my English single-word picks): good bad think know see hear live die body time small true word want feel say do move people thing place before after far near inside more very same other all many if now here when where I you not.
 Control set = every other word in the pool (content words from before + 14 non-NSM function words: but with without then also only between never always against under over during since each).
 H1: NSM words match across languages better (lower median rank, higher P@10) than non-NSM words, also within function-word-like words only.
 Power is low (~45 vs ~145 words) and the pool has no matched controls by frequency, so I report effect sizes plainly."""
import numpy as np, io, contextlib
from scipy.stats import mannwhitneyu
buf = io.StringIO()
with contextlib.redirect_stdout(buf): exec(open('xling4.py').read())
nsm = set('good bad think know see hear live die body time small true word want feel say do move people thing place before after far near inside more very same other all many if now here when where I you not'.split())
func_nsm = set('before after far near inside more very same other all many if now here when where I you not'.split())
func_ctl = set('but with without then also only between never always against under over during since each'.split())
cont_nsm = nsm - func_nsm
res = {}
for lang in ('es','fr','de'):
    C, items, rank, anc = LANG[lang]; en = [x[0] for x in items]
    for i,w in enumerate(en): res.setdefault(w, []).append(int(rank[i]))
n_pool = len(LANG['es'][1])
mr = {w: np.mean(r) for w,r in res.items() if len(r)==3}
def stat(names, label):
    r = [mr[w] for w in names if w in mr]; allr = [x for w in names if w in res for x in res[w]]
    return r, allr
for label, A, B in (('ALL: NSM vs other', nsm, set(mr)-nsm), ('FUNCTION-LIKE: NSM vs non-NSM', func_nsm, func_ctl), ('CONTENT: NSM vs other content', cont_nsm, set(mr)-nsm-func_ctl)):
    ra = [mr[w] for w in A if w in mr]; rb = [mr[w] for w in B if w in mr]
    p1a = np.mean([x==1 for w in A if w in res for x in res[w]]); p1b = np.mean([x==1 for w in B if w in res for x in res[w]])
    p10a = np.mean([x<=10 for w in A if w in res for x in res[w]]); p10b = np.mean([x<=10 for w in B if w in res for x in res[w]])
    u = mannwhitneyu(ra, rb, alternative='two-sided')
    print(f'{label}: n {len(ra)} vs {len(rb)} | median mean-rank {np.median(ra):.1f} vs {np.median(rb):.1f} | P@1 {p1a:.2f} vs {p1b:.2f} | P@10 {p10a:.2f} vs {p10b:.2f} | Mann-Whitney p={u.pvalue:.3f}')
print('pool size', n_pool)
for lang in ('es','fr','de'):
    C, items, rank, anc = LANG[lang]; en = [x[0] for x in items]; rk = dict(zip(en, rank))
    a = [rk[w] for w in nsm if w in rk]; b = [rk[w] for w in rk if w not in nsm]
    print(f'  {lang}: NSM P@1 {np.mean([x==1 for x in a]):.2f} median rank {np.median(a):.0f} | other P@1 {np.mean([x==1 for x in b]):.2f} median rank {np.median(b):.0f}')
print('NSM best:', sorted([(round(mr[w],1), w) for w in nsm if w in mr])[:8]); print('NSM worst:', sorted([(round(mr[w],1), w) for w in nsm if w in mr])[-10:])
print('missing from pool:', sorted(w for w in nsm if w not in mr))
