import numpy as np, json
src = open('library.py').read().split("pairs = json.load")[0]; exec(src)
sample = json.load(open('ext_sample.json'))
Fz = set('rest>restarting las>lashed found>foundation pop>pope there>therefore brand>brandy auto>automation her>heralded port>porters pre>prelude ill>illogical fell>fellow sea>seamless and>android las>lasts pro>progeny card>cardinals media>mediaeval too>tools top>topless out>outpost path>pathetic for>forested pain>painters line>linen rock>rockets off>offended unit>unites design>designations should>shoulders men>mentor the>thereof flu>flung'.split())
lab = [0 if f'{a}>{b}' in Fz else 1 for a,b in sample]
def auc(s, y):
    s=np.array(s); y=np.array(y); p=s[y==1]; n=s[y==0]
    return np.mean([(x>z)+0.5*(x==z) for x in p for z in n])
out = {}
for tag,(X,idx,mu,P) in (('G',(G,gi,muG,PG)),('F',(F,fi,muF,PF))):
    out[tag] = [float(vec(X,idx,mu,P,a)@vec(X,idx,mu,P,b)) for a,b in sample]
print('labelled true', sum(lab), 'accident', len(lab)-sum(lab))
for tag in 'GF':
    s = np.array(out[tag]); y = np.array(lab)
    print(tag, 'mean cos true %.2f accident %.2f  AUC %.2f' % (s[y==1].mean(), s[y==0].mean(), auc(s, lab)))
print('baseline AUC: short extension', round(auc([-(len(b)-len(a)) for a,b in sample], lab),2), '| long base', round(auc([len(a) for a,b in sample], lab),2))
avg = (np.array(out['G'])+np.array(out['F']))/2
print('avg-model AUC', round(auc(avg, lab),2))
# best threshold by Youden on this sample (descriptive only)
ths = np.linspace(0,0.8,33); best = max(ths, key=lambda t: np.mean((avg>t)[np.array(lab)==1]) - np.mean((avg>t)[np.array(lab)==0]))
print('threshold', round(best,2), 'recall true %.2f, accidents flagged true %.2f' % (np.mean((avg>best)[np.array(lab)==1]), np.mean((avg>best)[np.array(lab)==0])))
bad = [(round(float(s),2), f'{a}>{b}', l) for (a,b),s,l in zip(sample,avg,lab) if (s>best)!=(l==1)]
print('misses:', sorted(bad))
