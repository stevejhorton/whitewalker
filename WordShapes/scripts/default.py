"""Steve's side question: 'assign each token its default answer' to jump-start training.
The default answer for a token = the word that most often follows it (bigram statistics) and the default overall = how common each word is (unigram). Two ways to set them before training:
 UB : output bias initialised to log unigram frequency (trainable).  BG : UB + the embedding table initialised from the bigram statistics (symmetric PMI, rank-64 eigen-decomposition, RMS 0.1).
 BGx: BG with the rows shuffled between words (control: same numbers, wrong words).  R: random start, bias 0.
Tiny model, lr 3e-3, 1000 steps, same batches per seed, seeds 0,1.
Pre-registered: H1: UB removes the early hump: at step 50 UB is >= 0.5 nats better than R.  H2: BG is better than UB at step 100 and BGx is not.
 H3: the jump-start is not final quality: all of UB/BG within 0.10 nats of R at step 1000 (the earlier shape-start lead was 0.56 at step 50 and 0.14 at step 1000, so I expect similar fading).
 Reported even if wrong."""
import sys
src=open('train.py').read().split("if __name__")[0]; exec(src)
_fwd=forward
def forward(p,x): return _fwd(p,x)+p['ob']
tr=d['ids_train']; Vn=len(d['vocab'])
uni=np.bincount(tr,minlength=Vn)+1.0; lu=np.log(uni/uni.sum()).astype(np.float32)
Cb=np.zeros((Vn,Vn),np.float32); np.add.at(Cb,(tr[:-1],tr[1:]),1.0)
Lg=np.log((Cb+0.1)/(Cb.sum(1,keepdims=True)+0.1*Vn))-lu[None,:]        # log P(b|a)/P(b)
Lg=(Lg+Lg.T)/2; w_,U_=np.linalg.eigh(Lg.astype(np.float64)); top=np.argsort(w_)[::-1][:D]
Eb=U_[:,top]*np.sqrt(np.maximum(w_[top],0)); Eb=(Eb/np.sqrt((Eb**2).mean())*0.1).astype(np.float32); Eb[0]=np.random.default_rng(3).normal(0,0.1,D)
Ebx=Eb[np.random.default_rng(9).permutation(Vn)]
@jax.jit
def stp(p,m,v,w,lr,t):
    l,g=jax.value_and_grad(loss_fn)(p,w)
    gn=jnp.sqrt(sum((x**2).sum() for x in jax.tree_util.tree_leaves(g))); g=jax.tree_util.tree_map(lambda x:x*jnp.minimum(1.0,1.0/(gn+1e-9)),g)
    m=jax.tree_util.tree_map(lambda a,b:0.9*a+0.1*b,m,g); v=jax.tree_util.tree_map(lambda a,b:0.999*a+0.001*b*b,v,g)
    p=jax.tree_util.tree_map(lambda x,a,b:x-lr*(a/(1-0.9**t))/(jnp.sqrt(b/(1-0.999**t))+1e-8),p,m,v); return p,m,v,l
def run4(cond,seed,steps,every=50):
    emb={'R':d['init_R'],'UB':d['init_R'],'BG':Eb,'BGx':Ebx}[cond]
    p=init_params(emb,seed); p['ob']=jnp.asarray(lu) if cond!='R' else jnp.zeros(Vn)
    m=jax.tree_util.tree_map(jnp.zeros_like,p); v=jax.tree_util.tree_map(jnp.zeros_like,p)
    rng=np.random.default_rng(1000+seed); starts=rng.integers(0,len(tr)-T-1,(steps,B)); cur=[(0,float(evaluate(p,VAL)))]
    for s in range(1,steps+1):
        w=jnp.asarray(tr[starts[s-1][:,None]+np.arange(T+1)]); p,m,v,l=stp(p,m,v,w,3e-3*min(1.0,s/50),jnp.float32(s))
        if s%every==0: cur.append((s,float(evaluate(p,VAL))))
    return cur
if __name__=='__main__':
    seed=int(sys.argv[1]); res={}
    for c in ('R','UB','BG','BGx'):
        res[c]=run4(c,seed,1000); print(c,seed,' '.join(f'{s}:{x:.2f}' for s,x in res[c] if s in (0,50,100,200,500,1000)),flush=True)
    json.dump(res,open(f'default_{seed}.json','w'))
