"""Pre-registered: relative-representation matching between GloVe and fastText (profile = cosine to 108 anchors, own anchor masked; test = 1,200 common words,
P@1 of finding the same word in the other model). Remove ONE direction from every vector in both models, then redo.
 H1: removing 'thing' raises P@1 more than the average of 40 random frequency-near words' directions (each removed separately).
 H2: removing the top principal component (a known trick) raises it too -- if so 'thing' is just a stand-in for the common component.
Report even if both fail."""
import numpy as np
s=open('xling3.py').read(); A=s.split('A_ = """')[1].split('"""')[0]; AN=[x.split()[0] for x in A.split('|')]
def load(p,n=20001):
    W,X=[],[]
    with open(p,encoding='utf8') as f:
        next(f)
        for i,l in enumerate(f):
            if i>=n: break
            q=l.rstrip().split(' '); W.append(q[0]); X.append(np.asarray(q[1:],dtype=np.float32))
    return {w:i for i,w in enumerate(W)}, np.vstack(X)
ig,Xg=load('glove100.txt'); jf,Xf=load('ft300.txt')
Xg-=Xg.mean(0); Xf-=Xf.mean(0)
words=[w for w in list(ig)[300:1500] if w in jf and w.isalpha() and w not in AN][:1200]
def unit(x): return x/(np.linalg.norm(x)+1e-9)
def p1(Xg,Xf):
    Ug=Xg/np.linalg.norm(Xg,axis=1,keepdims=True); Uf=Xf/np.linalg.norm(Xf,axis=1,keepdims=True)
    Pg=Ug[[ig[w] for w in words]]@Ug[[ig[a] for a in AN]].T; Pf=Uf[[jf[w] for w in words]]@Uf[[jf[a] for a in AN]].T
    Pg=(Pg-Pg.mean(1,keepdims=True)); Pg/=np.linalg.norm(Pg,axis=1,keepdims=True)
    Pf=(Pf-Pf.mean(1,keepdims=True)); Pf/=np.linalg.norm(Pf,axis=1,keepdims=True)
    C=Pg@Pf.T; return float((C.argmax(1)==np.arange(len(words))).mean()), float(np.mean([(C[i]>C[i,i]).sum()+1 for i in range(len(words))]))
def remove(X,ix,d): d=unit(d); return X-np.outer(X@d,d)
def rem_word(w): return remove(Xg,ig,Xg[ig[w]]), remove(Xf,jf,Xf[jf[w]])
print('none:            P@1 %.3f  mean rank %.1f'%p1(Xg,Xf))
a,b=rem_word('thing'); print('remove thing:    P@1 %.3f  mean rank %.1f'%p1(a,b))
rng=np.random.default_rng(1); i0=ig['thing']; pool=[w for w in list(ig)[int(i0*.75):int(i0*1.25)] if w in jf and w.isalpha() and w!='thing']
res=[p1(*rem_word(w)) for w in rng.choice(pool,40,replace=False)]
print('remove random freq-near word (40): P@1 mean %.3f (min %.3f, max %.3f)  mean rank %.1f'%(np.mean([r[0] for r in res]),min(r[0] for r in res),max(r[0] for r in res),np.mean([r[1] for r in res])))
for w in ['something','kind','way','person']:
    a,b=rem_word(w); print(f'remove {w:9s} P@1 %.3f  mean rank %.1f'%p1(a,b))
pg=np.linalg.svd(Xg[:5000],full_matrices=False)[2][0]; pf=np.linalg.svd(Xf[:5000],full_matrices=False)[2][0]
print('remove top PC:   P@1 %.3f  mean rank %.1f'%p1(remove(Xg,ig,pg),remove(Xf,jf,pf)))
print('cos(thing, top PC): GloVe %.2f  fastText %.2f'%(abs(unit(Xg[ig['thing']])@pg),abs(unit(Xf[jf['thing']])@pf)))
