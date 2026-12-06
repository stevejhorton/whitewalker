import nltk, json, collections, random, re
nltk.data.path.insert(0, '/home/claude/emb/wn/nltk_data')
from nltk.corpus import wordnet as wn
def load_words(p):
    S = set()
    with open(p, encoding='utf8') as f:
        next(f)
        for l in f: S.add(l.split(" ", 1)[0])
    return S
GW, FW = load_words('glove100.txt'), load_words('ft300.txt')
ok = lambda w: re.fullmatch(r'[a-z]{3,}', w) and w in GW and w in FW
def head(s):                                   # most frequent single-word lemma of a synset that both models know
    c = [(l.count(), l.name()) for l in s.lemmas() if ok(l.name())]
    return max(c)[1] if c else None
rels = {'is-a (noun)': lambda s: s.hypernyms() if s.pos() == 'n' else [],
        'is-a (verb)': lambda s: s.hypernyms() if s.pos() == 'v' else [],
        'has-part': lambda s: s.part_meronyms(), 'has-member': lambda s: s.member_meronyms(),
        'made-of': lambda s: s.substance_meronyms(), 'entails': lambda s: s.entailments(),
        'topic-of': lambda s: s.topic_domains()}
random.seed(0); out = []
for name, f in rels.items():
    ps = set()
    for s in wn.all_synsets():
        a = head(s)
        if not a: continue
        for r in f(s):
            b = head(r)
            if b and a != b: ps.add((a, b))
    ps = sorted(ps); random.shuffle(ps); ps = ps[:600]
    print(f"{name:14s} {len(ps):4d} pairs   e.g. {ps[:4]}")
    out += [dict(type=name, a=a, b=b, src='wordnet') for a, b in ps]
# the 14 analogy types, as before (original casing allowed)
cur = None; an = collections.OrderedDict()
for line in open('questions-words.txt'):
    if line.startswith(':'): cur = line[2:].strip(); an[cur] = set(); continue
    a, b, c, d = line.split(); an[cur].update([(a, b), (c, d)])
for t, ps in an.items():
    out += [dict(type=t, a=a, b=b, src='analogy') for a, b in sorted(ps)]
json.dump(out, open('pairs.json', 'w'))
print(len(out), "pairs,", len({o['type'] for o in out}), "types")
