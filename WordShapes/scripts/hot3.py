"""Bit accounting for learned hot links (continues hot2.py). Same 1,397 concrete concepts, 80/20 split, held-out = NEW concepts.
Learned code: d numbers quantized to b bits each (bits = d*b), decoded by the trained decoder. Plain-word rival: send only the rarest m words of the definition
(cost = sum of -log2 unigram probability from the training definitions, +1 smoothing), score = m/k (words are exact, the rest is missing).
 P1: at every budget up to 128 bits the plain truncated definition beats the best learned code on held-out concepts (learned codes are not denser for NEW ideas).
 P2: quantizing the code to 4 bits per number costs < 0.03 R-precision vs full precision.
 P3: the decoder (parameters x 16 bits) is > 100x larger than all 1,397 definitions together at the plain-word cost, so the dictionary cost swamps the code savings at this scale.
Reported even if wrong."""
src=open('hot2.py').read().split("Hd=256;")[0]; import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(src)
def enc(p,x): return jax.nn.relu(x@p['e1']+p['b1'])@p['e2']
def dec(p,z): return jax.nn.relu(z@p['d1']+p['c1'])@p['d2']+p['c2']
Hd=256; out={}; pf=np.maximum(M[tr].sum(0),0)+1; lp=-np.log2(pf/pf.sum())
for d in (8,16,32,64):
    for seed in (0,1):
        p=init(d,Hd,seed); m=jax.tree_util.tree_map(jnp.zeros_like,p); v=jax.tree_util.tree_map(jnp.zeros_like,p); r=np.random.default_rng(seed); t=0
        for ep in range(150):
            o=r.permutation(tr)
            for b in range(0,len(o),128):
                t+=1; p,m,v,l=step(p,m,v,jnp.asarray(M[o[b:b+128]]),jnp.float32(t),2e-3)
        Ztr=np.asarray(enc(p,jnp.asarray(M[tr]))); Zte=np.asarray(enc(p,jnp.asarray(M[te])))
        lo,hi=np.percentile(Ztr,0.5,0),np.percentile(Ztr,99.5,0)
        for b in (1,2,3,4,8,32):
            Zq=Zte if b==32 else (np.round((np.clip(Zte,lo,hi)-lo)/(hi-lo+1e-9)*(2**b-1))/(2**b-1)*(hi-lo)+lo)
            P=np.asarray(dec(p,jnp.asarray(Zq.astype(np.float32)))); sc=np.mean([M[i][np.argsort(-P[j])[:int(M[i].sum())]].sum()/M[i].sum() for j,i in enumerate(te)])
            out.setdefault((d,b),[]).append(sc)
        nparams=sum(int(np.prod(x.shape)) for x in p.values())
print('learned held-out R-precision by (numbers d, bits b each):')
for b in (1,2,3,4,8,32): print(f' b={b:2d}: '+'  '.join(f'd={d}: {np.mean(out[(d,b)]):.3f} ({d*b} bits)' for d in (8,16,32,64)))
# plain truncated definition at a bit budget
defbits=[]; 
for i in te:
    ws=np.where(M[i]>0)[0]; defbits.append(sorted(((lp[w],w) for w in ws),reverse=True))   # rarest first
def plain(B):
    s=[]
    for ws in defbits:
        c=0; n=0
        for cost,_ in ws:
            if c+cost<=B: c+=cost; n+=1
            else: break
        s.append(n/len(ws))
    return float(np.mean(s))
print('\nbudget bits | plain truncated words | best learned (any d,b with d*b <= budget)')
for B in (8,16,24,32,48,64,96,128,256):
    best=max([np.mean(v) for (d,b),v in out.items() if d*b<=B and b<32],default=float('nan'))
    print(f'{B:11d} | {plain(B):.3f}                 | {best:.3f}')
alld=sum(sum(c for c,_ in ws) for ws in defbits)/len(te)
print(f'\nmean plain definition cost {alld:.1f} bits per concept (about {alld*N/8/1024:.1f} kB for all {N}); decoder+encoder {nparams:,} params = {nparams*16/8/1024:.0f} kB at 16 bits -> {nparams*16/(alld*N):.0f}x larger than all definitions')
