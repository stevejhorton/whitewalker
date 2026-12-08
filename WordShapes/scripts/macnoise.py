"""Analog MAC precision with and without outlier channels, and with scale migration (Steve 2026-12-08: shift the decimal point / Vref; what does it do to MAC precision?).
Layer y = W x, W: 512x512 Gaussian (std 1/sqrt(d)); x: 512 channels, std 1, except 4 outlier channels with std 50 (LLM-like activation outliers).
Analog noise: each activation line gets independent noise sigma*Fx, each weight gets independent noise sigma*Fw, where Fx, Fw = full scale (max |value| over calibration) of the tensor as represented. sigma is a fraction of full scale (1e-2 ~ 6-7 bit equivalent).
Metric: relative RMS error ||yhat - y|| / ||y|| averaged over 500 test vectors. Error is linear in sigma, so sigma* (largest sigma with <= 2% error) = 0.02*sigma/err.
Conditions: BASE no outliers, one global scale; A outliers, one global scale; B outliers + per-channel migration (SmoothQuant-style, alpha=0.5: x'_j = x_j/s_j, W'[:,j] = W[:,j]*s_j, s_j = max|x_j|^a / max|W_:j|^(1-a)).
Pre-registered:
 H1: A has >= 5x the error of BASE at the same sigma.
 H2: B recovers to within 2x of BASE.
 H3: error is roughly independent of the accumulation length d (128 / 512 / 2048) at fixed sigma, within 30%.
 H4: A needs at least 2 more bits of analog precision than B for 2% error (log2 of sigma* ratio >= 2).
Reported even if wrong."""
import numpy as np
rng=np.random.default_rng(11)
def make(d,outliers=True,k=4,mag=50.0,n=800):
    W=rng.normal(0,1/np.sqrt(d),(d,d)); sd=np.ones(d)
    if outliers: sd[rng.choice(d,k,replace=False)]=mag
    X=rng.normal(0,1,(n,d))*sd; return W,X
def err(W,X,sig,migrate=False,a=0.5):
    d=W.shape[1]; Xc=X[:400]; Xt=X[400:]
    if migrate:
        s=(np.abs(Xc).max(0)**a)/(np.abs(W).max(0)**(1-a)); s=s/np.exp(np.mean(np.log(s)))
        Wm=W*s[None,:]; Xtm=Xt/s[None,:]; Fx=np.abs(Xc/s[None,:]).max()
    else: Wm=W; Xtm=Xt; Fx=np.abs(Xc).max()
    Fw=np.abs(Wm).max(); y=Xt@W.T
    Wn=Wm+rng.normal(0,sig*Fw,Wm.shape); Xn=Xtm+rng.normal(0,sig*Fx,Xtm.shape); yh=Xn@Wn.T
    return np.linalg.norm(yh-y)/np.linalg.norm(y)
sig=1e-2
W,X=make(512,False); eb=err(W,X,sig)
W,X=make(512,True); ea=err(W,X,sig); eB=err(W,X,sig,True)
print(f'sigma {sig:.0e} (fraction of full scale), d=512:')
print(f'  BASE no outliers, global scale      relative error {eb:.2%}')
print(f'  A    outliers x50, global scale     {ea:.2%}   ({ea/eb:.1f}x base)')
print(f'  B    outliers + per-channel migrate {eB:.2%}   ({eB/eb:.1f}x base)')
s_star={k:0.02*sig/v for k,v in (('BASE',eb),('A',ea),('B',eB))}
print('largest sigma for <=2% error: '+', '.join(f'{k} {v:.1e}' for k,v in s_star.items()))
print(f'H4: A needs {np.log2(s_star["B"]/s_star["A"]):.1f} more bits than B; B vs BASE: {np.log2(s_star["BASE"]/s_star["B"]):.1f} bits')
print('\naccumulation length d (sigma 1e-2): relative error BASE / A / B')
for d in (128,512,2048):
    W,X=make(d,False); e0=err(W,X,sig); W,X=make(d,True); print(f'  d={d:5d}   {e0:.2%} / {err(W,X,sig):.2%} / {err(W,X,sig,True):.2%}')
print('\noutlier size sweep (d=512, sigma 1e-2): relative error A / B')
for mag in (1,10,30,50,100):
    W,X=make(512,True,mag=float(mag)); print(f'  x{mag:<4d} {err(W,X,sig):.2%} / {err(W,X,sig,True):.2%}')
