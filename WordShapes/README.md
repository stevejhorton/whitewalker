# WordShapes: do relationships between words have reusable "shapes"?

Exploratory investigation, started 2026-12-06 from a conversation between Steve Horton and Claude (Sonnet 5.5).
Status: **a set of small, honest tests, mostly confirming known results.** It is not a novelty claim and not a paper. Numbers below are from the scripts in `scripts/`; where a script was fixed after a mistake, the corrected number is the one listed (see "Corrections").

## The questions (Steve's)

1. Do the *shapes* of relationships between words look the same from model to model?
2. If so, can a trained model's relationship shapes **jumpstart** an untrained one before training (a small relative shift of the existing random weights, not copying them)?
3. Do ideas have atom-like shapes, with larger concepts built from smaller ones, like atoms and molecules? Can we tell whether a word is an "atom" or a "molecule"?
4. Do the atoms match across languages, so that a universal "alphabet" might exist?

## Results at a glance

| # | Test | Result | Script |
|---|------|--------|--------|
| A | Rotate GloVe-100 into fastText-300 space (50-d PCA, orthogonal Procrustes) | held-out word P@1 89.6%; controls about 0 | `align.py` |
| B | Jumpstart a tiny transformer (d=64, 2 layers, vocab 5,000, Brown corpus, 3 seeds, 1000 steps) with embeddings whose pairwise shape matches a trained model | shape-matched starts reach random's step-500 loss in about 130-175 steps; test loss about 0.14 nats lower; scrambled-shape control = random | `prep.py prep2.py train.py analyze.py PLAN.md` |
| C | Relation-type library (3,498 pairs, 21 types, sparse atoms) | same type across models cos 0.86 vs 0.38 for different types; 15/21 types identified across models; held-out explained variance 0.35 vs 0.22 random vs 0.32 atoms from shuffled pairs (so mostly generic geometry); composition ("soup") not supported | `collect.py library.py extras.py` |
| D | One-word primitives (hand-written pairs) | plural, past, more, most, maker are tight (within-type agreement 0.5-0.86); opposite, part, cause, tool are loose (0.06-0.25); held-out classification 71% (GloVe), 76% (fastText), 77% (GloVe to fastText) vs 8% chance | `prim.py` |
| E | "Molecule score" = cos(word, v(a)+v(b)) | true compounds 0.45/0.52 (GloVe/fastText) vs accidental splits 0.10/0.14 vs random about 0; model scores correlate r=0.83 | `mol.py` |
| F | Base + extension (car -> cars vs car -> carpet) | real extensions stay close to the base (cos 0.63 for -s); spelling-only ones do not (0.17); car/cars 0.80, car/carpet 0.12 (GloVe) | `ext.py` |
| G | Blind labelling of 80 base+extension pairs, labels written before scores | AUC 0.95 (GloVe 0.93, fastText 0.94); naive baselines 0.72 (extension length), 0.83 (base length). Full vocabulary: 7,772 pairs from 1,638 bases | `enumext.py score.py full.py` |
| H | Suffix-direction filter + dance/dancer fix | accuracy 0.82 -> 0.86 after mapping dropped-e spellings; dance->dancer matches teach->teacher (direction cos 0.81 GloVe, 0.94 fastText; same offset length) | `filt.py dancer.py` |
| I | Suffix directions predict derived words (top-10 of ~24k, GloVe) | -est 0.87 (random-direction control 0.07), -ness 0.64 (0.00), -ed 0.59 (0.17); -s and -es add little over the control | `sufx.py` |
| J | "-er" is two shapes | agent direction vs comparative direction cos 0.16 (GloVe) / 0.30 (fastText); unsupervised 2-means matches my seeds 100%; right sub-direction top-10 0.53/0.90 vs mixed -er 0.12/0.25 | `er.py er2.py` |
| K | Does "smaller" go the opposite way from "bigger"? | no: big->bigger and small->smaller directions cos 0.88/0.89; pole-axis part only 0.13 of 0.55 | `scale.py` |
| L | Cross-language shapes: similarity to about 110 translated anchor words, English vs Spanish/French/German (spaCy md, independently trained) | right translation first for 71% / 73% / 63% of about 139 words (chance 0.7%); hurt and pain first in all three languages; large and small do not match as single words | `xling.py` |
| M | Polysemy vs mismatch | WordNet sense count vs mean rank rho=0.26 overall, mostly verbs (0.36); about nothing for nouns/adjectives; most many-sense words still matched | `poly.py` |
| N | Zoom out: 13 hand-made groups | right group first for 85-92% (but only 13 choices, so not comparable to L); size-and-speed correlation 0.64-0.72 vs best wrong group 0.49-0.59 | `poly.py export2.py` |
| O | Suffix shapes across languages | anchor-shape method failed. After fitting a rotation (107 seed translations + self-learning, 2,400-2,800 pairs; held-out P@10 0.83-0.90 of 10,000 words) English suffix directions match foreign ones: plural 0.72 (es) / 0.60 (fr); agent 0.68 / 0.75 / 0.76 (es/fr/de); abstract noun 0.24-0.68. 7 of 10 checks ranked the right English suffix first of 17. Adverbs failed (French rank 15 of 17) | `xsuf2.py rot2.py` |
| P | NSM semantic primes (Wierzbicka/Goddard) as "atoms": do they match better across languages? | **No.** NSM words matched worse: P@1 0.27 vs 0.62 (p<0.001); content-only 0.35 vs 0.66 (p=0.001); function-like 0.18 vs 0.29 (p=0.19, small). Controls are not matched on frequency or abstractness, so this is evidence against the simple prediction, not a verdict on the theory | `nsm.py` |


