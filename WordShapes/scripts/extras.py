exec(open('library.py').read().split("# ---- save library for glyph page ----")[0].replace("print(\"\\nHeld-out", "if False: print(\"\\nHeld-out").split("# ---- sweep of dictionary size")[0])
K = 24
DG = fit(OG, K); DF = fit(OF, K); DGr = DG @ R
print("in-sample explained variance, K=24: GloVe library on GloVe %.3f | fastText library on fastText %.3f" % (ev(OG, DG), ev(OF, DF)))
one = []
for t in range(len(types)):
    O = OG[ty == t]; m = O.mean(0); m /= np.linalg.norm(m); one.append(np.mean((O @ m) ** 2))
print("one atom per relation type (its own mean direction), in-sample: %.3f  <- the types are each their own element" % np.mean(one))
# fingerprints: how a type spreads over the 24 atoms
def fp(O, D):
    U = np.abs(omp_codes(O, D)); out = []
    for t in range(len(types)):
        v = U[ty == t].mean(0); out.append(v / np.linalg.norm(v))
    return np.stack(out)
FPg, FPf = fp(OG, DG), fp(OF, DGr)                     # fastText coded with GloVe's atoms rotated across
S = FPg @ FPf.T
same = np.mean(np.diag(S)); diff = np.mean(S[~np.eye(len(types), dtype=bool)])
acc = np.mean(S.argmax(1) == np.arange(len(types)))
print("fingerprint of a relation type (usage over the 24 shared atoms):")
print("  same type across models cos %.2f | different types %.2f | nearest fingerprint in the other model is the same type: %d/21 (chance 1/21)" % (same, diff, round(acc * 21)))
# within one model, split each type's pairs in half: do halves match each other?
hits = 0; a_h = []; b_h = []
for t in range(len(types)):
    idx = np.where(ty == t)[0]; rng2 = np.random.default_rng(t); rng2.shuffle(idx); h = len(idx) // 2
    Ua = np.abs(omp_codes(OG[idx[:h]], DG)).mean(0); Ub = np.abs(omp_codes(OG[idx[h:]], DG)).mean(0)
    a_h.append(Ua / np.linalg.norm(Ua)); b_h.append(Ub / np.linalg.norm(Ub))
Sh = np.stack(a_h) @ np.stack(b_h).T
print("  half vs half of the same pairs: nearest match is the same type: %d/21" % round(np.mean(Sh.argmax(1) == np.arange(len(types))) * 21))
# fingerprint similarity between types (GloVe), who sits near whom
Sg = FPg @ FPg.T; np.fill_diagonal(Sg, -1)
print("closest fingerprints:", "; ".join(f"{types[i]}~{types[Sg[i].argmax()]} {Sg[i].max():.2f}" for i in range(len(types))[:0]))
order = np.dstack(np.unravel_index(np.argsort(-np.triu(Sg, 1), axis=None), Sg.shape))[0][:6]
print("closest type pairs:", "; ".join(f"{types[i]}~{types[j]} {Sg[i,j]:.2f}" for i, j in order))
ex = {types[t]: [(keep[i][0]['a'], keep[i][0]['b']) for i in np.where(ty == t)[0][:5]] for t in range(len(types))}
json.dump(dict(types=types, counts=[int((ty == t).sum()) for t in range(len(types))], K=K, fpG=FPg.tolist(), fpF=FPf.tolist(), examples=ex,
               src=[keep[np.where(ty == t)[0][0]][0]['src'] for t in range(len(types))]), open('fingerprints.json', 'w'))
