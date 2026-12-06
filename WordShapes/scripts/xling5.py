"""Cross-language shape test. Set before running.
 Shape of a word = its cosine to ~110 anchor words (translated). No rotation or training.
 Pool = anchors + held-out test words (hurt, pain, large, small, ...). Match English word -> its translation among the whole pool by shape correlation
 (dimensions belonging to the two words themselves are masked). Chance ~1/150.
 H1: P@1 and P@5 far above chance in all three languages. H2: concrete everyday nouns transfer better than abstract or ambiguous words.
 Translations are mine (single-word, common sense). Spanish/French/German vectors are spaCy md (20k, independently trained, pruned: words may share vectors; shared ones are dropped)."""
import numpy as np, spacy, collections
LANG={}
src = open('library.py').read().split("pairs = json.load")[0]; exec(src)
A_ = """water agua eau Wasser|fire fuego feu Feuer|sun sol soleil Sonne|moon luna lune Mond|tree árbol arbre Baum|house casa maison Haus|city ciudad ville Stadt|country país pays Land|river río rivière Fluss|sea mar mer Meer|mountain montaña montagne Berg|road camino chemin Weg|book libro livre Buch|school escuela école Schule|friend amigo ami Freund|mother madre mère Mutter|father padre père Vater|child niño enfant Kind|man hombre homme Mann|woman mujer femme Frau|king rey roi König|queen reina reine Königin|dog perro chien Hund|cat gato chat Katze|horse caballo cheval Pferd|bird pájaro oiseau Vogel|fish pez poisson Fisch|day día jour Tag|night noche nuit Nacht|year año année Jahr|time tiempo temps Zeit|life vida vie Leben|death muerte mort Tod|love amor amour Liebe|war guerra guerre Krieg|peace paz paix Frieden|money dinero argent Geld|work trabajo travail Arbeit|game juego jeu Spiel|music música musique Musik|word palabra mot Wort|name nombre nom Name|hand mano main Hand|head cabeza tête Kopf|good bueno bon gut|bad malo mauvais schlecht|new nuevo nouveau neu|old viejo vieux alt|young joven jeune jung|hot caliente chaud heiß|cold frío froid kalt|long largo long lang|short corto court kurz|high alto haut hoch|low bajo bas niedrig|fast rápido rapide schnell|slow lento lent langsam|happy feliz heureux glücklich|sad triste triste traurig|strong fuerte fort stark|weak débil faible schwach|rich rico riche reich|poor pobre pauvre arm|dark oscuro sombre dunkel|true verdadero vrai wahr|free libre libre frei|empty vacío vide leer|full lleno plein voll|easy fácil facile leicht|beautiful hermoso beau schön|clean limpio propre sauber|dirty sucio sale schmutzig|red rojo rouge rot|blue azul bleu blau|green verde vert grün|white blanco blanc weiß|black negro noir schwarz|eat comer manger essen|drink beber boire trinken|sleep dormir dormir schlafen|run correr courir laufen|see ver voir sehen|hear oír entendre hören|speak hablar parler sprechen|think pensar penser denken|know saber savoir wissen|give dar donner geben|take tomar prendre nehmen|come venir venir kommen|go ir aller gehen|live vivir vivre leben|die morir mourir sterben|kill matar tuer töten|find encontrar trouver finden|buy comprar acheter kaufen|sell vender vendre verkaufen|open abrir ouvrir öffnen|close cerrar fermer schließen|win ganar gagner gewinnen|lose perder perdre verlieren|help ayudar aider helfen|write escribir écrire schreiben|read leer lire lesen|learn aprender apprendre lernen|teach enseñar enseigner lehren|build construir construire bauen|break romper casser brechen|cut cortar couper schneiden"""
T_ = """hurt lastimar blesser verletzen|pain dolor douleur Schmerz|large grande grand groß|small pequeño petit klein|heavy pesado lourd schwer|sick enfermo malade krank|fear miedo peur Angst|anger ira colère Wut|joy alegría joie Freude|truth verdad vérité Wahrheit|stone piedra pierre Stein|wind viento vent Wind|rain lluvia pluie Regen|snow nieve neige Schnee|milk leche lait Milch|bread pan pain Brot|body cuerpo corps Körper|blood sangre sang Blut|voice voz voix Stimme|door puerta porte Tür|window ventana fenêtre Fenster|table mesa table Tisch|chair silla chaise Stuhl|ship barco bateau Schiff|bridge puente pont Brücke|garden jardín jardin Garten|church iglesia église Kirche|doctor médico médecin Arzt|teacher maestro professeur Lehrer|soldier soldado soldat Soldat|student estudiante étudiant Student"""
T_ = T_ + "|want querer vouloir wollen|feel sentir sentir fühlen|say decir dire sagen|do hacer faire tun|move mover bouger bewegen|people gente gens Leute|thing cosa chose Ding|place lugar lieu Ort|before antes avant vor|after después après nach|far lejos loin weit|near cerca près nah|inside dentro dedans innen|more más plus mehr|very muy très sehr|same mismo même gleich|other otro autre andere|all todo tout alle|many muchos beaucoup viele|if si si wenn|now ahora maintenant jetzt|here aquí ici hier|when cuando quand wann|where donde où wo|I yo je ich|you tú tu du|not no pas nicht|but pero mais aber|with con avec mit|without sin sans ohne|then entonces alors dann|also también aussi auch|only solo seulement nur|between entre entre zwischen|never nunca jamais nie|always siempre toujours immer|against contra contre gegen|under debajo sous unter|over sobre sur über|during durante pendant während|since desde depuis seit|each cada chaque jeder|ice hielo glace Eis|snow nieve neige Schnee"
rows_ = [(r.split(), 'A') for r in A_.split('|')] + [(r.split(), 'T') for r in T_.split('|')]
nlps = {l: spacy.load(f'{l}_core_news_md') for l in ('es','fr','de')}
idx_l = {'es':1,'fr':2,'de':3}
def fvec(l, w):
    nlp = nlps[l]
    for c in (w, w.lower(), w.capitalize()):
        if nlp.vocab[c].has_vector: return nlp.vocab[c].vector.copy()
    return None
