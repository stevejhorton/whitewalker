"""Op-amp rescale stage between two layers (Steve 2026-12-08: can a simple op-amp do the scale conversion?). BEHAVIOURAL model of the AMPLITUDE-domain stage only.
Two layers: h = ReLU(W1 x), y = W2 h, 512 wide, Gaussian weights (std 1/sqrt(d)), x ~ N(0,1). The stage between them is an op-amp amplifier/summing stage per channel j:
  h_hat_j = (1 + eps_j) * h_j + o_j * FS,  FS = max |h| over calibration (full scale of the stage), eps_j ~ N(0, delta^2) per-channel gain error (resistor ratio mismatch), o_j ~ N(0, o^2) per-channel input-referred offset as a fraction of full scale.
Metric: relative RMS error of y, ||y_hat - y|| / ||y||.
Pre-registered: H1: gain mismatch delta gives relative output error about equal to delta (within 30%), because independent per-channel errors average like noise and are relative to each channel's own value; H2: offset o (fraction of FS) gives error about (FS/RMS_h)*o, expected 4 to 7 times o; H3: a common gain error (same eps on all channels) gives relative error exactly |eps| (and could be calibrated out).
Reported even if wrong."""
import numpy as np
rng=np.random.default_rng(31); d=512
W1=rng.normal(0,1/np.sqrt(d),(d,d)); W2=rng.normal(0,1/np.sqrt(d),(d,d))
X=rng.normal(0,1,(1200,d)); H=np.maximum(X@W1.T,0); FS=np.abs(H[:400]).max(); Ht=H[400:]; Y=Ht@W2.T
rms=np.sqrt(np.mean(Ht**2)); print(f'FS/RMS of the stage signal: {FS/rms:.1f}')
def err(delta=0.0,o=0.0,common=0.0):
    eps=rng.normal(0,delta,d)+common; off=rng.normal(0,o,d)*FS
    Yh=((1+eps)[None,:]*Ht+off[None,:])@W2.T; return np.linalg.norm(Yh-Y)/np.linalg.norm(Y)
print('\nper-channel gain mismatch delta -> relative output error')
for dl in (1e-3,3e-3,1e-2,3e-2,1e-1): e=err(delta=dl); print(f'  delta {dl:6.0e}   error {e:7.2%}   error/delta {e/dl:5.2f}')
print('\nper-channel offset o (fraction of full scale) -> relative output error')
for o in (1e-3,3e-3,1e-2,3e-2): e=err(o=o); print(f'  o {o:6.0e}   error {e:7.2%}   error/o {e/o:5.1f}')
print('\ncommon gain error on all channels -> relative output error')
for c in (1e-3,1e-2,5e-2): print(f'  eps {c:6.0e}   error {err(common=c):7.2%}')
