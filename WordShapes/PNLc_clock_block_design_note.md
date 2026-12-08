# PNLc clock block: design note (simulation-backed, 2026-12-08)

Status: ideas plus behavioural simulations only. Nothing here has been built or simulated at circuit level. All noise models are simple (independent Gaussian). Results are rows AS to BN in `README.md`; scripts are in `scripts/`.

## The idea
Represent a number as the positions of several small "clock" hands, one per modulus (a residue number system). Each clock is a pair of analog signals (cos, sin) whose phase is the residue mod T. Adding is rotation, so the modulo is free. The helix papers show that language models already do something like this for addition (Kantamneni and Tegmark, arXiv 2502.00873: periods 2, 5, 10, 100; Zhou et al. on Fourier features of number tokens).

## Block sketch (one PNLc bank)
- K clocks with small coprime periods (for example 2, 3, 5, 7, 11, 13, plus spares), each its own tile; clocks do not talk to each other (no carries).
- Per clock: a crossbar of T matched-filter columns (weights cos/sin(2 pi n / T)), then a winner-take-all decision giving a one-hot residue (a restoring, noise-cleaning step, no binary conversion).
- Constants (add c, multiply by c, any function of one residue) are fixed lookup rows driven by the one-hot code.
- Where two live numbers meet (add or multiply two live values) a small multiplier block is needed (Gilbert-cell type or quarter-square with square-law devices); a fixed-weight crossbar is linear and cannot.
- Optional tee row per clock into a summing row giving a coarse magnitude (CRT in fractional form) for comparison, sign, overflow and rescaling.

## What the simulations say
| Finding | Numbers | Row |
|---|---|---|
| The paper's periods (2,5,10,100) have a thin margin; extra coprime clocks fix it | wrong answers at 0.2 rad phase noise: 11.9% vs 0.0% | AU |
| More small clocks scale to big ranges; one slow clock does not | range 0..999, 0.2 rad: paper-style 21.6% wrong; eight small clocks 0.0% | AU |
| Per-clock readout with CRT is far more noise-sensitive than one column per candidate; spare clocks and exact small residues help | accuracy at 0.1 rad: 96.5% / 85.0% / 53.0% for ranges 1e4 / 1e6 / 1e9 (87.5% with 3 spares at 1e9) | AU |
| Splitting a big number across two banks beats one bank at equal clock count; carry step remains | 71.9% vs 66.0% at 0.15 rad (16 clocks) | AU |
| Coarse analog magnitude plus exact small clocks recovers the integer | about 12 bits on the analog sum with 8 small clocks exact, about 8 bits with 9 | AV |
| Activation outliers cost 2.2 bits of analog precision; per-channel scaling gives back all but 0.2 | 7.6 / 10.0 / 7.8 bits for 2% error | AW |
| ADC energy: 4.6x to 21x between the unscaled and scaled outlier cases (2x or 4x per bit) | calculation from published laws | AX |
| A winner-take-all decision replaces the ADC for small clocks | comparator noise tolerated: 0.14 at T=5, 0.022 at T=13; T=29 not reachable at 0.05 rad phase noise | AY |
| Snapping between operations stops noise building up | add chain, all six clocks right after 200 steps: 37.5% unsnapped vs 100% snapped each step; with multiplies by 2 or 3, unsnapped fails within 8 steps; snapping every 10 steps does not help | AZ |
| Per-step snapping needs per-operation phase noise below about 0.05 rad | at 0.08 rad it falls to 62.7% (100 steps) | AZ |

## Design rules so far
1. More small clocks, not larger ones. Spares only help if they are cleaner than the clocks they protect: mod 17/19 spares were net negative at phase noise >= 0.08 rad (BD). No prime-power clocks for repeated divides; use divide-then-re-extend with small clocks instead (BD).
2. Snap (decide, restore to one-hot) after every operation, and always before a multiplication by a constant.
3. Keep per-operation phase noise below about 0.05 rad (about 3 degrees).
4. Keep activation outliers out of the analog range with per-channel scaling.
5. Use spare clocks for error correction, exact small clocks to pin down the integer.
6. For detection of a wrong result by range check, make the clock-set range R at least span x (largest modulus). Parallel copies only fix detected errors (BG).

## Open questions
- Circuit-level accuracy of live-times-live multipliers (rough figures only, from memory).
- Energy, speed and area of the winner-take-all stage (grows with T) and of the T-column matched-filter crossbars.
- Rescaling between chains with different ranges; exact only when the ratio is a modulus, otherwise needs the coarse-magnitude stage. Dropping or adding a clock needs base extension.
- Carry between split banks assumed noise-free.
- Noise models: correlated gain errors, drift, crosstalk between carriers, noise inside each phase shifter.
- Softmax, layer norm and other nonlinear LLM operations are not covered.


