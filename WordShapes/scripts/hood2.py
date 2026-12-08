"""hood2: (a) neighbour-level agreement between GloVe and fastText, (b) a picture of the neighbourhoods.
Pre-registered: mean overlap of the two models' 10-nearest-neighbour sets > 0.30 (Jaccard); pairs sharing a GloVe neighbourhood share a fastText one at least 3x chance."""
import json,numpy as np
src=open('hood.py').read().split("gG,nbG=graph(G)")[0]; exec(src)
gG,nbG=graph(G); gF,nbF=graph(F)
j=np.mean([len(set(nbG[i])&set(nbF[i]))/len(set(nbG[i])|set(nbF[i])) for i in range(N)])
print(f'mean 10-NN Jaccard GloVe vs fastText: {j:.2f}; words sharing >=3 of 10 neighbours: {np.mean([len(set(nbG[i])&set(nbF[i]))>=3 for i in range(N)]):.0%}')
d=json.load(open('hood.json')); lG=np.array(d['lG']); lF=np.array(d['lF'])
rng=np.random.default_rng(0); a=rng.integers(0,N,200000); b=rng.integers(0,N,200000)
sg=lG[a]==lG[b]; both=(lF[a]==lF[b])&sg; chance=np.mean(lF[a]==lF[b])
print(f'P(same fastText hood | same GloVe hood) = {both.sum()/sg.sum():.2f}; chance {chance:.2f}; ratio {both.sum()/sg.sum()/chance:.1f}x')
from sklearn.manifold import TSNE
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
X=np.vstack([G[w] for w in words]); X-=X.mean(0); X/=np.linalg.norm(X,axis=1,keepdims=True)
Y=TSNE(2,perplexity=40,init='pca',random_state=0).fit_transform(X)
deg=dict(gG.degree(weight='weight')); cm=plt.get_cmap('tab20')
fig,ax=plt.subplots(figsize=(11,11),dpi=110); ax.scatter(Y[:,0],Y[:,1],c=[cm(c%20) for c in lG],s=4,alpha=.6); ax.axis('off')
for c in range(lG.max()+1):
    idx=np.where(lG==c)[0]; hub=sorted(idx,key=lambda i:-deg[i])[:2]; cx=np.median(Y[idx],axis=0)
    ax.text(cx[0],cx[1],'/'.join(words[i] for i in hub),fontsize=11,weight='bold',ha='center',bbox=dict(fc='white',alpha=.7,ec='none',pad=1))
ax.set_title('6,000 words, coloured by neighbourhood (GloVe 10-nearest-neighbour graph)',fontsize=12); plt.tight_layout(); plt.savefig('hood_map.png')
