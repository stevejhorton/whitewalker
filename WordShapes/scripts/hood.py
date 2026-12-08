"""Neighbourhood structure (Steve 2026-12-08): link each word to its nearest neighbours, find the neighbourhoods, ask if two models find the same ones.
Words: first 6,000 alphabetic words (len>=3) shared by GloVe-100 and fastText-300. Graph: each word -> 10 nearest neighbours, edges kept if either direction (symmetrised), weight = cosine. Neighbourhoods = Louvain communities (seeded).
Pre-registered:
 H1: GloVe and fastText partitions agree: adjusted mutual information > 0.40.
 H2: structure is hierarchical: a coarse partition (low resolution) is nearly nested in the fine one (each fine community lies >= 80% inside one coarse community, size-weighted).
 H3: bridge words (neighbours spread over the most communities) are the ambiguous / abstract ones; I expect >= 6 of the top 15 bridges to be words a person would call polysemous or abstract (judged by me, shown in full).
 H4: neighbourhoods are real, not just density: shuffle control (random rewiring with same degrees) gives modularity at least 0.25 below the real one.
My guess: H1 holds narrowly (~0.45), H2 fails (partitions at different resolution cross-cut), H3 holds, H4 holds.
Reported even if wrong."""
import numpy as np, networkx as nx, json
from sklearn.metrics import adjusted_mutual_info_score as ami
def load(fn,n=50000):
    D={}
    with open(fn,encoding='utf8') as f:
        next(f)
        for l in f:
            q=l.rstrip().split(' ')
            if q[0].isalpha() and len(q[0])>=3 and q[0] not in D: D[q[0]]=np.asarray(q[1:],dtype=np.float32)
            if len(D)>=n: break
    return D
G=load('glove100.txt'); F=load('ft300.txt')
words=[w for w in G if w in F][:6000]; N=len(words)
def graph(D,k=10):
    X=np.vstack([D[w] for w in words]); X-=X.mean(0); U=X/np.linalg.norm(X,axis=1,keepdims=True)
    S=U@U.T; np.fill_diagonal(S,-9); nb=np.argpartition(-S,k,axis=1)[:,:k]
    g=nx.Graph(); g.add_nodes_from(range(N))
    for i in range(N):
        for j in nb[i]: g.add_edge(i,int(j),weight=float(S[i,j]))
    return g,nb
def comm(g,res,seed=1): 
    c=nx.community.louvain_communities(g,weight='weight',resolution=res,seed=seed); lab=np.zeros(N,int)
    for a,s in enumerate(c):
        for i in s: lab[i]=a
    return lab,nx.community.modularity(g,c,weight='weight',resolution=res)
gG,nbG=graph(G); gF,nbF=graph(F)
lG,mG=comm(gG,1.0); lF,mF=comm(gF,1.0)
print(f'words {N}; GloVe: {lG.max()+1} neighbourhoods, modularity {mG:.2f}; fastText: {lF.max()+1}, modularity {mF:.2f}')
a=ami(lG,lF); print(f'H1  GloVe vs fastText partition AMI {a:.2f}  (pass >0.40)')
lG2,_=comm(gG,1.0,seed=2); print(f'    same model, different seed AMI {ami(lG,lG2):.2f} (ceiling for how repeatable the method is)')
# hierarchy
lc,mc=comm(gG,0.3); lf,mf=comm(gG,2.0)
def nested(fine,coarse):
    tot=0
    for c in set(fine): m=fine==c; tot+=np.bincount(coarse[m]).max()
    return tot/len(fine)
print(f'H2  coarse (res 0.3): {lc.max()+1} groups; fine (res 2.0): {lf.max()+1} groups; share of fine groups inside one coarse group {nested(lf,lc):.0%} (pass >=80%)')
# bridges
def spread(lab,nb):
    return np.array([len(set(lab[nb[i]])) for i in range(N)])
sp=spread(lG,nbG); o=np.argsort(-sp,kind='stable')
bet=nx.betweenness_centrality(gG,k=400,weight=None,seed=0); ob=sorted(bet,key=lambda i:-bet[i])
print('H3  most-spread neighbour sets:',[(words[i],int(sp[i])) for i in o[:15]])
print('    highest betweenness:',[words[i] for i in ob[:15]])
# shuffle control
g0=nx.Graph(); g0.add_nodes_from(range(N)); 
edges=[(u,v) for u,v in gG.edges()]; rng=np.random.default_rng(0)
h=nx.Graph(gG); nx.double_edge_swap(h,nswap=5*len(edges),max_tries=50*len(edges),seed=0)
for u,v in h.edges(): h[u][v]['weight']=1.0
cs=nx.community.louvain_communities(h,seed=1); print(f'H4  rewired control modularity {nx.community.modularity(h,cs):.2f} vs real {mG:.2f}')
# describe neighbourhoods
deg=dict(gG.degree(weight='weight')); out={}
sizes=np.bincount(lG); order=np.argsort(-sizes)
print('\nlargest neighbourhoods (hub words = highest weighted degree):')
for c in order[:25]:
    idx=np.where(lG==c)[0]; hub=sorted(idx,key=lambda i:-deg[i])[:7]
    # best match in fastText partition
    m=np.bincount(lF[idx]).max()/len(idx)
    print(f'  #{c:2d} size {len(idx):4d}  fastText agrees on {m:.0%}: {", ".join(words[i] for i in hub)}')
json.dump({'words':words,'lG':lG.tolist(),'lF':lF.tolist(),'edges':[(u,v,gG[u][v]['weight']) for u,v in gG.edges()]},open('hood.json','w'))