## Scaling loop (rows BA, BB)
- Amplitude-domain rescale (MAC outputs, tee rows, DAC/ADC edge): op-amp gain + offset. Error ~ gain mismatch; offset costs ~6-7x its size (BA). Does not rescale a number held as clock phase.
- Clock-domain rescale: fixed blocks "x a" (permutation per clock) and "/p" (read remainder from the clock whose modulus is a multiple of p, shift all other clocks by it, multiply by p inverse, drop one power from that clock). Exact in noise-free tests (BB).
- Correction: the remainder shift is live-times-live (the shift amount is the live remainder). Implement as a one-hot-controlled switch among p fixed permutations; control is a snapped decision, so no analog multiplier precision, but not a pure static crossbar. Not modelled in the sim.
- Repeated /p needs prime-power clocks (8, 9, 25...). They have narrower margin (pi/m) and are read for the remainder: a misread remainder corrupts every clock. Decode/correct before each divide, not only at the end (BB: 77.6 vs 97.8 at sigma 0.08, /100).
- Each decade of scale consumes 3.32 bits of range; restoring range needs base extension (digit decode), not simulated.
- Base extension (BC): x mod m_new = sum_i(y_i*M_i mod m_new) - alpha*R, y_i from each clock by lookup, alpha from a small tracked redundant clock (needs m_r > K-1) or the analog fractional sum (needs one bit of headroom). Cost is K+1 snapped switch-adds per new clock, so noise scales with the NEW clock's size: extend into small moduli (8, 5: 99-100% at sigma 0.08-0.12 with analog alpha); re-creating a mod-25 clock is the weak case (about 55% at 0.08). A big redundant clock (17) hurts through alpha errors.
- Small-clock loop (BD): /p then re-extend a fresh mod-p clock from the others; unlimited repeats (/2 x10 exact), the new small clock is almost noise-free, errors come from the largest clocks (11, 13). Clock set 2,3,5,7: 100% at 0.12 rad but range only 210; 2,3,5,7,11,13: 98% at 0.08, 65% at 0.12 over 8 cycles. More range needs several small banks with carries (not yet simulated).
- Banks with carries (BE): bank = small info clocks + one guard clock; carry-out by divide-by-modulus steps on a copy until only the guard clock remains (exact). 8 additions at 0.12 rad: single bank 2..13 59.7%; banks of [2,3,5]+7 x3 99.3%; banks of [2,3]+5 x6 100%. Largest clock sets the noise floor, so use many banks of tiny clocks; cost is ripple depth (18-30 steps vs 1) and 2-3x clocks. Guard check does not catch carry errors (consistent but wrong). Carry lookahead not simulated.
- Reverse pyramid (BF): adder tree per clock over all N operands, carries deferred and resolved in one pass (headroom needs N <= guard modulus). 5 additions at 0.12 rad: banks of [2,3,5,7]+11 x2 57.1% (loop) -> 87.3%; single bank 73.3% -> 77.7%; banks of [2,3,5]+7 99.7%. Critical path 90 -> 21 snapped steps for B30. Fewer carry extractions means fewer snaps on the noisiest clock. Remaining serial part is the carry ripple across banks.

## Building-block hierarchy (sketch, estimate only, not simulated)
Cells, smallest first: (1) clock cell for modulus m: m one-hot lines plus a winner-take-all snap; (2) fixed permutation (multiply by a constant: wires only); (3) switch-add for modulus m: live+live residue add, m*m switches; (4) controlled shift: one-hot of p values shifts an m-wide one-hot, m*p switches; (5) bank: K small clocks plus guard; (6) adder tree over N operands; (7) carry-extraction triangle (K(K+1)/2 clock updates); (8) full pyramid. Only a handful of distinct cell sizes are needed (moduli 2, 3, 5, 7; 11 for a big guard), so layout is tiles repeated by modulus. Moduli up to 8 fit an 8x8 crossbar tile directly; 11 and 13 would need ganged tiles, another reason to stay small.
Rough counts for 5 operands, about 15 bits (`blockcount.py`, assumes m*m switches per live add): banks of [2,3,5]+7 x3: 12 clocks, ~1.9k switches, ~380 snap units; [2,3]+5 x6: 18 clocks, ~1.5k switches; single bank 2..13: ~1.5k switches (tree only). A 15-bit digital 5-operand adder is roughly 1.5-2k gates (from memory, unchecked). So no area win is shown here; what the sims show is noise tolerance, not size or energy advantage. Circuit-level area, energy and speed of the switch-add and WTA cells decide whether this beats ordinary digital logic.

