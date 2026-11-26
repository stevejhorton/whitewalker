# Watching Tiny learn

The same network, saved at several points during training. Step 0 is the untrained network (random numbers). Each question is asked fresh at every checkpoint; nothing else changes.

**`what is the capital of Peru`**

| training step | the network says |
|---|---|
| 0 | `(nothing)` |
| 25 | `                                                                                                    ` |
| 50 | ` is is is is is is is is is is is is ` |
| 100 | `The capis is is is is is is is.` |
| 200 | `The capital of of is is is 3.` |
| 400 | `The capital of Pertal is Porthen.` |
| 800 | `The capital of Peru is Lima.` |
| 1500 | `The capital of Peru is Lima.` |
| 2500 | `The capital of Peru is Lima.` |

**`capital of Japan?`**

| training step | the network says |
|---|---|
| 0 | `qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqgggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg` |
| 25 | `                                                                                                              ` |
| 50 | ` is is is is is is is is is is is is is ia` |
| 100 | `The capital of is is is is is is is is.` |
| 200 | `The capital of of ital is Brorolis 3.` |
| 400 | `The capital of Italy is Pof Brttan.` |
| 800 | `The capital of Japan is Tokyo.` |
| 1500 | `The capital of Japan is Tokyo.` |
| 2500 | `The capital of Japan is Tokyo.` |

**`what is 7 plus 5`**

| training step | the network says |
|---|---|
| 0 | `!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!` |
| 25 | `                                                                                                               ` |
| 50 | ` pl is is is is is is is is is is is is ` |
| 100 | `1 plus 1 is 1.` |
| 200 | `0 plus 1 is 17 2.` |
| 400 | `7 plus 5 is 13.` |
| 800 | `7 plus 5 is 12.` |
| 1500 | `7 plus 5 is 12.` |
| 2500 | `7 plus 5 is 12.` |

**`12 + 9 = ?`**

| training step | the network says |
|---|---|
| 0 | `(nothing)` |
| 25 | `                                                                                                                     ` |
| 50 | `1 pl pl is is is is is is is is is is ` |
| 100 | `1 plus 11 is 11.` |
| 200 | `1 plus 10 is 20.` |
| 400 | `12 plus 9 is 21.` |
| 800 | `12 plus 9 is 21.` |
| 1500 | `12 plus 9 is 21.` |
| 2500 | `12 plus 9 is 21.` |

**`what is 14 plus 6`**

| training step | the network says |
|---|---|
| 0 | `qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqgggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg` |
| 25 | `                                                                                                              ` |
| 50 | ` is pl is is is is is is is is ` |
| 100 | `1 plus 1.` |
| 200 | `10 plus 1 2 is 20.` |
| 400 | `14 plus 6 is 24.` |
| 800 | `14 plus 6 is 20.` |
| 1500 | `14 plus 6 is 20.` |
| 2500 | `14 plus 6 is 20.` |

**`what is 3 plus 3`**  *(this pair of numbers was NEVER in the training data)*

| training step | the network says |
|---|---|
| 0 | `!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!` |
| 25 | `                                                                                                               ` |
| 50 | `l is pl is is is is is is is is ` |
| 100 | `1 plus 1 is 12.` |
| 200 | `2 plus 1 is 2.` |
| 400 | `3 plus 3 is 1.` |
| 800 | `3 plus 3 is 4.` |
| 1500 | `3 plus 3 is 5.` |
| 2500 | `3 plus 3 is 5.` |

**`what is 5 plus 5`**  *(this pair of numbers was NEVER in the training data)*

| training step | the network says |
|---|---|
| 0 | `!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!` |
| 25 | `                                                                                                               ` |
| 50 | `  is pl is is is is is is is is ` |
| 100 | `1 plus 1 is 1.` |
| 200 | `0 plus 1 is 17 2.` |
| 400 | `5 plus 5 is 15.` |
| 800 | `5 plus 5 is 11.` |
| 1500 | `5 plus 5 is  1.` |
| 2500 | `5 plus 5 is 6.` |

**`tell me the capital city of Norway`**  *(this wording was NEVER in the training data)*

| training step | the network says |
|---|---|
| 0 | `(nothing)` |
| 25 | `                                                                                             ` |
| 50 | `(nothing)` |
| 100 | `The of is is is is is i.` |
| 200 | `The capital of is Brus is is.` |
| 400 | `The capital itay itaylo.` |
| 800 | `The capis Romany is Oslo.` |
| 1500 | `The is of Norway is Oslo.` |
| 2500 | `The capis of Norway islo.` |

## Accuracy on held-out questions

Exact-match share of each test set, at each checkpoint. "seen" sets reuse wording or number pairs that appear in training; "new_phrasing" and "unseen_pairs" use wording or number pairs that never appeared. The gap between them is the difference between memorising and generalising.

| step | capitals_seen_phrasing | capitals_new_phrasing | sums_seen_pairs | sums_unseen_pairs |
|---|---|---|---|---|
| 0 | 0% | 0% | 0% | 0% |
| 25 | 0% | 0% | 0% | 0% |
| 50 | 0% | 0% | 0% | 0% |
| 100 | 0% | 0% | 0% | 0% |
| 200 | 0% | 0% | 0% | 1% |
| 400 | 0% | 0% | 10% | 1% |
| 800 | 81% | 0% | 70% | 6% |
| 1500 | 98% | 0% | 100% | 5% |
| 2500 | 100% | 0% | 100% | 9% |
