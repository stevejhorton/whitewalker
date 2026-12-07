"""Does quantization damage the shapes, and the 'atoms' less than the rest?  Pre-registered (Steve's guess + mine):
 H1: shape score (pair-cosine correlation with full precision) stays >= 0.95 at 4 bits and falls clearly at 1-2 bits.
 H2: tight relations (plural, past, more, most, maker) keep their agreement (leave-one-out cosine of offsets) within 10% down to 4 bits;
     loose relations (opposite, part, cause, tool) are hit harder in relative terms.
 H3: nearest-neighbour overlap (top-10, 1,000 words) at 4 bits >= 0.6.
Uniform per-dimension quantization of GloVe-100 (clip at 0.5/99.5 percentile), then dequantized."""
import numpy as np, re, ast
src=open('prim.py').read(); P=ast.literal_eval(re.search(r"^P = (\{.*?^\})",src,re.S|re.M).group(1))
W,X=[],[]
with open('glove100.txt',encoding='utf8') as f:
    next(f)
    for i,l in enumerate(f):
        if i>=30000: break
        q=l.rstrip().split(' '); W.append(q[0]); X.append(np.asarray(q[1:],dtype=np.float32))
ix={w:i for i,w in enumerate(W)}; X=np.vstack(X)
def quant(X,b):
    lo,hi=np.percentile(X,0.5,0),np.percentile(X,99.5,0); n=2**b-1
    if b==1: return np.sign(X-np.median(X,0))
    q=np.round((np.clip(X,lo,hi)-lo)/(hi-lo)*n); return q/n*(hi-lo)+lo
def agree(Xq,pairs):
    O=np.stack([Xq[ix[b]]-Xq[ix[a]] for a,b in pairs]); O/=np.linalg.norm(O,axis=1,keepdims=True)+1e-9
    return float(np.mean([O[i]@(O.sum(0)-O[i])/ (np.linalg.norm(O.sum(0)-O[i])+1e-9) for i in range(len(O))]))
rel={k:[tuple(p.split()) for p in v.split(',') if len(p.split())==2 and all(w in ix for w in p.split())] for k,v in P.items()}
tight=['plural','past','more','most','maker']; loose=['opposite','part','cause','tool']
rng=np.random.default_rng(0); I=rng.integers(0,20000,200000); J=rng.integers(0,20000,200000); k=I!=J; I,J=I[k],J[k]
def cosp(M):
    M=M-M.mean(0); M=M/np.linalg.norm(M,axis=1,keepdims=True); return (M[I]*M[J]).sum(1)
base=cosp(X); sub=rng.choice(20000,1000,replace=False)
def nn(M):
    M=M[:20000]-M[:20000].mean(0); M=M/ (np.linalg.norm(M,axis=1,keepdims=True)+1e-9); S=M[sub]@M.T; S[np.arange(1000),sub]=-9
    return np.argsort(-S,1)[:,:10]
nn0=nn(X); a0={k:agree(X,rel[k]) for k in tight+loose}
print('full precision agreement:',{k:round(v,2) for k,v in a0.items()})
print('bits | shape score | NN overlap | tight agree (rel. to full) | loose agree (rel.)')
for b in [8,6,4,3,2,1]:
    Xq=quant(X,b); sc=np.corrcoef(cosp(Xq),base)[0,1]; ov=np.mean([len(set(a)&set(c))/10 for a,c in zip(nn0,nn(Xq))])
    t=np.mean([agree(Xq,rel[k])/a0[k] for k in tight]); l=np.mean([agree(Xq,rel[k])/a0[k] for k in loose])
    print(f'{b:3d}  | {sc:.3f}       | {ov:.2f}       | {t:.2f}                       | {l:.2f}')
