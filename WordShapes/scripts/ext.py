"""Base + small extension. Set before running:
 H1: true extensions (car->cars, walk->walking) stay close to the base (cos high) and share a consistent offset per suffix.
 H2: spelling-only extensions (car->carpet, cat->cattle) sit much farther from the base and don't share the suffix offset.
 False list written by hand before looking."""
import numpy as np
src = open('library.py').read().split("pairs = json.load")[0]; exec(src)
allw = [w for w in gi if w in fi and w.isalpha() and w.islower() and len(w) >= 3]
S = set(allw)
false = 'car carpet,car cargo,car carton,car cart,cat cattle,pen penguin,ham hammer,bar bargain,man manage,win window,tab tablet,pig pigment,sand sandal,pan panic,ten tenant,ant antler,gar garden,bat battery,can canon,dam damage'.split(',')
def cosb(X,idx,mu,P,a,b):
    x,y = vec(X,idx,mu,P,a), vec(X,idx,mu,P,b)
    return None if x is None or y is None else float(x@y)
for suf in ['s','ing','ed','er','y','en','ly','ness']:
    bases = [w for w in common[:4000] if w+suf in S and (suf!='s' or not w.endswith('s'))]
    if len(bases) < 15: continue
    rng.shuffle(bases); bases = bases[:150]
    for tag,(X,idx,mu,P) in (('G',(G,gi,muG,PG)),('F',(F,fi,muF,PF))):
        offs = np.stack([vec(X,idx,mu,P,b+suf)-vec(X,idx,mu,P,b) for b in bases]); offs /= np.linalg.norm(offs,axis=1)[:,None]
        m = offs.mean(0); m /= np.linalg.norm(m)
        cs = np.mean([cosb(X,idx,mu,P,b,b+suf) for b in bases])
        print(f'-{suf:5s}{tag} n={len(bases):3d} base~ext cos {cs:.2f}  offset agreement {np.mean(offs@m):.2f}')
        if tag=='G' and suf=='s': ms = m
print('--- spelling-only extensions ---')
for tag,(X,idx,mu,P) in (('G',(G,gi,muG,PG)),('F',(F,fi,muF,PF))):
    cs = []; ag = []
    # plural direction from the many true -s pairs
    bases = [w for w in common[:4000] if w+'s' in S and not w.endswith('s')][:150]
    offs = np.stack([vec(X,idx,mu,P,b+'s')-vec(X,idx,mu,P,b) for b in bases]); offs/=np.linalg.norm(offs,axis=1)[:,None]; m=offs.mean(0); m/=np.linalg.norm(m)
    for t in false:
        a,b = t.split(); c = cosb(X,idx,mu,P,a,b)
        if c is None: continue
        o = vec(X,idx,mu,P,b)-vec(X,idx,mu,P,a); cs.append(c); ag.append(float((o/np.linalg.norm(o))@m))
    print(tag,'n',len(cs),'base~ext cos %.2f  cos to plural dir %.2f'%(np.mean(cs),np.mean(ag)))
    for t in ['car cars','car carpet','cat cats','cat cattle','pen pens','pen penguin']:
        a,b=t.split(); c=cosb(X,idx,mu,P,a,b)
        if c is not None: print('  ',t,'cos %.2f'%c)
