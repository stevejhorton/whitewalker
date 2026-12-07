"""Shape of 'thing': cosine to the 44 noun anchors (concrete + abstract) from the cross-language set.
No hypothesis beyond: report it. Reference: 'something','stuff','object','kind','way' and 8k frequency-near random words.
Cross-language: profile of cosa/chose/Ding over the translated nouns vs English profiles of 2,000 common words; report rank of 'thing'."""
import numpy as np, spacy
s=open('xling3.py').read(); A=s.split('A_ = """')[1].split('"""')[0]
rows=[x.split() for x in A.split('|')][:44]; EN=[r[0] for r in rows]
def load(p,n=20001):
    W,X=[],[]
    with open(p,encoding='utf8') as f:
        next(f)
        for i,l in enumerate(f):
            if i>=n: break
            q=l.rstrip().split(' '); W.append(q[0]); X.append(np.asarray(q[1:],dtype=np.float32))
    return {w:i for i,w in enumerate(W)}, np.vstack(X)
def cen(X): X=X-X.mean(0); return X/(np.linalg.norm(X,axis=1,keepdims=True)+1e-9)
prof={}
for name,p in [('GloVe','glove100.txt'),('fastText','ft300.txt')]:
    ix,X=load(p); U=cen(X); N=U[[ix[w] for w in EN]]
    P=U@N.T                                   # every word's profile over the 44 nouns
    t=P[ix['thing']]; prof[name]=(ix,P)
    print(f'\n{name}: thing vs 44 nouns  mean cos {t.mean():.3f}, sd {t.std():.3f}')
    o=np.argsort(-t); print('  closest :',', '.join(f'{EN[i]} {t[i]:.2f}' for i in o[:8]))
    print('  farthest:',', '.join(f'{EN[i]} {t[i]:.2f}' for i in o[-6:]))
    conc=list(range(0,27))+[42,43]; absn=[i for i in range(44) if i not in conc]
    print(f'  concrete nouns mean {t[conc].mean():.3f} | abstract/time nouns mean {t[absn].mean():.3f}')
    rng=np.random.default_rng(0); pool=[i for i in range(300,1500) if i!=ix['thing']]
    pm=P[pool].mean(1); print(f'  thing mean {t.mean():.3f} vs freq-near words {pm.mean():.3f} (thing beats {(pm<t.mean()).mean():.0%})')
    for w in ['something','stuff','object','kind','way','idea','person']:
        if w in ix: print(f'  {w:9s} mean {P[ix[w]].mean():.3f}  corr of profile with thing {np.corrcoef(P[ix[w]],t)[0,1]:.2f}')
a=prof['GloVe'][1][prof['GloVe'][0]['thing']]; b=prof['fastText'][1][prof['fastText'][0]['thing']]
print(f'\nGloVe vs fastText profile of thing: corr {np.corrcoef(a,b)[0,1]:.2f}  (typical word pair of same freq: see below)')
ixg,Pg=prof['GloVe']; ixf,Pf=prof['fastText']
common=[w for w in list(ixg)[300:1500] if w in ixf]
cc=[np.corrcoef(Pg[ixg[w]],Pf[ixf[w]])[0,1] for w in common]; print(f'  same-word GloVe/fastText profile corr, median {np.median(cc):.2f}')
# cross-language
nl={l:spacy.load(f'{l}_core_news_md') for l in ('es','fr','de')}
Wt={'es':'cosa','fr':'chose','de':'Ding'}; col={'es':1,'fr':2,'de':3}
print('\nCross-language: rank of English "thing" among 1,200 English words by profile correlation (1 = best)')
pool=[w for w in list(ixg)[300:1500]]; E=np.stack([Pg[ixg[w]] for w in pool]); tt=Pg[ixg['thing']]
for l in nl:
    nlp=nl[l]; mu=nlp.vocab.vectors.data.mean(0)
    def v(w):
        for c in (w,w.lower(),w.capitalize()):
            if nlp.vocab[c].has_vector: return nlp.vocab[c].vector-mu
    A_=np.stack([v(r[col[l]]) for r in rows]); A_/=np.linalg.norm(A_,axis=1,keepdims=True)
    q=v(Wt[l]); q/=np.linalg.norm(q); fp=A_@q
    cs=np.array([np.corrcoef(fp,e)[0,1] for e in E]); ct=np.corrcoef(fp,tt)[0,1]
    print(f'  {Wt[l]:6s} corr with thing {ct:.2f}; rank {int((cs>ct).sum())+1} of {len(pool)+1}; best matches: {", ".join(pool[i] for i in np.argsort(-cs)[:6])}')
