"""Primitive one-word relations. Set before running:
 H1: each primitive has a tight offset direction (beats mismatched-pair control).
 H2: the direction agrees across models (after the earlier rotation).
 H3: a held-out pair is classified to the right primitive well above chance (1/N).
Pairs hand-written by me (a->b), no dictionary mixing; unknown words dropped."""
import numpy as np, json
src = open('library.py').read().split("pairs = json.load")[0]
exec(src)
P = {
'opposite':'hot cold,big small,up down,good bad,happy sad,fast slow,old new,high low,long short,rich poor,strong weak,light dark,hard soft,early late,open closed,full empty,true false,win lose,love hate,buy sell,push pull,day night,east west,north south,left right,in out,front back,wet dry,clean dirty,loud quiet',
'plural':'cat cats,dog dogs,car cars,tree trees,house houses,book books,child children,man men,woman women,bird birds,river rivers,city cities,country countries,king kings,queen queens,horse horses,table tables,school schools,boy boys,girl girls,town towns,song songs,star stars,road roads',
'past':'walk walked,play played,work worked,call called,look looked,want wanted,use used,help helped,start started,watch watched,go went,take took,see saw,make made,give gave,come came,run ran,eat ate,write wrote,speak spoke,know knew,find found,think thought,buy bought',
'more':'big bigger,small smaller,fast faster,slow slower,high higher,low lower,long longer,short shorter,old older,young younger,strong stronger,weak weaker,cold colder,hot hotter,hard harder,great greater,large larger,cheap cheaper,light lighter,tall taller,fresh fresher,smart smarter',
'most':'big biggest,small smallest,fast fastest,slow slowest,high highest,low lowest,long longest,short shortest,old oldest,young youngest,strong strongest,weak weakest,cold coldest,hot hottest,hard hardest,great greatest,large largest,cheap cheapest,tall tallest,smart smartest',
'female':'man woman,king queen,boy girl,father mother,brother sister,son daughter,husband wife,uncle aunt,nephew niece,prince princess,actor actress,lord lady,grandfather grandmother,sir madam,waiter waitress,groom bride,emperor empress,duke duchess,monk nun,wizard witch',
'young':'dog puppy,cat kitten,cow calf,horse foal,sheep lamb,pig piglet,duck duckling,goat kid,bear cub,lion cub,frog tadpole,deer fawn,swan cygnet,goose gosling,hen chick,man boy,woman girl',
'part':'car wheel,tree branch,house roof,book page,hand finger,foot toe,face nose,bird wing,fish fin,flower petal,clock hand,ship deck,city street,body arm,head eye,school classroom,keyboard key,shirt sleeve,year month,week day,hour minute',
'place':'france paris,germany berlin,italy rome,spain madrid,japan tokyo,china beijing,russia moscow,egypt cairo,greece athens,canada ottawa,england london,ireland dublin,norway oslo,sweden stockholm,poland warsaw,austria vienna,portugal lisbon,turkey ankara,cuba havana,peru lima',
'language':'france french,germany german,italy italian,spain spanish,japan japanese,china chinese,russia russian,greece greek,poland polish,sweden swedish,norway norwegian,portugal portuguese,turkey turkish,denmark danish,finland finnish,hungary hungarian',
'maker':'bake baker,teach teacher,paint painter,sing singer,write writer,dance dancer,play player,farm farmer,drive driver,run runner,work worker,swim swimmer,fight fighter,rule ruler,build builder,lead leader,speak speaker,read reader,own owner,buy buyer',
'cause':'fire burn,rain flood,knife cut,sun melt,wind blow,heat warm,cold freeze,war death,virus disease,smoke cough,joke laugh,sadness cry,hunger eat,fear run,pain scream,soap clean,anger shout',
'tool':'knife cut,pen write,brush paint,hammer nail,saw wood,spoon eat,key lock,needle sew,broom sweep,camera photo,clock time,scale weight,ruler measure,shovel dig,axe chop,drill hole,net fish,oven bake',
'made':'table wood,ring gold,window glass,shirt cotton,bridge steel,wall brick,coin metal,bottle plastic,sword iron,bread flour,wine grape,paper wood,road asphalt,shoe leather,sweater wool',
'sound':'dog bark,cat meow,cow moo,duck quack,sheep baa,pig oink,lion roar,bee buzz,snake hiss,owl hoot,horse neigh,frog croak,wolf howl,mouse squeak,bell ring,thunder rumble,rooster crow',
}
rel = {}
for k, s in P.items():
    L = []
    for t in s.split(','):
        a, b = t.split()
        va, vb, fa, fb = vec(G,gi,muG,PG,a), vec(G,gi,muG,PG,b), vec(F,fi,muF,PF,a), vec(F,fi,muF,PF,b)
        if any(x is None for x in (va,vb,fa,fb)): continue
        og, of = vb-va, fb-fa
        L.append((a, b, og/np.linalg.norm(og), of/np.linalg.norm(of)))
    rel[k] = L
