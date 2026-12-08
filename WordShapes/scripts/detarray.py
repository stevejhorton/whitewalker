"""Detector array: broadcast the clock residues of a result to one detector per possible value, select the best match (Steve 2026-12-08: pass every value to all of them and select the answer).
Detector k (k = every value in the legit span) scores the number of clocks whose residue equals k mod m. Selection = highest score; unique winner required (tie = flagged). The winner then drives a fixed wire map f(k) -> residues of the next layer's activation, so ReLU + requantize costs nothing extra.
Input: matvec result clocks from matvec.py (fixed weights, d inputs, snapped switch-add tree, noise per snap). Compared against the range-check decode of BG (accept if CRT value inside span, else flag).
f(y) = min(7, max(y,0) // (half//7)).  Trials 3000 (+-1 point).
Pre-registered: H1 noise-free exact for all sets. H2 best-match corrects single clock errors when R >= span*(product of the two largest moduli): for set E [5,7,8,9,11,13] (R=360360) at d=16 (span 673, 673*143 = 96k): exact-correct >= 99% at sigma 0.08 and >= 80% at sigma 0.12 (range-check first try for D was 72.3%, so E beats it by >= 8 points). H3 for D [5,7,8,9,11] (R=27720 < 673*99) best-match has ties (>= 3% flagged at sigma 0.12) and exact-correct between 72% and 92%. H4 f-correct (activation after ReLU+requantize) >= exact-correct everywhere, with the gap largest for the sets with the most wrong-but-nearby values. Reported even if wrong."""
import numpy as np, math, sys
sys.argv=['x']
exec(open('matvec.py').read().split("sets={")[0])      # reuse crt_c, row_residues, perr
def run(ms,d,sig,T):
    half=21*d; w=rng.integers(-3,4,(T,d)); x=rng.integers(-7,8,(T,d)); y=(w*x).sum(1)
    res=row_residues(w,x,ms,sig,T)
    cand=np.arange(-half,half+1)
    score=np.zeros((T,len(cand)),np.int16)
    for m,r in zip(ms,res): score+= (r[:,None]==(cand[None,:]%m))
    mx=score.max(1); win=(score==mx[:,None]); nwin=win.sum(1); sel=cand[win.argmax(1)]
    uniq=nwin==1
    f=lambda v: np.minimum(7,np.maximum(v,0)//(half//7))
    bm_ok=uniq&(sel==y); bm_tie=~uniq; bm_silent=uniq&(sel!=y); bm_fok=uniq&(f(sel)==f(y))
    v=crt_c(res,ms); inr=np.abs(v)<=half; rc_ok=(v==y); rc_flag=~inr
    return dict(bm=bm_ok.mean()*100,tie=bm_tie.mean()*100,sil=bm_silent.mean()*100,bmf=bm_fok.mean()*100,rc=rc_ok.mean()*100,rcflag=rc_flag.mean()*100,rcf=((f(v)==f(y))&inr).mean()*100)
sets={'C [7,8,9,11]':[7,8,9,11],'D [5,7,8,9,11]':[5,7,8,9,11],'E [5,7,8,9,11,13]':[5,7,8,9,11,13]}
print('H1 noise-free:')
for nm,ms in sets.items(): r=run(ms,16,0.0,1500); print(f'  {nm}: best-match exact {r["bm"]:.1f}%  f-correct {r["bmf"]:.1f}%')
T=3000
print('\nbest-match: exact / tie(flagged) / silent-wrong / f-correct   ||  range-check: exact / flagged / f-correct')
for d in (16,64):
    for sig in (0.08,0.12):
        print(f'd={d} sigma {sig}')
        for nm,ms in sets.items():
            if math.prod(ms)<2*21*d+1: continue
            r=run(ms,d,sig,T)
            print(f'  {nm:19s} {r["bm"]:5.1f} / {r["tie"]:4.1f} / {r["sil"]:4.1f} / {r["bmf"]:5.1f}   ||  {r["rc"]:5.1f} / {r["rcflag"]:5.1f} / {r["rcf"]:5.1f}')
print('\ncells: detectors per output = span =',{d:2*21*d+1 for d in (16,64)},'; each is a K-line AND (K switches); best-match select = one winner-take-all over that many detectors, depth 2 snapped steps')