mu_l = {l: nlps[l].vocab.vectors.data.mean(0) for l in nlps}
def L2(x): return x/ (np.linalg.norm(x)+1e-12)
for lang in ('es','fr','de'):
    items = []
    for r, kind in rows_:
        e = vec(G, gi, muG, PG, r[0]); f = fvec(lang, r[idx_l[lang]])
        if e is None or f is None: continue
        items.append((r[0], r[idx_l[lang]], kind, e, L2(f - mu_l[lang])))
    # drop words whose foreign vector is identical to another pool word's (pruning collisions)
    cnt = collections.Counter(tuple(np.round(x[4][:6],5)) for x in items)
    drop = [x[1] for x in items if cnt[tuple(np.round(x[4][:6],5))] > 1]
    items = [x for x in items if x[1] not in drop]
    anc = [i for i,x in enumerate(items) if x[2]=='A']; n = len(items)
    E = np.stack([x[3] for x in items]); Fm = np.stack([x[4] for x in items]); E = E/np.linalg.norm(E,axis=1)[:,None]
    SE = E @ E[anc].T; SF = Fm @ Fm[anc].T            # n x |anc| shapes
    def corr(i, j):
        keep = [k for k,a in enumerate(anc) if a not in (i,j)]
        a, b = SE[i,keep], SF[j,keep]; a = a-a.mean(); b = b-b.mean(); return float(a@b/np.linalg.norm(a)/np.linalg.norm(b))
    C = np.array([[corr(i,j) for j in range(n)] for i in range(n)])
    rank = np.array([1+np.sum(C[i] > C[i,i]) for i in range(n)])
    print(f'{lang}: pool {n}, dropped (shared vectors) {len(drop)} | P@1 {np.mean(rank==1):.2f}  P@5 {np.mean(rank<=5):.2f}  P@10 {np.mean(rank<=10):.2f}  chance P@1 {1/n:.3f} | mean corr right {np.mean(np.diag(C)):.2f} vs wrong {np.mean(C[~np.eye(n,dtype=bool)]):.2f}')
    tmap = {x[0]: i for i,x in enumerate(items)}
    for w in ('hurt','pain','large','small'):
        if w in tmap:
            i = tmap[w]; best = np.argsort(-C[i])[:3]
            print(f'   {w}->{items[i][1]}: rank {rank[i]} of {n}, corr {C[i,i]:.2f} | top picks {[items[j][1] for j in best]}')
    if lang=='es':
        best = [items[i][0] for i in np.argsort(rank)[:12]]; worst = [items[i][0] for i in np.argsort(-rank)[:12]]
        print('   easiest(es):', best); print('   hardest(es):', worst)
    LANG[lang]=(C,items,rank,anc)
    allr = collections.defaultdict(list)
    for i,x in enumerate(items): allr[x[0]].append(rank[i])
    globals().setdefault('ALL', collections.defaultdict(list)); [ALL[w].extend(r) for w,r in allr.items()]
avg = sorted((np.mean(v), w) for w,v in ALL.items() if len(v)==3)
print('best across all 3 languages:', [w for _,w in avg[:12]]); print('worst across all 3:', [w for _,w in avg[-12:]])
