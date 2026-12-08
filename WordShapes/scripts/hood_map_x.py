"""Maps: same concepts, laid out separately in English, German, Spanish, Chinese vectors (t-SNE), all coloured by the ENGLISH neighbourhood of each concept."""
src=open('hood_x.py').read().split("for lang in ('de','es','zh'):")[0]; exec(src)
P={}
for lang in ('de','es','zh'):
    fw,Z=load_lang(lang); zi={w:i for i,w in enumerate(fw)}; Z50=pca(Z)
    seeds=[(ei[w],zi[t]) for w,t in SEED[lang].items() if w in ei and t in zi]; pairs=list(seeds)
    for it in range(8):
        Wr=proc(E50[[a for a,b in pairs]],Z50[[b for a,b in pairs]]); S=(E50@Wr)@Z50.T
        a2b=S.argmax(1); b2a=S.argmax(0); mut=[(i,j) for i,j in enumerate(a2b) if b2a[j]==i and S[i,j]>0.5]
        mut.sort(key=lambda p:-S[p[0],p[1]]); pairs=list(dict.fromkeys(seeds+mut[:3000+1000*it]))
    P[lang]={i:(fw[j],prep_row) for i,j in pairs for prep_row in [Z[j]]}
common=sorted(set.intersection(*[set(P[l]) for l in P]))
print('concepts in all four languages:',len(common))
UE=prep(EX[common]); g,nb=knn_graph(UE); lab_=lab(g); print('English neighbourhoods on this set:',lab_.max()+1)
deg=dict(g.degree(weight='weight'))
from sklearn.manifold import TSNE
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
cm=plt.get_cmap('tab20'); fig,axs=plt.subplots(2,2,figsize=(14,14),dpi=100)
sets={'English (GloVe)':UE}
for l,nm in (('de','German'),('es','Spanish'),('zh','Chinese')): sets[nm]=prep(np.stack([P[l][i][1] for i in common]))
words={'English (GloVe)':[EW[i] for i in common],'German':[P['de'][i][0] for i in common],'Spanish':[P['es'][i][0] for i in common],'Chinese':[P['zh'][i][0] for i in common]}
big=[c for c in range(lab_.max()+1) if (lab_==c).sum()>=25]
# agreement stat: how tightly does each English neighbourhood cluster in each language's own layout (mean distance to centroid / overall spread)
for ax,(nm,U) in zip(axs.ravel(),sets.items()):
    Y=TSNE(2,perplexity=30,init='pca',random_state=0).fit_transform(U); Y=(Y-Y.mean(0))/Y.std()
    ax.scatter(Y[:,0],Y[:,1],c=[cm(c%20) for c in lab_],s=7,alpha=.7); ax.axis('off'); ax.set_title(nm,fontsize=15)
    tight=np.mean([np.linalg.norm(Y[lab_==c]-np.median(Y[lab_==c],axis=0),axis=1).mean() for c in big])/np.mean(np.linalg.norm(Y-np.median(Y,axis=0),axis=1))
    print(f'{nm}: neighbourhood spread / overall spread {tight:.2f} (1.0 = no clustering)')
    for c in big:
        idx=np.where(lab_==c)[0]; hub=sorted(idx,key=lambda i:-deg[i])[0]; cx=np.median(Y[idx],axis=0)
        ax.text(cx[0],cx[1],EW[common[hub]],fontsize=10,weight='bold',ha='center',bbox=dict(fc='white',alpha=.7,ec='none',pad=1))
plt.suptitle('Same concepts, laid out in each language\'s own vectors, coloured by English neighbourhood',fontsize=14); plt.tight_layout(); plt.savefig('hood_map_x.png')
import json; json.dump({'common':[EW[i] for i in common],'lab':lab_.tolist(),'de':words['German'],'es':words['Spanish'],'zh':words['Chinese']},open('hood_map_x.json','w'),ensure_ascii=False)
