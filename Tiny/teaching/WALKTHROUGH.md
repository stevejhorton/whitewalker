# One letter through Tiny

Question: `what is the capital of peru`   Model answer: `Lima.`

The network was never given the answer. It gets the question one character at a time, then the `<end>` marker, and the output of that last step is a score for every possible next character. This page traces that last step: how it picks **`L`**, the first letter of the answer.

Size: 4 layers, 96 numbers per character (width), 4 attention heads, 256 units in each layer's little network. Every weight is one byte.

## 1. Letters become numbers

Each character has a token id (its position in a 97-symbol alphabet). The network owns a table with one row of 96 numbers per symbol: the **embedding**. A second table gives each *position* its own row, so it knows order.

| pos | char | token id |
|---|---|---|
| 22 | ` ` | 2 |
| 23 | `p` | 82 |
| 24 | `e` | 71 |
| 25 | `r` | 84 |
| 26 | `u` | 87 |
| 27 | `<end>` | 1 |

(last six of 28 positions shown)

For the traced step the token is `<end>` at position 27. First 6 of its 96 embedding numbers:

```
embedding  +0.19 +0.05 +0.06 -0.18 -0.01 -0.08 ...
position   -0.01 -0.00 -0.07 +0.08 -0.03 -0.18 ...
sum (x)    +0.18 +0.05 -0.01 -0.10 -0.04 -0.26 ...
```

The sum `x` is the network's working picture of "end-of-question at position 27". Its typical size (RMS) is 0.29.

## 2. Layer 1 of 4

**Attention: look back at earlier letters.** Each of the 4 heads decides how much to listen to each earlier character (weights sum to 1). Top three per head:

| head | strongest | 2nd | 3rd |
|---|---|---|---|
| 0 | `p` @23  29% | `p` @14  12% | `f` @21  12% |
| 1 | `<end>` @27  77% | `u` @26  9% | `r` @25  4% |
| 2 | ` ` @22  30% | `<end>` @27  13% | ` ` @4  10% |
| 3 | `<end>` @27  46% | `e` @24  10% | `u` @26  9% |

The heads pull information from those letters and add it to `x` (size of the change: 0.71, against 0.29 for `x` itself).

**The little network: think about it.** 17 of 256 units switched on (the rest were clipped to zero by the ReLU). Their combined push on `x` has size 0.82.

After the layer: first numbers of `x`  +0.55 +0.32 +0.83 -1.71 -0.83 +0.14 ...

## 3. Layer 2 of 4

**Attention: look back at earlier letters.** Each of the 4 heads decides how much to listen to each earlier character (weights sum to 1). Top three per head:

| head | strongest | 2nd | 3rd |
|---|---|---|---|
| 0 | `a` @17  47% | `l` @18  24% | `t` @16  15% |
| 1 | `a` @17  51% | `t` @16  24% | `l` @18  9% |
| 2 | ` ` @22  37% | `u` @26  14% | `<end>` @27  8% |
| 3 | ` ` @19  37% | `l` @18  28% | `t` @16  10% |

The heads pull information from those letters and add it to `x` (size of the change: 1.13, against 1.25 for `x` itself).

**The little network: think about it.** 24 of 256 units switched on (the rest were clipped to zero by the ReLU). Their combined push on `x` has size 1.74.

After the layer: first numbers of `x`  +0.93 +1.65 +1.32 -7.62 +4.35 +1.24 ...

## 4. Layer 3 of 4

**Attention: look back at earlier letters.** Each of the 4 heads decides how much to listen to each earlier character (weights sum to 1). Top three per head:

| head | strongest | 2nd | 3rd |
|---|---|---|---|
| 0 | `u` @26  91% | `<end>` @27  5% | ` ` @22  1% |
| 1 | `u` @26  80% | `r` @25  13% | `<end>` @27  3% |
| 2 | `<end>` @27  79% | ` ` @22  6% | `f` @21  2% |
| 3 | `u` @26  84% | `p` @23  6% | `r` @25  3% |

The heads pull information from those letters and add it to `x` (size of the change: 1.95, against 2.79 for `x` itself).

**The little network: think about it.** 57 of 256 units switched on (the rest were clipped to zero by the ReLU). Their combined push on `x` has size 2.50.

After the layer: first numbers of `x`  +3.57 +1.95 -0.67 -3.77 +3.54 -1.83 ...

## 5. Layer 4 of 4

**Attention: look back at earlier letters.** Each of the 4 heads decides how much to listen to each earlier character (weights sum to 1). Top three per head:

| head | strongest | 2nd | 3rd |
|---|---|---|---|
| 0 | `u` @26  31% | `<end>` @27  18% | `h` @1  13% |
| 1 | `r` @25  18% | `<end>` @27  15% | `f` @21  14% |
| 2 | `u` @26  96% | `r` @25  1% | `f` @21  0% |
| 3 | `u` @26  84% | `f` @21  7% | `l` @18  6% |

The heads pull information from those letters and add it to `x` (size of the change: 1.30, against 4.13 for `x` itself).

**The little network: think about it.** 64 of 256 units switched on (the rest were clipped to zero by the ReLU). Their combined push on `x` has size 6.93.

After the layer: first numbers of `x`  +5.01 -3.47 -1.09 -9.81 -0.91 -3.23 ...

## 6. Scores for the next letter

The final `x` is compared with every row of the embedding table (the same table that turned letters into numbers, used backwards). A higher score means that letter fits better as the next one. Softmax turns scores into probabilities.

| rank | letter | score | probability |
|---|---|---|---|
| 1 | `L` | 11.00 | 36.0% |
| 2 | `T` | 10.88 | 31.9% |
| 3 | `I` | 10.85 | 31.0% |
| 4 | `M` | 6.58 | 0.4% |
| 5 | `N` | 5.57 | 0.2% |
| 6 | `P` | 5.44 | 0.1% |

The winner is appended to the text and the whole process runs again for the next letter. Letter by letter, with the model's confidence at each:

| `L` | `i` | `m` | `a` | `.` | `<end>` |
|---|---|---|---|---|---|
| 36% | 100% | 100% | 99% | 98% | 100% |

That is all a language model does: score every possible next character, pick one, repeat. Bigger models have more layers, more width and longer memory, but the loop is the same.
