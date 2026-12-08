"""Greek: record core shapes, find the best-matching English word from shapes alone (Steve's idea). Modern Greek (spaCy el_core_news_lg), not Ancient.
Method as xrot_zh.py (50-d PCA, Procrustes seeded with my Greek translations of the 108 anchors, grown by mutual-nearest-neighbour self-learning; test words never seeds).
 H1: held-out P@10 > 0.3 of 10k English words.
 H2: Greek distinctions land on different English words: αγάπη has 'love' in its top 3 (and φιλία has 'friendship'); έρωτας has 'love' lower than αγάπη does, and shows more passion/desire/romance words.
 H3: χρόνος -> 'time' or 'year' words; καιρός -> weather/season/moment words (not the same list as χρόνος); λέξη -> 'word'; λόγος -> speech/reason/argument words.
Reported even if wrong."""
import numpy as np, re
from spacy.vocab import Vocab
def L2(x): return x/(np.linalg.norm(x,axis=-1,keepdims=True)+1e-12)
s=open('xling3.py').read(); A_=s.split('A_ = """')[1].split('"""')[0]; T_=s.split('T_ = """')[1].split('"""')[0]
GR="""water νερό|fire φωτιά|sun ήλιος|moon φεγγάρι|tree δέντρο|house σπίτι|city πόλη|country χώρα|river ποτάμι|sea θάλασσα|mountain βουνό|road δρόμος|book βιβλίο|school σχολείο|friend φίλος|mother μητέρα|father πατέρας|child παιδί|man άνδρας|woman γυναίκα|king βασιλιάς|queen βασίλισσα|dog σκύλος|cat γάτα|horse άλογο|bird πουλί|fish ψάρι|day ημέρα|night νύχτα|year έτος|time χρόνος|life ζωή|death θάνατος|love αγάπη|war πόλεμος|peace ειρήνη|money χρήματα|work δουλειά|game παιχνίδι|music μουσική|word λέξη|name όνομα|hand χέρι|head κεφάλι|good καλός|bad κακός|new νέος|old παλιός|young νεαρός|hot ζεστός|cold κρύος|long μακρύς|short κοντός|high ψηλός|low χαμηλός|fast γρήγορος|slow αργός|happy χαρούμενος|sad λυπημένος|strong δυνατός|weak αδύναμος|rich πλούσιος|poor φτωχός|dark σκοτεινός|true αληθινός|free ελεύθερος|empty άδειος|full γεμάτος|easy εύκολος|beautiful όμορφος|clean καθαρός|dirty βρώμικος|red κόκκινος|blue μπλε|green πράσινος|white άσπρος|black μαύρος|eat τρώω|drink πίνω|sleep κοιμάμαι|run τρέχω|see βλέπω|hear ακούω|speak μιλάω|think σκέφτομαι|know ξέρω|give δίνω|take παίρνω|come έρχομαι|go πηγαίνω|live ζω|die πεθαίνω|kill σκοτώνω|find βρίσκω|buy αγοράζω|sell πουλάω|open ανοίγω|close κλείνω|win κερδίζω|lose χάνω|help βοηθάω|write γράφω|read διαβάζω|learn μαθαίνω|teach διδάσκω|build χτίζω|break σπάω|cut κόβω|hurt πληγώνω|pain πόνος|large μεγάλος|small μικρός|heavy βαρύς|sick άρρωστος|fear φόβος|anger θυμός|joy χαρά|truth αλήθεια|stone πέτρα|wind άνεμος|rain βροχή|snow χιόνι|milk γάλα|bread ψωμί|body σώμα|blood αίμα|voice φωνή|door πόρτα|window παράθυρο|table τραπέζι|chair καρέκλα|ship πλοίο|bridge γέφυρα|garden κήπος|church εκκλησία|doctor γιατρός|teacher δάσκαλος|soldier στρατιώτης|student φοιτητής"""
TR={r.split()[0]:r.split()[1] for r in GR.split('|')}
anch=[r.split()[0] for r in A_.split('|')]; tests=[r.split()[0] for r in T_.split('|')]
EW,EX=[],[]
with open('glove100.txt',encoding='utf8') as f:
    next(f)
    for l in f:
        if len(EW)>=10000: break
        q=l.rstrip().split(' ')
        if q[0].isalpha() and len(q[0])>=3: EW.append(q[0]); EX.append(np.asarray(q[1:],dtype=np.float32))
