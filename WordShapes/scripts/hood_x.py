"""Cross-language neighbourhoods (Steve 2026-12-08): do other languages carve meaning space into the same neighbourhoods as English?
Steps per language: align its vectors to English GloVe (50-d PCA, Procrustes seeded with my translations of the 108 anchors, grown by mutual nearest neighbours, as xrot_el.py);
keep the confident mutual pairs as 'same concept'; on that identical concept set build a 10-nearest-neighbour graph in each language's OWN original vectors, find Louvain neighbourhoods, compare.
Baseline: English GloVe vs English fastText on the same concept set (how much two models of ONE language disagree).
CAVEAT stated up front: the concept pairs come from the alignment itself, so they are biased toward words whose local geometry already matches; results are an upper bound.
Pre-registered:
 H1: German and Spanish partition agreement with English (AMI) is within 0.05 of the English-vs-English baseline or higher (cross-language gap no bigger than cross-model gap); Chinese and Korean fall more than 0.05 below it.
 H2: order of agreement: German >= Spanish > Chinese > Korean.
 H3: the grammar/function-word neighbourhoods are the least shared in every language.
Reported even if wrong."""
import numpy as np, networkx as nx, re, spacy, collections
from spacy.vocab import Vocab
from sklearn.metrics import adjusted_mutual_info_score as ami
def L2(x): return x/(np.linalg.norm(x,axis=-1,keepdims=True)+1e-12)
s=open('xling3.py').read(); A_=s.split('A_ = """')[1].split('"""')[0]
arows=[r.split() for r in A_.split('|')]; anch=[r[0] for r in arows]
zk=open('xzhko.py').read().split('ZK = """')[1].split('"""')[0]; ZKT={r.split()[0]:r.split() for r in zk.split('|')}
SEED={'de':{r[0]:r[3] for r in arows},'es':{r[0]:r[1] for r in arows},'zh':{w:ZKT[w][1] for w in anch if w in ZKT},'ko':{w:ZKT[w][2] for w in anch if w in ZKT}}
# English tables
def readtab(fn,n):
    W,X=[],[]
    with open(fn,encoding='utf8') as f:
        next(f)
        for l in f:
            q=l.rstrip().split(' ')
            if q[0].isalpha() and len(q[0])>=3 and q[0] not in W: W.append(q[0]); X.append(np.asarray(q[1:],dtype=np.float32))
            if len(W)>=n: break
    return W,np.vstack(X)
EW,EX=readtab('glove100.txt',10000); ei={w:i for i,w in enumerate(EW)}; E50=None
FW,FX=readtab('ft300.txt',50000); fi={w:i for i,w in enumerate(FW)}
def pca(X,d=50): m=X.mean(0); _,_,Vt=np.linalg.svd(X-m,full_matrices=False); return L2((X-m)@Vt[:d].T)
E50=pca(EX)
def load_lang(l):
    if l in ('de','es'):
        V=Vocab().from_disk(f'/tmp/{l}/x/{l}_core_news_lg/{l}_core_news_lg-3.8.0/vocab'); pat=re.compile(r'^[A-Za-zäöüßÄÖÜáéíóúñÁÉÍÓÚÑ]{3,}$')
    else:
        V=Vocab().from_disk('/tmp/zh/x/zh_core_web_lg/zh_core_web_lg-3.8.0/vocab'); pat=re.compile(r'^[\u4e00-\u9fff]{1,4}$')
    k2r=V.vectors.key2row; ws=[]; rw=[]
    for h in V.vectors.keys():
        w=V.strings[h]
        if w and pat.match(w): ws.append(w); rw.append(k2r[h])
    cnt=collections.Counter(rw); o=sorted(range(len(ws)),key=lambda i:rw[i])
    keep=[i for i in o if cnt[rw[i]]==1 or l=='zh'][:10000]
    Z=np.stack([V.vectors.data[rw[i]] for i in keep]); return [ws[i] for i in keep],Z
def proc(X,Y): U,_,Vt=np.linalg.svd(X.T@Y); return U@Vt
def knn_graph(U,k=10):
    S=U@U.T; np.fill_diagonal(S,-9); nb=np.argpartition(-S,k,axis=1)[:,:k]; g=nx.Graph(); g.add_nodes_from(range(len(U)))
    for i in range(len(U)):
        for j in nb[i]: g.add_edge(i,int(j),weight=float(S[i,j]))
    return g,nb
def lab(g,seed=1):
    c=nx.community.louvain_communities(g,weight='weight',seed=seed); y=np.zeros(g.number_of_nodes(),int)
    for a,s_ in enumerate(c):
        for i in s_: y[i]=a
    return y
def prep(X): X=X-X.mean(0); return L2(X)
def compare(UA,UB,name,seedceil=False):
    gA,nA=knn_graph(UA); gB,nB=knn_graph(UB); la,lb=lab(gA),lab(gB)
    jac=np.mean([len(set(nA[i])&set(nB[i]))/len(set(nA[i])|set(nB[i])) for i in range(len(UA))])
    rng=np.random.default_rng(0); a=rng.integers(0,len(UA),100000); b=rng.integers(0,len(UA),100000); sa=la[a]==la[b]
    ratio=((lb[a]==lb[b])&sa).sum()/max(sa.sum(),1)/np.mean(lb[a]==lb[b])
    r=(ami(la,lb),jac,ratio,la.max()+1,lb.max()+1); print(f'  {name}: AMI {r[0]:.2f} | 10-NN Jaccard {r[1]:.2f} | same-hood pairs stay together {r[2]:.1f}x chance | hoods {r[3]} vs {r[4]}'); return la,lb,r
for lang in ('de','es','zh'):
    fw,Z=load_lang(lang); zi={w:i for i,w in enumerate(fw)}; Z50=pca(Z)
    seeds=[(ei[w],zi[t]) for w,t in SEED[lang].items() if w in ei and t in zi]; pairs=list(seeds)
    for it in range(8):
        Wr=proc(E50[[a for a,b in pairs]],Z50[[b for a,b in pairs]]); S=(E50@Wr)@Z50.T
        a2b=S.argmax(1); b2a=S.argmax(0); mut=[(i,j) for i,j in enumerate(a2b) if b2a[j]==i and S[i,j]>0.5]
        mut.sort(key=lambda p:-S[p[0],p[1]]); pairs=list(dict.fromkeys(seeds+mut[:3000+1000*it]))
    print(f'\n{lang}: vocab {len(fw)}, seeds {len(seeds)}, concept pairs {len(pairs)}')
    # concept set: English in GloVe top 10k and in fastText; keep up to 3000 best
    pr=[(i,j) for i,j in pairs if EW[i] in fi][:3000]; n=len(pr)
    UE=prep(EX[[i for i,j in pr]]); UF=prep(Z[[j for i,j in pr]]); UT=prep(FX[[fi[EW[i]] for i,j in pr]])
    print(f' concept set {n} words, e.g. {[(EW[i],fw[j]) for i,j in pr[200:206]]}')
    la,lf,r1=compare(UE,UF,'English GloVe vs '+lang)
    _,_,r0=compare(UE,UT,'baseline English GloVe vs English fastText (same words)')
    gE,_=knn_graph(UE); print(f'  seed ceiling English GloVe vs itself: AMI {ami(lab(gE,1),lab(gE,2)):.2f}')
    print(f'  gap to baseline: AMI {r1[0]-r0[0]:+.2f}')
