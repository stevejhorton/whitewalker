# Tiny v3: longer window, byte vocabulary, surprise scoring, single-file build

## Build
    cd tiny21_port && make                      # ./tiny, loads TINY.BIN or -m FILE
    make embed MODEL=../models/protomon.bin OUT=protomon-guard   # ONE file, weights inside (~450 KB)
Needs only a C compiler and libm. The embedded binary needs nothing else at run time.

## Model files
TNY2 = original (window 128, printable ASCII). TNY3 = adds window (up to 4096), and byte mode
(258 symbols: pad, separator, 256 bytes). Both load. Window and symbol set live in the file.
Cost of a longer window: key/value cache = window x width x 2 x layers bytes (256 -> ~200 KB at D=96,L=4).

## Score lines (protocol-monitor mode)
    ./protomon-guard -s  < exchanges.txt        # mean_bits <TAB> max_bits <TAB> symbols <TAB> line
    ./protomon-guard -S  < exchanges.txt        # also a row of per-symbol bits (0-9) under each line
Bits = surprise, -log2 P(symbol | earlier symbols). Low = typical for the training traffic.
Lines longer than the window are cut (a '+' after the symbol count says so).

## Train (JAX, no PyTorch)
    pip install jax jaxlib numpy
    python3 tinytrain.py check --task tasks/protocol_monitor.py --bytes --ctx 256
    python3 tinytrain.py train --task tasks/protocol_monitor.py --bytes --ctx 256 --steps 3000 --bs 48 --out net.npz
    python3 tinytrain.py eval  --task tasks/protocol_monitor.py --model net.npz
    python3 tinytrain.py export --model net.npz --out my.bin
    python3 tinytrain.py score --model my.bin lines.txt
Two task kinds: sample(rng)->(question,answer) with test_sets() for Q&A models (see logtriage.py),
or sample_seq(rng)->line with score_sets() for sequence/monitor models (see protocol_monitor.py;
a set named 'normal' is the baseline the others are compared against).
~15 min for 3000 steps on 2 CPU cores.

## Demo result (protocol_monitor.py, SYNTHETIC protocol and synthetic anomalies)
Held-out: 300 normal exchanges vs 150 of each anomaly type, scored by the single binary.
AUROC (1.0 = perfect, 0.5 = coin flip), max-bits score:
 junk bytes 1.00 | unknown verb 1.00 | no hello 1.00 | wrong reply 1.00 | out of range 1.00
 command injection 1.00 | repeat flood 0.89 (0.98 by mean bits)
Threshold max-bits > 6: 0 of 300 normal flagged; all types caught except repeat flood (65%).
Read this as: the pipeline works and the model learns a regular grammar well. It is NOT evidence
about real traffic: the protocol is tiny and perfectly regular, and I wrote both the normal and
the anomaly generators. Real protocols have noisy "normal", and real attackers aim for low surprise.
Treat the score as a tripwire beside a deterministic parser, never as the enforcement point.
C vs trainer scores agree to ~0.01 bits mean (C keeps its key/value cache in int8).
