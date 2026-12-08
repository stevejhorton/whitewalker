"""Row BM follow-up: exact H4 point, then sigma_op at which whole-vector exact drops below 90% (sigma90) per set, snap grouping and noise model. 400 trials per point, grid step 0.005, first crossing below 90 (linear interpolation)."""
import numpy as np, sys
from chain5 import *
print('H4 exact point: model S, task A, k=1, sigma_op 0.10')
for nm in ('base','min4','min4r'):
    print(f'  {nm:6s} {SETS["A"][nm]}: {run("A",SETS["A"][nm],0.10,"S",GROUPS[1],600)[1]:5.1f}')
sys.stdout.flush()
grid=[round(0.005*i,3) for i in range(2,41)]
def s90(task,D,model,groups):
    prev=(0.0,100.0)
    for s in grid:
        v=run(task,D,s,model,groups,400)[1]
        if v<90:
            p0,v0=prev
            return p0+(s-p0)*(v0-90)/max(v0-v,1e-9)
        prev=(s,v)
    return grid[-1]
nsites={1:15,2:5,3:3,4:1}
for model in ('R','S'):
    print(f'\nmodel {model}: sigma90 (rad-equivalent per add node) by snap grouping')
    print('  task set    clocks   k=1    k=2    k=3(3,1) k=4   | ratio k2/k1 k4/k1')
    for task in 'AB':
        for nm,D in SETS[task].items():
            r=[s90(task,D,model,GROUPS[k]) for k in (1,2,3,4)]
            print(f'  {task}    {nm:6s} {len(D)}      '+'  '.join(f'{v:5.3f}' for v in r)+f'   | {r[1]/r[0]:4.2f}  {r[3]/r[0]:4.2f}'); sys.stdout.flush()
