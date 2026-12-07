"""Rotation-based reverse lookup for Chinese 大 ('large/big').  (Steve: is Chinese 'large' closer to a different English word?)
Method as rot2.py: English GloVe-100 top 10k words (alphabetic, len>=3) and Chinese zh_core_web_lg top 10k CJK words, each PCA to 50-d; orthogonal Procrustes seeded with my 108 anchor
translations, grown by mutual-nearest-neighbour self-learning. Test words (31 held-out translations) never used as seeds.
 H1: held-out P@10 > 0.3 of 10k (rot2 got 0.83-0.90 for es/fr/de; I expect lower for Chinese).
 H2: under the rotation 大's nearest English words are size words, with 'big' in the top 5 and ranked above 'large'.
Reported even if wrong. Also prints big/large/huge/great -> Chinese neighbours."""
import numpy as np, re, collections
from spacy.vocab import Vocab
def L2(x): return x/(np.linalg.norm(x,axis=-1,keepdims=True)+1e-12)
s=open('xling3.py').read(); A_=s.split('A_ = """')[1].split('"""')[0]; T_=s.split('T_ = """')[1].split('"""')[0]
ZK=open('xzhko.py').read().split('ZK = """')[1].split('"""')[0]; TR={r.split()[0]:r.split()[1] for r in ZK.split('|')}
anch=[r.split()[0] for r in A_.split('|')]; tests=[r.split()[0] for r in T_.split('|')]
# English
EW,EX=[],[]
with open('glove100.txt',encoding='utf8') as f:
    next(f)
    for i,l in enumerate(f):
        if len(EW)>=10000: break
        q=l.rstrip().split(' ')
        if q[0].isalpha() and len(q[0])>=3: EW.append(q[0]); EX.append(np.asarray(q[1:],dtype=np.float32))
EX=np.vstack(EX); ei={w:i for i,w in enumerate(EW)}; mE=EX.mean(0); _,_,Vt=np.linalg.svd(EX-mE,full_matrices=False); PE=Vt[:50].T; E=L2((EX-mE)@PE)
# Chinese
V=Vocab().from_disk('/tmp/zh/x/zh_core_web_lg/zh_core_web_lg-3.8.0/vocab'); cjk=re.compile(r'^[一-鿿]{1,4}$')
need=set(TR.values()); keys=[]; 
rows={}
for h in V.vectors.keys():
    w=V.strings[h]
    if w and cjk.match(w): rows[w]=V.vectors.key2row[h]
zw=[w for w,r in sorted(rows.items(), key=lambda x:x[1]) if r<60000][:10000]
for w in need:
    if w in rows and w not in zw: zw.append(w)
ZX=np.stack([V.vectors.data[rows[w]] for w in zw]); zi={w:i for i,w in enumerate(zw)}; mZ=ZX.mean(0); _,_,Vt=np.linalg.svd(ZX-mZ,full_matrices=False); PZ=Vt[:50].T; Z=L2((ZX-mZ)@PZ)
print('English',E.shape,'Chinese',Z.shape)
def proc(X,Y): U,_,Vt=np.linalg.svd(X.T@Y); return U@Vt
seeds=[(ei[w],zi[TR[w]]) for w in anch if w in ei and TR[w] in zi]; print('seed pairs',len(seeds))
pairs=list(seeds)
for it in range(8):
    Wr=proc(E[[a for a,b in pairs]],Z[[b for a,b in pairs]]); S=(E@Wr)@Z.T
    a2b=S.argmax(1); b2a=S.argmax(0); mut=[(i,j) for i,j in enumerate(a2b) if b2a[j]==i and S[i,j]>0.5]
    pairs=list(dict.fromkeys(seeds+sorted(mut)[:3000+1000*it]))
Wr=proc(E[[a for a,b in pairs]],Z[[b for a,b in pairs]]); S=(E@Wr)@Z.T
tt=[(w,zi[TR[w]]) for w in tests if w in ei and TR[w] in zi]
rk=[int(np.sum(S[ei[w]]>S[ei[w],j]))+1 for w,j in tt]
print(f'dict {len(pairs)} | held-out {len(tt)}: P@1 {np.mean([r==1 for r in rk]):.2f} P@10 {np.mean([r<=10 for r in rk]):.2f} median rank {int(np.median(rk))} of {len(zw)}')
print('English -> Chinese, nearest Chinese words:')
for w in ('big','large','huge','great','small','tiny'):
    if w in ei: print(f'  {w:6s}', [zw[j] for j in np.argsort(-S[ei[w]])[:8]])
j=zi['大']; col=S[:,j]; o=np.argsort(-col); rr={w:int(np.where(o==ei[w])[0][0])+1 for w in ('big','large','huge','great','small','massive','major') if w in ei}
print('Chinese 大 -> English, nearest 15:', [EW[i] for i in o[:15]]); print('  ranks of', len(EW), 'English words:', rr)
print('\nMulti-character Chinese size words -> nearest English (same rotation):')
for w in ('大型','巨大','庞大','很大','大量','较大','大规模','宏大','强大','大小'):
    if w not in zi: print(' ',w,'(not in vocab slice)'); continue
    col=S[:,zi[w]]; o=np.argsort(-col); rr={k:int(np.where(o==ei[k])[0][0])+1 for k in ('big','large','huge','great','massive') if k in ei}
    print(f'  {w}: {[EW[i] for i in o[:8]]}  ranks {rr}')
