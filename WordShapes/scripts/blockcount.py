"""Rough cell count for the reverse-pyramid adder (N operands) per configuration. ESTIMATE, not a simulation.
Assumptions: live+live add of two one-hot residues mod m = m*m AND-OR switches; shift of an m-wide one-hot by a p-valued one-hot control = m*p switches; multiply by a constant = a fixed permutation (wires, 0 switches); every adder output is restored by a winner-take-all snap unit (m units per adder); inputs are encoded elsewhere."""
import math
def count(info,g,nb,N):
    cl=info+[g]; B=math.prod(info); K=len(info)
    adders=sum((N-1)*m*m for m in cl)                    # tree
    cin=sum(m*g for m in cl)                             # add carry-in (value 0..g-1)
    ext=0
    for k,p in enumerate(info):
        rem=[m for m in info[k+1:]]+[g]; ext+=sum(m*p for m in rem)   # divide steps on a copy
    gr=g*g                                               # guard reset shift by carry
    snaps=sum((N-1)*m for m in cl)+sum(cl)*1+sum(sum(m for m in info[k+1:])+g for k in range(K))+g
    per=adders+cin+ext+gr
    return per*nb,snaps*nb,len(cl)*nb
for nm,info,g,nb in (('B210',[2,3,5,7],11,2),('B30',[2,3,5],7,3),('B6',[2,3],5,6)):
    sw,sn,ck=count(info,g,nb,5); print(f'{nm}: {ck} clocks, ~{sw} switches, ~{sn} snap units (N=5 operands)')
A=[2,3,5,7,11,13]; print('single bank 2..13: %d clocks, ~%d switches, ~%d snap units (tree only)'%(len(A),sum(4*m*m for m in A),sum(4*m for m in A)))
print('digital reference: 5-operand sum of 15-bit numbers is about 3 full-adder rows (~45-60 full adders, roughly 1.5-2k gates)  [rough, from memory]')
print('distinct cell sizes needed:',{'B30':[2,3,5,7],'B6':[2,3,5],'B210':[2,3,5,7,11]})
