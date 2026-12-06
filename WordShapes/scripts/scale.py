"""Set before running. Pairs (positive pole, negative pole) with comparatives/superlatives in vocab.
 H_intensify: offsets of pos-pole (big>bigger) and neg-pole (small>smaller) share a direction (cos > 0.5).
 H_scale: they point opposite along the pole axis (cos < 0 and projections on the pole axis have opposite sign).
 Either may be partly true: report the split of the offset into a shared part and a pole-axis part."""
import numpy as np
src = open('library.py').read().split("pairs = json.load")[0]; exec(src)
poles = 'big small,tall short,high low,strong weak,fast slow,hot cold,long short,old young,hard soft,heavy light,rich poor,deep shallow,wide narrow,thick thin,large small,warm cool,loud quiet,bright dark,safe dangerous,easy hard,near far,fresh stale,clean dirty,happy sad'.split(',')
sup = {'big':'biggest','small':'smallest','tall':'tallest','short':'shortest','high':'highest','low':'lowest','strong':'strongest','weak':'weakest','fast':'fastest','slow':'slowest','hot':'hottest','cold':'coldest','long':'longest','old':'oldest','young':'youngest','hard':'hardest','soft':'softest','heavy':'heaviest','light':'lightest','rich':'richest','poor':'poorest','deep':'deepest','shallow':'shallowest','wide':'widest','narrow':'narrowest','thick':'thickest','thin':'thinnest','large':'largest','warm':'warmest','cool':'coolest','loud':'loudest','quiet':'quietest','bright':'brightest','dark':'darkest','safe':'safest','dangerous':'most','easy':'easiest','near':'nearest','far':'farthest','fresh':'freshest','clean':'cleanest','dirty':'dirtiest','happy':'happiest','sad':'saddest'}
def comp(w):
    if w.endswith('e'): return w+'r'
    if w.endswith('y'): return w[:-1]+'ier'
    if len(w)==3 and w[1] in 'aeiou' and w[2] not in 'aeiouwy': return w+w[2]+'er'
    return w+'er'
for tag,(X,idx,mu,P) in (('G',(G,gi,muG,PG)),('F',(F,fi,muF,PF))):
    def v(w): return vec(X,idx,mu,P,w)
    rows = []
    for t in poles:
        p,n = t.split(); 
        vs = [v(w) for w in (p,n,comp(p),comp(n))]
        if any(x is None for x in vs): continue
        rows.append((p,n,*vs))
    ax = np.stack([r[2]-r[3] for r in rows]); axis = ax.mean(0); axis/=np.linalg.norm(axis)   # pos minus neg, from base words
    Op = np.stack([r[4]-r[2] for r in rows]); On = np.stack([r[5]-r[3] for r in rows])
    mp, mn = Op.mean(0), On.mean(0)
    cosd = mp@mn/np.linalg.norm(mp)/np.linalg.norm(mn)
    shared = (mp+mn)/2; scalep = (mp-mn)/2
    print(tag, 'n pole pairs', len(rows), '| cos(big>bigger dir, small>smaller dir) %.2f' % cosd)
    print('   projection on pole axis: pos-pole offsets %+.3f  neg-pole offsets %+.3f' % (np.mean(Op@axis), np.mean(On@axis)))
    print('   offset = shared part (norm %.2f) + pole-axis part (norm %.2f)  [of mean offset norm %.2f]' % (np.linalg.norm(shared), np.linalg.norm(scalep), (np.linalg.norm(mp)+np.linalg.norm(mn))/2))
    # per-pair: fraction where neg-pole offset points along the shared direction
    s = shared/np.linalg.norm(shared)
    print('   per-pair cos to shared dir: pos %.2f  neg %.2f' % (np.mean([(o/np.linalg.norm(o))@s for o in Op]), np.mean([(o/np.linalg.norm(o))@s for o in On])))
    # superlative: does -est from small go the same way as -er from small?
    rs = []
    for p,n,*_ in rows:
        for w in (p,n):
            a,b,c = v(w), v(comp(w)), v(sup[w]) if w in sup and sup[w] in idx else None
            if c is None: continue
            rs.append(((b-a)/np.linalg.norm(b-a))@((c-b)/np.linalg.norm(c-b)))
    print('   comparative step (base>-er) vs next step (-er>-est): mean cos %.2f' % np.mean(rs))