EX=np.vstack(EX); ei={w:i for i,w in enumerate(EW)}; mE=EX.mean(0); _,_,Vt=np.linalg.svd(EX-mE,full_matrices=False); E=L2((EX-mE)@Vt[:50].T)
V=Vocab().from_disk('/tmp/el/x/el_core_news_lg/el_core_news_lg-3.8.0/vocab'); gr=re.compile(r'^[Ͱ-Ͽἀ-῿]{2,}$')
rows={}
for h in V.vectors.keys():
    w=V.strings[h]
    if w and gr.match(w): rows[w]=V.vectors.key2row[h]
need=set(TR.values())|{'αγάπη','έρωτας','φιλία','στοργή','χρόνος','καιρός','ώρα','λέξη','λόγος','ρήμα','γνώση','σοφία','κόσμος','ζωή','βίος','αλήθεια','ψυχή','πνεύμα'}
zw=[w for w,r in sorted(rows.items(),key=lambda x:x[1]) if r<80000][:10000]
for w in need:
    if w in rows and w not in zw: zw.append(w)
print('Greek words available',len(rows),'| missing needed:',[w for w in need if w not in rows])
ZX=np.stack([V.vectors.data[rows[w]] for w in zw]); zi={w:i for i,w in enumerate(zw)}; mZ=ZX.mean(0); _,_,Vt=np.linalg.svd(ZX-mZ,full_matrices=False); Z=L2((ZX-mZ)@Vt[:50].T)
def proc(X,Y): U,_,Vt=np.linalg.svd(X.T@Y); return U@Vt
seeds=[(ei[w],zi[TR[w]]) for w in anch if w in ei and TR[w] in zi]; print('seed pairs',len(seeds))
pairs=list(seeds)
for it in range(8):
    Wr=proc(E[[a for a,b in pairs]],Z[[b for a,b in pairs]]); S=(E@Wr)@Z.T
    a2b=S.argmax(1); b2a=S.argmax(0); mut=[(i,j) for i,j in enumerate(a2b) if b2a[j]==i and S[i,j]>0.5]
    pairs=list(dict.fromkeys(seeds+sorted(mut)[:3000+1000*it]))
Wr=proc(E[[a for a,b in pairs]],Z[[b for a,b in pairs]]); S=(E@Wr)@Z.T
tt=[(w,zi[TR[w]]) for w in tests if w in ei and TR[w] in zi]; rk=[int(np.sum(S[ei[w]]>S[ei[w],j]))+1 for w,j in tt]
print(f'dict {len(pairs)} | held-out {len(tt)}: P@1 {np.mean([r==1 for r in rk]):.2f} P@10 {np.mean([r<=10 for r in rk]):.2f} median rank {int(np.median(rk))} of {len(zw)}')
print('\nGreek word -> closest English words (shape only):')
for w,gloss in [('αγάπη','love (agape)'),('έρωτας','passion (eros)'),('φιλία','friendship (philia)'),('στοργή','affection (storge)'),('χρόνος','time (chronos)'),('καιρός','weather / right moment (kairos)'),('ώρα','hour'),('λέξη','word (lexi)'),('λόγος','reason/speech (logos)'),('γνώση','knowledge'),('σοφία','wisdom'),('κόσμος','world/people (kosmos)'),('ζωή','life (zoe)'),('βίος','life/livelihood (bios)'),('ψυχή','soul/spirit (psyche)'),('πνεύμα','spirit/mind (pneuma)')]:
    if w in zi:
        o=np.argsort(-S[:,zi[w]])[:9]; print(f'  {w} ({gloss}): {", ".join(EW[i] for i in o)}')