## Later additions (same day)

| # | Test | Result | Script |
|---|------|--------|--------|
| Q | Do languages deviate from English in culture-specific ways? | About 80% of how a language's shapes differ from English is shared by all three (deviation correlations 0.64-0.78), i.e. an English-model/corpus effect. Language-specific parts were not interpretable. Prior art: Thompson, Roberts and Lupyan 2020 (Nature Human Behaviour; 1,010 meanings, 41 languages) found alignment varies with culture, history and geography | `cult.py` |
| R | Mother/father (Steve's prediction) | right word first of 181 in Spanish, French and German; king, queen, woman too. "child" weaker (6th es, 5th de) | `teach.py` |
| S | German "teach" pull toward fear/pain/joy/peace | Not a hub (mean similarity rank 58 of 108). The pull comes from my translation choice: *lehren* sits near Angst/Freude/Frieden/Schmerz (0.16-0.26) while *unterrichten* sits near Schule (0.43 vs 0.28) and not near the emotion words (-0.09 to 0.04). Lesson: map each concept to all its common translations | `teach.py` |
| T | Steve's prediction: German Eisbär sits closer to Eis and Bär than English "polar bear" to ice and bear | Not supported. Eisbär: Eis cos 0.41 rank 204, Bär 0.70 rank 4; English built vector (polar+bear): ice 0.48 rank 17, bear 0.84 rank 2 (built vector favors English on "bear"). Eisbär's nearest words are zoo animals. Eis also means ice cream | `eisbaer.py eisbaer2.py` |
| U | Is "ice" the same shape as "Eis"? | Yes: hielo rank 1 (corr 0.81), glace rank 1 (0.81), Eis rank 2-3 (0.70) of 181-183 | `xling5.py xling6.py export3.py` |
| V | Is Eisbär a third concept? (German shapes, spaCy lg) | Shape correlation with Bär 0.93, with Eis 0.59, with the average 0.93; random unrelated words about 0.00. Molecule score 0.73 (other German compounds 0.48-0.85). Heads dominate in 7 of 12 compounds. So Eisbär is mostly "bear" with an ice tint, not a clean third concept | `eis3.py` |

| W | Steve's idea: freeze the shape layout, train only the middle (tiny model, 3 seeds) | Frozen shape layout 5.63 test loss vs frozen random 7.47 and frozen scrambled 7.28 (both worse than the 6.03 most-common-word baseline, so the frozen controls are handicapped). But 0.50 worse than the trainable shape start (5.13) and worse than a free random start (5.27). Orthogonal ("shape-preserving") middle init did nothing (5.629 vs 5.631). My pre-registered H2 and H3 failed | `train2.py` |
| X | Overlay shapes, train everything, with a shape-keeping penalty (2 seeds; seed 1 stopped for time) | Free training bends the shapes: shape score 0.97 -> 0.64. Strong penalty (lam 300): 0.95 kept, loss 5.128 vs 5.131 free. Light penalty (lam 30): 0.87 kept, loss 5.101 (best, 0.03 better). Random start + penalty: shape 0.00 -> 0.95, loss 5.153 vs free random 5.275. Only the embedding layer is constrained; targets come from models trained on far more text | `train3.py` |
| Y | Is "thing" a hub? (Steve's idea: concepts that touch all shapes) | Mild. N10 (appearances in others' top-10) beats 82-97% of frequency-matched words in GloVe, but "something", "object", "entity" do not in fastText. Mean cosine to 44 noun anchors beats 93-94% of controls | `hub2.py` |
| Z | Shape of "thing" over 44 noun anchors | Closest love .55, time .49, man .49, life .48, word .42; farthest river, sea, sun, mountain. Abstract/time nouns 0.34 vs concrete 0.21 (GloVe). Profile GloVe vs fastText 0.71 (typical 0.69); French *chose* rank 1 of 1,201, Spanish *cosa* 5, German *Ding* 10 | `thing.py` |
| AA | Remove the "thing" direction, does cross-model matching improve? | No (my prediction was wrong). P@1 0.507 -> 0.516, same as a random frequency-near word (mean 0.526, range 0.48-0.59). Removing the top principal component helps more (0.567); "thing" overlaps it (cos 0.40 GloVe, 0.23 fastText) | `thing2.py` |

| AB | Does quantization damage shapes (GloVe-100, per-dimension uniform, embedding only)? | Shape score 0.999 (8 bits), 0.992 (4), 0.968 (3), 0.849 (2), 0.712 (1). Top-10 neighbour overlap 0.97/0.89/0.80/0.56/0.43. Tight relations keep 0.98 of their agreement at 4 bits, 0.72 at 2; loose relations 1.00 and 0.67, so atoms are not specially protected (my second prediction failed; loose ones sit near the noise floor). Weights and activations not tested | `quant.py` |

| AC | Can shapes break a model out of a training hole? (tiny model, 2 seeds; damage at step 300, then 600 steps) | Hole A (embedding table squashed to 3 components, val loss 6.1): putting the shape layout back recovers to the undamaged curve (5.19-5.20 vs 5.20 at +300; 5.14 at +600); doing nothing stays 0.16-0.18 behind (5.37, 5.26 at +600); the shape penalty alone halves the gap (5.27 at +300, 5.18 at +600), just short of my 0.10 threshold (0.099, 0.098). Hole B (attention weights re-drawn): barely a hole (5.44 right after, recovers by itself); reset does nothing, penalty ends 0.03 better than doing nothing and also better than the undamaged run, i.e. the regularizer effect from X, not an escape. Prediction H1 narrowly failed, H2 narrowly failed by the same 0.03, H3 held. Weak test of B; real plateaus (e.g. before attention learns context) not tested | `escape.py` |

| AD | Chinese and Korean shapes vs English (Steve: 'I assume so'; spaCy zh_core_web_lg 500k and ko_core_news_lg 200k vectors, same method as L, 139 words, no rotation) | Right translation first: Chinese 36%, Korean 26% (chance 0.7%); top-5 61% / 53%; top-10 73% / 63%. Lower than es/fr/de (63-73%). Nouns beat verbs/adjectives in both (44% vs 28%; 31% vs 20%). Pain ranked 3rd in both; hurt 29th zh, 5th ko; large 43rd / 37th (hard in every language). Confounds: my single translations (Korean homographs such as 새 bird/new, 말 horse/speech, 눈 snow/eye), different corpora, Chinese word segmentation, larger vector sets than es/fr/de. The size of the gap is unsettled; same-corpus vectors needed | `xzhko.py` |

| AE | "Large" vs synonyms across five languages (Steve: try "big"); any common translation counts as right, ~140 candidates | Rank of the right word, es/fr/de/zh/ko: large 7/49/15/46/37; big 3/2/4/3/6; huge 4/6/3/15/11; small 11/28/8/11/37; tiny 12/2/3/45/42. Big and large map to the same foreign words, so the difference is the English side: English "large" is the odd one. My earlier "size words are relative" explanation was half wrong ("big" is just as relative and matches) | `xbig.py` |
| AF | Reverse lookup: which English word is closest to the foreign "large"? (Steve: Chinese 大 vs a closer synonym) | Anchor-shape method (10,000 English words): Chinese 大 -> big 11th, large 2,410th; other languages mixed (large nearer than big in es, de). Predictions "big above large everywhere" and "top 10 = size words" failed (top 10 were degree/strength words; 108 anchors too coarse for 10,000 candidates) | `xrev.py` |
| AG | Same, by rotation (50-d Procrustes English->Chinese, 1,980-pair dict, held-out P@10 0.58, median rank 5 of 10,010) | Bare 大 lands near sports words (beat, match, qualifier; big 1,249th, large 7,182nd): as a single character it is a morpheme in 大胜/大赛/大学. Multi-character words land where expected: 巨大 -> enormous, huge 10th; 庞大 -> large 17th; 大型 -> large 183rd (facilities, installations: "large-scale"); 大规模 -> massive 3rd. So Chinese separates the English "large" (formal, scale) from colloquial "big"; single characters are unreliable vectors | `xrot_zh.py` |

| AH | "Hot link" test: does the summed shape of a dictionary definition land on its word? (2,834 WordNet nouns, GloVe-100, 20,000-word ranking) | Median rank 738 of 20,000 (shuffled control 7,482); P@1 0.4%, P@10 4.9%, P@100 20.7% (control 1.0%). My predictions: median under 100 (failed); longer glosses land worse (mild: 734, 677, 988, 1,726 by length bin; Spearman 0.02, mostly no). So a definition's sum lands in the right neighbourhood but is lossy; a usable "hot link" needs a learned codebook or dictionary, not just a sum of atoms | `hot.py` |

| AI | Learned "hot links" for concrete nouns (1,397 WordNet concrete concepts, definitions of about 5 words from a 1,020-word vocabulary; autoencoder with a d-number code; 2 seeds; 80/20 split) | A: summed-definition shape ranks the headword at median 833 of 20,000 for concrete nouns (all nouns 738), so my prediction (<400, names were the problem) failed. B: baseline (most common words) 0.07 R-precision on held-out concepts; held-out R-precision 0.10 (d=2), 0.11 (4), 0.23 (8), 0.40 (16), 0.54 (32), 0.60 (64); fully-right (>=0.8) only 0.5% to 17.5%; train R-precision 1.00 from d=8 (memorized). Predictions B1-B3 held. Caveat: d counts numbers, not bits; a 5-word definition from a 1,020-word vocabulary is about 40 bits, less than 8 numbers hold, so this is not yet a density gain, and the decoder stores the dictionary | `hot2.py` |

| AJ | Bit accounting for learned hot links (same 1,397 concrete concepts; learned code d numbers x b bits vs plain truncated definition, held-out concepts) | Plain wins from 16 bits up: at 32 bits plain keeps 0.66 of the definition vs 0.34 learned; at 48 bits 0.89 vs 0.36; at 64 bits 0.97 vs 0.43. Only at 8 bits does the learned code win (0.10 vs 0.00; one plain word costs about 9 bits). Quantizing the code to 4 bits costs under 0.02 (P2 held). Definitions cost 44 bits on average (7.5 kB for all); the encoder+decoder is 1,087 kB, 145x larger (P3 held). My P1 (plain wins at every budget) failed only at 8 bits. So the gain from a "hot link" is reuse (a symbol is an index of about 10 bits that replaces a 44-bit definition after the second use), not geometric compression of new ideas | `hot3.py` |

| AK | Autonomous single shape: a new 100-number vector (same size and space as every word) made from a definition by a learned map (ridge on the mean definition vector, 3,065 WordNet nouns, 80/20) | Held-out median rank 297 of 20,000 (plain sum 688; concrete only 335 vs 795), P@1 1.1%, P@100 32%, but top-10 neighbour overlap with the true word only 0.06 and cosine to the true vector 0.36 (random control 0.00). Predictions held (median <300 only just). A definition alone puts a new vector in the right region but not on the word; a usable autonomous shape probably needs usage (contexts) or training through a frozen model | `hot4.py` |

| AL | Steve's side question: jump-start with default answers (tiny model, 2 seeds; R random; UB output bias = log unigram frequency; BG = UB + embeddings from bigram statistics; BGx = BG with rows shuffled) | Mean val loss at step 50/100/200/500/1000: R 6.27/5.95/5.68/5.40/5.27; UB 6.03/5.77/5.56/5.35/5.23; BG 6.10/5.95/5.76/5.39/5.25; BGx 6.10/6.05/6.02/5.65/5.36. UB gives a modest early lead (0.24 at step 50, 0.04 at step 1000); my prediction of >=0.5 failed. BG was not better than UB at step 100 (prediction failed): its scale was untuned (start loss 16), so this does not test the bigram idea fairly. H3 held (all within 0.10 at 1000). Shape start (row B) led by 0.56 at step 50, a bigger jump-start than the frequency default | `default.py` |

| AM | Steve's f(x)-machine ideas (fx.py, fx3.py, fx4.py) and minimum-change edit of a random network toward shape targets (edit.py) | (1) Reading successors off a random 26-token net (argmax): separate weights give 12.9 distinct of 26 and a longest chain of 7.9; tied output = copy (all 26 fixed points). I predicted 16.5 distinct (wrong). (2) Numeric chain (output becomes next input): collapses at low gain (0% distinct at gain 0.5), 58-65% stay distinct at gain 2-3. (3) Real text: 3,827 Brown words have only 192 distinct top-1 successors and the top-1 successor covers 22% of followers, so collisions are the structure. (4) Independent random pairs: no collisions at 8 numbers per token (median pairs before collision: 2, 7, 24, 76 at 1-4 numbers; >=300 at 8); moving an input by 0.01 moves the output 1.2x. (5) edit.py: a minimum-norm edit of the last layer makes 26 chosen words hit their targets exactly (weight change 0.46 of ||W2||; my 0.30 limit failed) but changes other words' outputs a lot (held-out cosine before/after 0.41; single rank-one edit: 10% weight change moves others by a median 28%; my >0.90 prediction failed). Apparent held-out gain (true successor median rank 2864 -> 20) is the frequency effect: a constant output (average target for every word) beats it (median rank 3, top-100 share 0.89 vs 0.70). I first misread this as generalization | `fx.py`, `fx3.py`, `fx4.py`, `edit.py` |

| AN | Greek (Modern Greek, spaCy el_core_news_lg) shapes -> closest English words by rotation (Steve: a precise language's shapes should point at the best English match) | Held-out P@10 0.65, median rank 3 of 10,053 (better than Chinese 0.58). Hits: λέξη -> word, λόγος -> reason/explanation (different list), χρόνος -> time, γνώση -> knowledge, ζωή -> life, βίος -> names/poem/writes (biography-like, not 'life'), ώρα -> hour/night/morning. Misses (my predictions failed): αγάπη has 'love' 4th (not top 3), φιλία has no 'friendship' in its top 9, έρωτας has 'love' first (opposite of predicted), and agape/eros/philia are not separated (all land in a love/happiness/passion cluster); καιρός shows no weather words. Modern Greek usage is not classical usage; no Ancient Greek vectors tried | `xrot_el.py` |

| AO | Can a word's shape flag that it mixes several senses ("blur")? Two tests: (1) dispersion of the 30 nearest GloVe neighbours vs WordNet sense count (5,000+ words); (2) context clustering in Brown: 2-means split of each occurrence's mean-context vector, silhouette vs sense count (362 words) | (1) weak: Spearman 0.15 raw (my >0.2 failed), 0.19 after removing frequency (my >0.1 held; frequency suppresses the signal, my 'confound' prediction failed); mean dispersion 0.559 (1 sense) -> 0.600 (8-15 senses); 6/10 known polysemous words above the one-sense median (needed 70%): the dominant sense swallows the others (bat -> baseball, match -> tournament, bass -> music, spring -> seasons); blurriest words are not especially polysemous. (2) null: Spearman 0.02, silhouette about 0.27 in every sense-count bin (4/5 known words above the median, too few to count). Brown is small and 2-means on averaged contexts finds genre, not sense. WordNet sense counts are a noisy proxy. A fair test needs contextual (transformer) vectors or hand-labelled senses | `blur.py`, `blur2.py` |
| AP | Blur test on Steve's own list of 25 polysemous words (10 nouns, 10 verbs, 5 adjectives) plus his homonym examples (bank, bat, bark): dispersion of the 30 nearest GloVe neighbours vs frequency-matched controls | Against one-sense controls: 18/25 = 72% above the median (bar 70%, my guess 55-65% was wrong, I owned it in chat); nouns 7/10, verbs 7/10, adjectives 4/5; homonyms 3/3. But the control was unfair: one-sense words are tight by nature. Against controls of ANY sense count: 16/25 = 64%, mean percentile 63%, binomial p 0.115 (not significant). Hits: crane, wing, strike, heavy, light, key, grow. Misses: get (2nd percentile), hold, book, sweet, glass, mouth. Within his 25 the dispersion ranks sense count backwards (Spearman -0.31): frequent verbs like get/hold have tight neighbours (function words), so the metric reads 'distinct neighbour clusters', not 'number of senses'. No part-of-speech pattern (H2 held); homonyms scored no better than his set (H3 held) | `blur3.py`, `blur3b.py` |
| AQ | Neighbourhood structure (Steve's idea): 6,000 words shared by GloVe-100 and fastText-300, each linked to its 10 nearest neighbours, Louvain communities = 'neighbourhoods'; do two models carve the space the same way? | Neighbourhoods are real: 19 (GloVe) and 17 (fastText) with modularity 0.66 vs 0.22 after degree-preserving rewiring (H4 held). They read as topics: food, politics, sport, army, family, religion, money, transport, music, plus two grammar/function-word neighbourhoods (really/know/maybe; last/later/after). Hierarchical: 4 coarse groups, 36 fine, 90% of fine groups sit inside one coarse group (H2 held, my guess that it would fail was wrong). Two models agree only partly: partition AMI 0.25 (needed 0.40, failed; same model with another random seed gives 0.64, the ceiling), mean 10-NN Jaccard 0.28 (needed 0.30, narrow miss), same-neighbourhood pairs stay together 2.4x chance (needed 3x, failed); army/politics/family/transport agree best (45-60%), religion and function words worst. Bridge words are NOT especially ambiguous (completed, active, enter, shut, facility ...; H3 failed, at most 4 of 15). Map: `results/neighbourhoods/hood_map.png` | `hood.py`, `hood2.py` |

Predictions made before running: Steve 0 for 2 so far (Eisbär ice and bear halves); Claude's own expectation was half wrong too (expected the ice half to support Steve).

## What this does and does not show

- Relations between words sit in consistent directions, and those directions are similar across independently trained English models and across Spanish, French and German once rotated. All of that is consistent with published work.
- Grammatical relations (plural, past, comparative, agent, abstract noun) are crisp. Meaning relations (opposite, part, cause, tool) are blurry: no single arrow describes them.
- A decent atom/molecule signal exists: real extensions stay near the base word and share a suffix direction; spelling accidents do not. Function words behave as atoms (never real bases for the words that contain them). It is a group-level signal, not a per-word verdict.
- The concept-first reading holds up: "-er" splits into agent and comparative shapes, and "smaller" is "more small", not a reversed direction.
- The jumpstart result is narrow: a tiny model, embedding layer only, one corpus. It says nothing yet about real language models at scale.
- The NSM test did not find that "universal primes" are the crispest shapes in this method.

## Corrections log (mistakes made along the way)

- The first "C" condition replaced embeddings instead of nudging random ones as Steve described; added conditions P (rotate) and M (nudge toward shape).
- Relation-type chance level was printed as 0.6% (divided by 14); correct value is 9.0%.
- "peanut" (pea + nut) was put in the accidental-split list; it is a real compound. Moved before the reported numbers.
- The filter did not handle dropped-e spellings (dance -> dancer, promise -> promised); fixed (accuracy 0.82 -> 0.86).
- A single random-rotation control gave rank 1 by luck; replaced by 300 random rotations.
- Group-match numbers changed when masking became stricter (earlier 0.52-0.67 vs 0.39-0.47; now 0.64-0.72 vs 0.49-0.59). The later numbers are the ones in the table and on the page.
- Steve called A and B "proved". They are narrow demonstrations.
- A script named `enum.py` shadowed Python's standard library; renamed `enumext.py`.

## Prior art (quick search, not a full review)

- Natural Semantic Metalanguage, Wierzbicka and Goddard: about 65 proposed universal semantic primes; Leibniz's "alphabet of human thoughts".
- Mikolov, Yih, Zweig 2013, linguistic regularities as vector offsets.
- Mikolov et al. 2013, Conneau et al. 2018 (MUSE, word translation without parallel data), Soegaard et al. 2018 (limits, worse on morphologically rich languages).
- Moschella et al. 2023, relative representations (similarity to anchors as representation).
- Huh et al. 2024, the Platonic Representation Hypothesis.
- Also noted earlier: Relational Knowledge Distillation, Similarity-Preserving KD, Weight Selection, Mimetic Initialization (related initialization/transfer work).

What I did not find in the search (absence in a short search is not evidence of absence): the extension-cosine atom/molecule score, the -er agent/comparative split measured this way, and the single-word vs group comparison across languages.

## Limits

- Translations (about 180 words x 3 languages) were written by hand, one word per concept.
- Chinese and Korean (row AD) use spaCy zh_core_web_lg / ko_core_news_lg wheels (GitHub releases), loaded as vocab only (`Vocab().from_disk`) so no tokenizer packages are needed.
- Spanish/French/German vectors in the word test are small pruned sets (20,000 words) trained on news; English is GloVe (different corpus). Suffix tests use the larger 500,000-vector models.
- fastText builds vectors partly from letter chunks, so suffix results are easier there; GloVe is the cleaner test.
- Many test lists are hand-picked and small (10-30 pairs per type). The 80-pair blind sample's cutoff (0.22) was tuned on the same sample.
- Group lists (3-12 words) were hand-made.

## Open next steps

1. Pairs designed for composition (capital-of plus nationality adjective, plural plus gender) to test whether offsets add.
2. Matched controls for the NSM test (same frequency and abstractness as the primes), and more than 40 primes.
3. Layer-wise probing on a small pretrained language model (relations across layers, training-order effects); the sandbox could not download these, so this needs a local run.
4. **Scale test (`scripts/scale_test.py`, for a local run):** does the shape-start lead shrink to zero with a bigger model and many more steps? In the tiny runs the lead fell from 0.56 nats (step 50) to 0.14 (step 1,000). Pre-registered hypotheses are in the script header. Also: a hidden-layer (not just embedding) similarity target; quantizing weights and activations, not just embeddings; word-level fMRI comparison (Pereira et al. 2018 data, representational similarity) for atoms versus molecules; a way to inject shapes when the two models use different subword tokenizers.
5. Why adverbs fail across languages (-ly vs -mente/-ment): different part of speech behaviour, or the alignment?

## Reproducing

Python 3.13, numpy, scipy, scikit-learn, jax, spacy 3.8, playwright (only for page screenshots). Scripts are written to run from one working directory (they `exec` each other's front halves). Data pulled from:

- GloVe `glove-wiki-gigaword-100` and fastText `fasttext-wiki-news-subwords-300`: gensim-data GitHub releases, top 50,001 lines (word2vec text format) saved as `glove100.txt`, `ft300.txt`.
- Brown corpus and WordNet 3.0: `nltk_data` zips from raw.githubusercontent.com (the NLTK downloader was blocked in the sandbox).
- Google analogy file `questions-words.txt`: from the gensim package.
- spaCy `es/fr/de_core_news_md` and `_lg` 3.8.0: GitHub release wheels (explosion/spacy-models).

Rough order: `align.py` -> `prep.py` -> `prep2.py` -> `train.py` -> `analyze.py` (B); `collect.py` -> `library.py` -> `extras.py` (C); `prim.py`, `mol.py`, `ext.py` (D-F); `enumext.py` -> `score.py` -> `full.py` -> `filt.py` -> `dancer.py` (G-H); `sufx.py`, `er.py`, `er2.py`, `scale.py` (I-K); `xling.py` -> `poly.py` -> `xsuf2.py` -> `rot2.py` -> `nsm.py` (L-P). `export.py` and `export2.py` build the data for the cross-language page.

## Files

- `PLAN.md`: preregistered plan for the jumpstart experiment, plus recorded deviations.
- `scripts/`: all analysis scripts. Most start with a docstring stating the hypotheses written before running.
- `results/`: `metrics.json`, `library.json`, `fingerprints.json`, `prim.json`, `xling_view2.json`, `train_runs/` (loss curves per condition and seed).
- `pages/`: interactive self-contained pages: `alignment_3d.html` (two words rotated into alignment), `relation_glyphs.html` (relation-type fingerprints), `cross_language_shapes.html` (word and group shapes in four languages).

## Prior art, second pass (added 2026-12-08, from a web search, not a systematic review)

- **Where facts live / editing:** Meng et al. 2022, *Locating and Editing Factual Associations in GPT* (ROME, arXiv 2202.05262): facts localize to mid-layer MLPs at the subject's last token and a rank-one edit changes them. Hase et al. 2023, *Does Localization Inform Editing?* (arXiv 2301.04213, NeurIPS 2023): causal-tracing localization does not predict which layer edits best (correlation near zero), and much knowledge sits outside the edited layers. Our `edit.py` row AM agrees that edits are not local in a small random net (a one-word edit moved other words' outputs by a median 28%).
- **Brain maps:** Huth et al. 2016, *Natural speech reveals the semantic maps that tile human cerebral cortex* (Nature 532:453): much of the semantic system is selective for domains of related concepts, with patterns consistent across individuals.
- **Initialising from pretrained embeddings:** mixed. *On Initializing Transformers with Pre-trained Embeddings* (arXiv 2407.12514) found GloVe and some subword embeddings did worse than random init in transformers, which they attribute to wide value ranges (we rescaled to RMS 0.1; see row B). In-domain pretrained embeddings kept frozen and untied helped LSTM language models (arXiv 2009.14109). GUIDE (arXiv 2510.06502) initialises and distils embeddings from a teacher. Growing a model from a smaller trained one is also published (arXiv 2104.11390, 2301.09626).
- **Not found in this pass:** the exact combination here (a similarity table turned into embeddings by classical MDS, a shape-keeping penalty during training, shape-first editing of a random net). Absence in a quick search is weak evidence.
