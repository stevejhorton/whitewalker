import numpy as np
D=np.array([5,7,8,9,11]);rng=np.random.default_rng(7)
def lock(u,m,K,sigL,steps=20):
    # u in mark units (ideal = integers). phi=2*pi*u. dphi=-K sin(phi) dt + sigL*m*sqrt(dt)*N
    phi=2*np.pi*u;dt=1.0/steps
    for _ in range(steps):
        phi=phi-K*np.sin(phi)*dt+(sigL*m)*np.sqrt(dt)*rng.standard_normal(phi.shape)
    return phi/(2*np.pi)
def lane(wx,m,sig,mode,K,sigL):
    # wx integer residues array shape (T,16); returns final u (T,) in mark units, tree adds
    a=wx.astype(float)
    L=4
    for l in range(L):
        a=a[:,0::2]+a[:,1::2]
        a=a+sig*m/(2*np.pi)*rng.standard_normal(a.shape)
        last=(l==L-1)
        if mode=="A": a=np.rint(a)
        elif mode=="B":
            a=np.rint(a)  # placeholder replaced below
        elif mode=="C": pass
    return a[:,0]
def rows(T,sig,K,sigL,modes):
    H=7*16;vals=np.arange(-H,H+1)
    x=rng.integers(-7,8,(T,16));w=rng.integers(-1,2,(T,16));y=(x*w).sum(1)
    out={}
    for mode in modes:
        res=[]
        for m in D:
            a=((w*x)%m).astype(float)
            for l in range(4):
                a=a[:,0::2]+a[:,1::2]
                a=a+sig*m/(2*np.pi)*rng.standard_normal(a.shape)
                last=(l==3)
                if mode.startswith("A"):
                    if not(last and mode.endswith("soft")): a=np.rint(a)
                elif mode.startswith("B"):
                    if not(last and mode.endswith("soft")): a=lock(a,m,K,sigL)
                # C: nothing
            res.append(a[:,0])
        res=np.array(res) # (5,T)
        # hard
        hard=np.zeros(T,bool);soft=np.zeros(T,bool)
        for t in range(T):
            r=[int(np.rint(res[i,t]))%D[i] for i in range(5)]
            sc=sum((vals%D[i]==r[i]).astype(int) for i in range(5))
            hard[t]=vals[np.argmax(sc)]==y[t]
            s2=sum(np.cos(2*np.pi*(res[i,t]-vals)/D[i]) for i in range(5))
            soft[t]=vals[np.argmax(s2)]==y[t]
        out[mode]=(hard.mean(),soft.mean())
    return out

import sys
def go(sig,K,sigL,T=1500):
    r=rows(T,sig,K,sigL,["A","Asoft","B","Bsoft","C"])
    return {k:(round(v[0],3),round(v[1],3)) for k,v in r.items()}
for sig in (0.10,0.12,0.14,0.16,0.18):
    print(sig,"K3 sL.02",go(sig,3.0,0.02))
print("K sweep at sig .16, sL .02")
for K in (0.5,1,2,3,5,8):
    r=go(0.16,K,0.02);print(K,"B hard",r["B"][0],"B soft",r["Bsoft"][1])
print("lock noise sweep at sig .16, K3")
for sL in (0,0.02,0.05,0.08):
    r=go(0.16,3.0,sL);print(sL,"B hard",r["B"][0],"B soft",r["Bsoft"][1])
