"""Set before running: H1: e-drop agent pairs (dance>dancer, drive>driver) have offsets as aligned with the regular -er direction as regular -er pairs are, and similar offset length.
 H2: after mapping 'r'->'er', 'd'->'ed', 'rs'->'ers' for e-final bases, the filter's kept-true rate on the labelled sample goes up without letting accidents in."""
import numpy as np
code = open('filt.py').read().split("# H2 neighbour test")[0]
exec(code.split("y = np.array(lab)")[0])      # loads data, suffix directions, judge()
def jn(a, b, rule_fix=True):
    e = b[len(a):]
    if rule_fix and a.endswith('e') and e in ('r','rs','d'): e = {'r':'er','rs':'ers','d':'ed'}[e]
    cs = np.mean([v(t,a)@v(t,b) for t in 'GF'])
    if cs <= 0.22: return False, 'far'
    if e in known:
        al = np.mean([((v(t,b)-v(t,a))/np.linalg.norm(v(t,b)-v(t,a)))@sd[(t,e)] for t in 'GF']); return al>0.25, 'suffix %.2f'%al
    if e in S and len(e)>=2:
        sm=[]
        for t in 'GF':
            s_=v(t,a)+v(t,e); sm.append(v(t,b)@(s_/np.linalg.norm(s_)))
        return np.mean(sm)>0.30, 'part %.2f'%np.mean(sm)
    return False, 'no-rule'
ed = 'dance dancer,drive driver,write writer,bake baker,ride rider,hike hiker,type typer,rule ruler,use user,rape raper'.split(',')[:-1]
rg = 'teach teacher,sing singer,play player,work worker,paint painter,farm farmer,swim swimmer,fight fighter,build builder,read reader,run runner,speak speaker'.split(',')
for t in 'GF':
    def rows(L):
        o=[]
        for p in L:
            a,b=p.split(); 
            if v(t,a) is None or v(t,b) is None: continue
            o.append(v(t,b)-v(t,a))
        return np.stack(o)
    O1, O2 = rows(ed), rows(rg)
    d1 = O1/np.linalg.norm(O1,axis=1)[:,None]; d2 = O2/np.linalg.norm(O2,axis=1)[:,None]
    m1 = d1.mean(0); m2 = d2.mean(0); n1 = np.linalg.norm(m1); n2 = np.linalg.norm(m2)
    print(t, 'agreement within: e-drop %.2f  regular %.2f | cos between the two mean directions %.2f | mean offset length e-drop %.2f regular %.2f' % (np.mean(d1@(m1/n1)), np.mean(d2@(m2/n2)), (m1/n1)@(m2/n2), np.linalg.norm(O1,axis=1).mean(), np.linalg.norm(O2,axis=1).mean()))
y = np.array(lab)
old = np.array([judge(a,b)[0] for a,b in sample]); new = np.array([jn(a,b)[0] for a,b in sample])
print('filter before fix: acc %.2f kept-true %.2f accidents-in %.2f' % (np.mean(old==(y==1)), old[y==1].mean(), old[y==0].mean()))
print('filter after fix : acc %.2f kept-true %.2f accidents-in %.2f' % (np.mean(new==(y==1)), new[y==1].mean(), new[y==0].mean()))
print('dance>dancer', jn('dance','dancer'), '| promise>promised', jn('promise','promised'), '| determine>determined', jn('determine','determined'))