## Matrix-vector product (row BG)
- Weights are fixed, so per clock w*x is a wire map on the one-hot residue: zero switches, zero noise. The d products are summed by the snapped switch-add tree; no carries when the clock-set range covers the signed span. Exact in all tests.
- Noise: with d=64, 3-bit weights, 4-bit activations, per-op phase noise 0.08 rad: [7,8,9,11] 98.1% first try, 100% with 3 parallel copies; 0.12 rad is not good enough (33% first try, 70% with 3 copies). Keep per-snap noise at or below about 0.08 rad for d=64.
- Detection rule: a wrong clock moves the value by a multiple of R/m; flagged only if that exceeds the span (R >= span x m_max). [5,7,8,9] (R=2520) flagged only 29% of its wrong outputs.
- Speed: depth = log2(d) snapped levels, independent of the number of output rows. Area: about 20k switches per output row at d=64 (m*m estimate), not smaller than digital. Untested cheaper route: sum the d one-hot product lines as currents in the crossbar (counts per residue), then read the weighted count and reduce mod m; needs about d*m levels of count resolution.
- Open: ReLU needs the sign (coarse magnitude; sign errors on near-zero values are cheap), and requantize/rescale between layers.

## Detector array readout and function lookup (row BH)
- Broadcast the clock residues of a result to one detector per possible value; select the detector with the most agreeing clocks; wire the winner to the next layer's residues with any fixed function (ReLU, requantize, rescale) as wiring.
- Gives single-clock-error correction with no digital decode (guaranteed only while the range is below the smallest lcm of any three moduli; with weights -3..3 and these clocks only about 79% of single wrong clocks are corrected, with ternary weights 100%; row BN): d=16, 0.12 rad: [5,7,8,9,11] 94.8% vs 73.6% for the range check; d=64, 0.08 rad: [5,7,8,9,11,13] 99.6% vs 84.1%. Not enough at d=64, 0.12 rad (31-45%).
- Cost: detectors = span (673 at d=16, 2689 at d=64) per output, each a K-line AND, plus a winner-take-all over that many; circuit cost unknown. Guarantee of uniqueness needs R >= span x two largest moduli, but it also worked better than that bound suggests.
- Untested related idea: carry-select (compute each bank for every possible carry-in in parallel, select as the carry arrives) would cut the carry ripple at the cost of area.

## KCL count-and-fold accumulate (row BI) - the common-ladder idea applied
- The weight is chosen by wiring (each input one-hot line goes to the node through a conductance proportional to (w*L mod m)); KCL sums a group of g inputs; a comparator flash folds the sum mod m back to a one-hot residue (snap). Removes the switch-add tree inside groups.
- Needs node noise about 0.12-0.17 residue steps and static cell mismatch about 1% (g=4) or 0.6% (g=16). In fraction of node full scale that is 0.33% (g=4) to 0.03% (g=64, about 12 bits): small groups (g=4 to 8) are the practical range.
- Parts per output row at d=64, [5,7,8,9,11]: all-switch tree 21.4k switches; g=8: about 2.3k comparators + 2.4k switches + 2.6k resistor bundles. Comparators are about 2.3k for any g. Comparator cost vs switch cost unknown, so the saving is not established.
- Build conductance t from t identical unit resistors in parallel (the ladder idea: match only unit elements) so mismatch averages (about unit mismatch / sqrt(t)); not simulated. One-hot lines drive m*d resistor loads: fan-out buffers needed.

## Two-layer chain (row BJ)
- 16 -> 16 -> 16 with the switch tree and detector arrays: whole-vector exact 99.7% at 0.08 rad, 92.7% at 0.10, 48.3% at 0.12. Keep per-snap phase noise at or below about 0.08-0.10 rad for chains.
- The ReLU/requantize wiring absorbs most hidden-layer errors (hidden 99.1% right at 0.12 while the raw sums were 96.4% right); the remaining wrong hidden units each feed every output, so error spreads by fan-out (final element 85.9% at 0.12).
- Errors are rare but huge (a wrong clock decodes to an unrelated value in the span): RMS error is dominated by outliers. Saturating nonlinearities cap them; the last layer needs parallel copies or flag-and-redo.