names = [k for k in rel if len(rel[k]) >= 8]
print({k: len(rel[k]) for k in rel})
def mean_dir(M): m = M.mean(0); return m/np.linalg.norm(m)
def stack(k, j): return np.stack([x[j] for x in rel[k]])
res = {}
allG = np.vstack([stack(k,2) for k in names]); allF = np.vstack([stack(k,3) for k in names])
for k in names:
    for tag, j in (('G',2),('F',3)):
        M = stack(k, j); n = len(M)
        loo = np.array([M[i] @ mean_dir(np.delete(M, i, 0)) for i in range(n)])
        # control: same pairs' offsets sign-free shuffled across other relations
        others = np.vstack([stack(q, j) for q in names if q != k])
        ctl = np.array([others[rng.integers(len(others))] @ mean_dir(M) for _ in range(400)])
        res[(k,tag)] = (loo.mean(), ctl.mean())
# cross-model: GloVe mean rotated to fastText vs fastText mean
cross = {k: float((mean_dir(stack(k,2)) @ R) @ mean_dir(stack(k,3))) for k in names}
# leave-one-out classification, within model and across (train G means rotated -> classify F offsets)
def classify(tr_j, te_j, rot):
    ok = tot = 0; conf = {}
    for k in names:
        Mte = stack(k, te_j)
        for i in range(len(Mte)):
            best = None; bs = -9
            for q in names:
                Mt = stack(q, tr_j)
                if tr_j == te_j and q == k: Mt = np.delete(Mt, i, 0)
                d = mean_dir(Mt) @ (R if rot else np.eye(len(R)))
                s = Mte[i] @ d
                if s > bs: bs, best = s, q
            tot += 1; ok += best == k; conf[(k,best)] = conf.get((k,best),0)+1
    return ok/tot, conf
accG, cG = classify(2,2,False); accF, cF = classify(3,3,False); accX, cX = classify(2,3,True)
print('chance', 1/len(names))
print('rel      lenG tightG ctlG | tightF ctlF | cross')
for k in names: print(f'{k:9s}{len(rel[k]):3d} {res[(k,"G")][0]:.2f} {res[(k,"G")][1]:.2f} | {res[(k,"F")][0]:.2f} {res[(k,"F")][1]:.2f} | {cross[k]:.2f}')
print('LOO acc G', round(accG,2), 'F', round(accF,2), 'G->F', round(accX,2))
D = np.array([[mean_dir(stack(a,2)) @ mean_dir(stack(b,2)) for b in names] for a in names])
print('most similar relation pairs (GloVe mean dirs):')
iu = [(D[i,j], names[i], names[j]) for i in range(len(names)) for j in range(i+1,len(names))]
for s,a,b in sorted(iu, reverse=True)[:6]: print(f'  {a}~{b} {s:.2f}')
miss = sorted(((v,k) for k,v in cG.items() if k[0]!=k[1]), reverse=True)[:6]; print('top confusions (G):', miss)
json.dump({'names':names,'n':{k:len(rel[k]) for k in names},'tight':{k:[res[(k,'G')][0],res[(k,'G')][1],res[(k,'F')][0],res[(k,'F')][1]] for k in names},'cross':cross,'acc':[accG,accF,accX],'D':D.tolist()}, open('prim.json','w'))
print('--- opposite as an axis (sign-free) ---')
for tag,j in (('G',2),('F',3)):
    M = stack('opposite', j); 
    # align signs to the first principal axis
    u = np.linalg.svd(M, full_matrices=False)[2][0]
    s = np.sign(M @ u); Ms = M * s[:,None]
    loo = np.mean([Ms[i] @ mean_dir(np.delete(Ms,i,0)) for i in range(len(Ms))])
    others = np.vstack([stack(q,j) for q in names if q!='opposite'])
    ctl = np.mean([abs(others[rng.integers(len(others))] @ mean_dir(Ms)) for _ in range(400)])
    print(tag, 'axis tightness', round(loo,2), 'control |cos|', round(ctl,2))
