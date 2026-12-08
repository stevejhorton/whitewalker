"""Steve's 'shift the weights around an A, leave the rest' idea = minimum-change edit of a fixed random network's last layer.
Network: x (64, shape-layout vector of a word) -> tanh(x W1 + b1) (256) -> W2 (256x64) -> output y. W1,b1,W2 random, then ONLY W2 is edited.
Target for word w: the shape-layout vector of w's most common next word in Brown (many words share a target; that is real language).
Edit = smallest change to W2 (least Frobenius norm) that makes the edited words hit their targets exactly: dW2 = pinv(H) (T - F).
 Test 1 (his alphabet): 26 words. Test 2: 500 words. Held-out: 1,000 other words (never edited), score = rank of the true target among all 4,999 shape vectors by cosine (chance median 2,500).
 H1: 26 edits hit exactly (rank 1) with relative weight change ||dW2||/||W2|| < 0.30.
 H2: non-edited words' outputs change little: median cosine between output before/after > 0.90.
 H3: 26 edits do NOT generalize (held-out median rank > 1,500); 500 edits help but only weakly (median rank between 100 and 1,500).
 Also: before any edit, rank of the true target for edited words ~ chance (the random net does not already 'know' the answer).
Reported even if wrong."""
import numpy as np
d=np.load('data.npz'); tr=d['ids_train']; Vn=len(d['vocab']); E=d['init_C'].astype(np.float64); E=E[1:]-E[1:].mean(0); E/=np.linalg.norm(E,axis=1,keepdims=True)   # rows = words 1..V-1
C=np.zeros((Vn,Vn),np.float32); np.add.at(C,(tr[:-1],tr[1:]),1); cnt=C.sum(1); top=np.argmax(C,1)
ok=np.where((cnt>=50)&(np.arange(Vn)>0)&(top>0))[0]; rng=np.random.default_rng(0); rng.shuffle(ok)
def net(seed):
    r=np.random.default_rng(seed); W1=r.normal(0,1/np.sqrt(64),(64,256)); b1=r.normal(0,0.3,256); W2=r.normal(0,1/np.sqrt(256),(256,64)); return W1,b1,W2
def run(nedit,seed=0):
    W1,b1,W2=net(seed); ed=ok[:nedit]; ho=ok[nedit:nedit+1000]
    H=lambda w: np.tanh(E[w-1]*8@W1+b1)         # inputs scaled so tanh is not in its linear corner
    def out(w,W): return H(w)@W
    tgt=lambda w: E[top[w]-1]
    def rank(w,W):
        Y=out(w,W); Y/=np.linalg.norm(Y,axis=1,keepdims=True); S=Y@E.T; t=top[w]-1; return np.array([int((S[i]>S[i,t[i]]).sum())+1 for i in range(len(w))])
    r0=rank(ed,W2)
    F=out(ed,W2); T=tgt(ed)*np.linalg.norm(F,axis=1,keepdims=True).mean()
    dW=np.linalg.pinv(H(ed))@(T-F); W2n=W2+dW
    re=rank(ed,W2n); rh0=rank(ho,W2); rh1=rank(ho,W2n)
    Y0=out(ho,W2); Y1=out(ho,W2n); cs=np.sum(Y0*Y1,1)/np.linalg.norm(Y0,axis=1)/np.linalg.norm(Y1,axis=1)
    Tm=T.mean(0,keepdims=True); Sc=(Tm/np.linalg.norm(Tm))@E.T; tt=top[ho]-1; rc=np.array([int((Sc[0]>Sc[0,t]).sum())+1 for t in tt])
    nn=np.argmax(E[ho-1]@E[ed-1].T,1); Yn=E[top[ed][nn]-1]; Sn=Yn@E.T; rn=np.array([int((Sn[i]>Sn[i,tt[i]]).sum())+1 for i in range(len(ho))])
    print(f'       BASELINES held-out median rank / top-100 share: constant output (same for every word) {int(np.median(rc))} / {np.mean(rc<=100):.3f} | copy the target of the nearest edited word {int(np.median(rn))} / {np.mean(rn<=100):.3f}')
    print(f'{nedit:4d} edits | edited words: rank before median {int(np.median(r0))} -> after median {int(np.median(re))} (share exactly rank 1: {np.mean(re==1):.2f}) | weight change ||dW2||/||W2|| = {np.linalg.norm(dW)/np.linalg.norm(W2):.2f}')
    print(f'       held-out 1,000: output cosine before/after median {np.median(cs):.2f} | rank of true successor median {int(np.median(rh0))} -> {int(np.median(rh1))}  (chance 2500) | top-100 share {np.mean(rh0<=100):.3f} -> {np.mean(rh1<=100):.3f}')
for n in (26,500): run(n)
# single rank-one edit for one word ('A'): interference on the others
W1,b1,W2=net(0); w=ok[:1]; h=np.tanh(E[w-1]*8@W1+b1)[0]; f=h@W2; t=E[top[w]-1][0]*np.linalg.norm(f); dW=np.outer(h,t-f)/(h@h); W2n=W2+dW
ho=ok[1:1001]; Hh=np.tanh(E[ho-1]*8@W1+b1); Y0=Hh@W2; Y1=Hh@W2n; ch=np.linalg.norm(Y1-Y0,axis=1)/np.linalg.norm(Y0,axis=1)
print(f'\nsingle rank-one edit for one word: its output now matches the target exactly; ||dW||/||W2|| = {np.linalg.norm(dW)/np.linalg.norm(W2):.3f}; other words\' outputs change by median {np.median(ch):.1%} (90th pct {np.percentile(ch,90):.1%})')