## What the switches physically are (answer to a question, not simulated)
- Switch-add mod m: out_k = OR over (a+b = k mod m) of (A_a AND B_b), signals are one-hot logic levels. Options: standard CMOS logic (AND/OR or AOI cells, about 4-8 transistors per term), pass-transistor or transmission-gate rotators (A_a opens a gate that routes B's lines rotated by a; 1-2 transistors per switch), or current steering. Clock tiles use only digital-style transistor switches, not analog multipliers; the earlier Gilbert-cell idea (about 6 transistors, analog precision needed) is not needed once everything snaps to one-hot.
- So the live part is active CMOS (switches, winner-take-all comparators); the passive part is the fixed weight wiring and the matched-filter crossbar. This moves away from a fully passive tile; the KCL-fold route (BI) still needs comparators.

## Parallel copies and voting (row BK)
- Run each layer as c independent copies and take the value most copies agree on. Chain of two layers, whole-vector exact: 0.12 rad: single 45.8%, vote c=3 94.5%, vote c=5 99.6%; 0.15 rad: vote c=5 46.1%. Flag-and-redo using the detector's own confidence barely helps (70.9% at c=3, 0.12): a wrong value that matches K-1 clocks looks confident. Agreement between copies is the useful signal.
- Possible implementation: sum the copies' detector lines by KCL onto one shared line per candidate, then one winner-take-all (untested at circuit level). Cost c x tiles per protected layer, no extra time. Needs independent noise between copies.
- Buys roughly 0.02-0.03 rad of noise tolerance for 3-5x the hardware; cleaning the per-snap noise at the source is likely cheaper.

## Correlated noise, differential, and a noisy vote line (row BL)
- Two complementary tools: copies plus voting fix independent noise; full differential fixes shared (common-mode) noise. Chain, sigma 0.12 rad, whole-vector exact: if 90% of the variance is shared, single-ended 5-copy vote only reaches 62-65%, but differential with even 6 dB rejection (kappa 0.5) gives 100% with a single copy. If the noise is all independent, differential does nothing and the vote gives 99.7%.
- The real split between shared and independent noise is unknown here and must be measured on hardware or from a circuit simulation. kappa and rho are assumptions.
- KCL vote: summing the copies' detector lines onto one line per candidate and picking the largest works if noise on each summed line stays below about 0.5 of one copy's vote (about 0.1 of the full 5-copy signal) for 673 lines; at 1.0 it collapses (22%).

## Smaller clocks and snapping less (row BM)
- Do larger clocks inject more noise? It depends on the noise model, which is a hardware question. If noise is fixed in radians per add (a dial: margin pi/m shrinks as m grows), large clocks do err more. If noise is fixed in level steps (a ladder: every clock has a 0.5-step margin), they do not.
- Task A (weights -3..3, span 673), whole-vector exact, sigma90 = per-add noise at which exactness drops to 90%. Radian model: baseline [5,7,8,9,11] 0.102; [3,5,7,8] 0.107; [3,4,5,7,8] 0.114. Step model: baseline 0.114; the small sets 0.099-0.100, i.e. worse, because they lose the redundancy that corrects a single wrong clock.
- Ternary weights (span 225) allow max modulus 7: [3,4,5,7] radian model 0.126 vs baseline 0.111 (+14%); step model 0.100 vs 0.125 (-20%).
- Going smaller is blocked by the coprime limit: moduli need lcm >= span, and coprime small moduli run out. Max modulus 7 only works if span <= 420; [3,4,5,7] on task A aliases (87.7% noise-free).
- A cheap redundant clock (4 alongside 8) helped in the radian model (78.5% vs 66.2% at 0.12 without it).
- Snapping less: in a tree the noise at a snap site is the sum of every add below it, variance (2^g-1) per add noise, not sqrt(k). Measured sigma90 per add falls to about 0.63x (snap every 2 levels), 0.45x (3,1) and 0.33x (all 4). Snap sites per clock fall 15, 5, 3, 1. If per-add noise is kT/C limited (C proportional to 1/sigma^2), capacitance per add rises about 2.4x, 4.7x and 8x. So snapping less trades converters for capacitance; it does not save capacitance. (My earlier note that 'about 7 ops between snaps' was wrong for a tree.)
- Caveats: one weight draw per run, 400 trials (+-3 points), interpolated sigma90, both noise models are assumptions, no circuit-level cost.

## Single-error correction and the range (row BN)
- Best-match readout corrects one wrong clock for sure only when no two values in range agree on three clocks, i.e. when the range width (2H) is below the smallest lcm of any three moduli. For [5,7,8,9,11] that lcm is 280. Ternary weights with 16 inputs and activations up to 7 give width 224: 100% of single errors corrected. Weights -3..3 give width 672: 50.5% over the full range, 79.4% weighted by real values; clock 9 is the worst (7%) because 5 x 7 x 8 = 280 is 1 mod 9.
- Limit with ternary weights and 4-bit signed activations: 19 inputs per sum. Small clock sets without redundancy ([3,5,7,8], [3,4,5,7]) correct nothing.
- Reference layer design with counts and numbers: the Project doc "PNLc Clock Block: Loose Low-Level Design (16 to 16 layer)" (claude.ai artifact 9w6Epu8hJjpg5FbkUSyUop).
