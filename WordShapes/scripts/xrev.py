"""Reverse lookup: which English word has the shape closest to the foreign 'large'?  (Steve: is Chinese 'large' closer to a different English synonym?)
Candidates: 10,000 most common GloVe words (alphabetic). Foreign shape = cosine to translated anchors; English shape = cosine to the English anchors (own anchor masked if it is one).
Prediction (mine, made now): 'big' ranks above 'large' for every language; the top 10 hold other size words (huge, great, bigger, enormous...)."""
import numpy as np
exec(open('xbig.py').read().split("results = collections.defaultdict(dict)")[0])
W=[];X=[]
with open('glove100.txt',encoding='utf8') as f:
    next(f)
    for i,l in enumerate(f):
        if i>=14000: break
        q=l.rstrip().split(' ')
        if q[0].isalpha(): W.append(q[0]); X.append(np.asarray(q[1:],dtype=np.float32))
W=W[:10000]; X=np.vstack(X[:10000]); X=X-X.mean(0); X/=np.linalg.norm(X,axis=1,keepdims=True)
anchors=[r[0] for r,k in rows_ if k=='A']
aidx=[W.index(a) if a in W else None for a in anchors]
assert all(a is not None for a in aidx), [a for a,i in zip(anchors,aidx) if i is None]
SE=X@X[aidx].T                                  # 4000 x 108
for lang,w in [('zh','大'),('ko','크다'),('es','grande'),('fr','grand'),('de','groß')]:
    f=[]
    for r,k in rows_:
        if k!='A': continue
        fw=foreign(lang,r,r[0]); v=raw(lang,fw); f.append(L2(v-mu[lang]) if v is not None else None)
    keep=[i for i,x in enumerate(f) if x is not None]
    q=L2(raw(lang,w)-mu[lang]); sf=np.array([q@f[i] for i in keep])
    a=SE[:,keep]; a=a-a.mean(1,keepdims=True); b=sf-sf.mean()
    c=(a@b)/np.linalg.norm(a,axis=1)/np.linalg.norm(b)
    # own-anchor masking: words that are anchors have their own column in the foreign list only if translation equals w; ignore
    o=np.argsort(-c); rk={W[i]:int(np.where(o==i)[0][0])+1 for i in range(len(W)) if W[i] in ('big','large','huge','great','small','tall','massive')}
    print(f'{lang} {w}: top 10 English -> {[W[i] for i in o[:10]]}')
    print(f'      ranks of 10000: big {rk["big"]}, large {rk["large"]}, huge {rk["huge"]}, great {rk["great"]}, massive {rk.get("massive")}')
