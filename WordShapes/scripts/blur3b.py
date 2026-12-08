"""blur3b: same as blur3 but the control pool is ANY WordNet word at matched frequency (not only one-sense words). Tests whether 72% just means 'one-sense words are tight'.
Pre-registered: the share above the median drops to 60-68% (I expect part of H1 was the control choice). Reported either way."""
src=open('blur3.py').read().split("one=[i for i")[0]
exec(src)
allw=[i for i,w in enumerate(W) if w in sens and i>=100]
ad=np.array([disp_of(i)[0] for i in allw]); ai=np.array(allw)
import random; random.seed(0)
groups={'noun':'mouth branch key wing crane mouse book school wood glass'.split(),'verb':'get break hold draw serve grow play strike cut face'.split(),'adj':'cold light sharp heavy sweet'.split()}
hit=n=0; pcs=[]
for g,ws in groups.items():
    for w in ws:
        i=ix[w]; d=disp_of(i)[0]; pool=ad[(ai>=i*0.7)&(ai<=i*1.3+5)&(ai!=i)]
        pc=np.mean(pool<d); pcs.append(pc); hit+=pc>0.5; n+=1
        print(f'{w:7s} pool {len(pool):4d} percentile vs any-sense words {pc:4.0%}')
print(f'\nabove median of matched ANY-sense words: {hit}/{n} = {hit/n:.0%}, mean percentile {np.mean(pcs):.0%}')
from scipy.stats import binomtest
print('binomial p (one-sided, chance 50%%): %.3f'%binomtest(hit,n,0.5,alternative='greater').pvalue)
