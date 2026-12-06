# Does shared embedding structure speed up training? Plan (written before any run)

Data: Brown corpus (about 1M words), lowercase alphabetic tokens, top 5,000 words kept (rest become one <unk>).
Split by whole documents, seeded: 80% train, 10% validation, 10% test. Test is touched once, at the end.

Model: tiny causal transformer, d=64, 2 layers, 4 heads, context 32, tied input/output embeddings, embeddings trainable.
Same optimizer, learning rate, schedule and step budget for every condition. LR picked on the RANDOM condition only (a
separate seed), so any tuning bias works against the hypothesis.

Conditions (only the starting embedding matrix differs; same global RMS in all, so geometry is what changes):
  R  random
  G  GloVe-100, PCA to 64
  F  fastText-300, PCA to 64
  S  control: GloVe vectors assigned to the WRONG words (shuffled), same distribution, wrong geometry
  C  "shared structure only": average the two models' word-to-word cosine tables, then classical MDS to 64 dims

Seeds: 3 paired seeds (same batches and non-embedding init across conditions).

Hypotheses, stated in advance:
  H1  G, F and C reach a given validation loss in fewer steps than R.
  H2  S is no better than R (otherwise the benefit is not about geometry).
  H3  The advantage shrinks as training goes on.
Metrics: validation loss at steps 100, 300, 750, 1500; steps needed to reach R's step-750 loss; final test loss.
Anything that contradicts H1 to H3 gets reported as is.

## Deviation recorded before the main run
Compute was about 0.4 s per step at batch 64, so I cut the budget: batch 32, 1,000 steps (about 1M tokens seen).
Checkpoints become steps 100, 300, 500 and 1,000, and the "steps to target" target becomes R's step-500 loss.
Learning rate 3e-3 chosen on R alone (300-step check on seed 99: 1e-3 gave 5.59, 3e-3 gave 5.43, 1e-2 gave 5.58).

## Added after the user clarified the idea (before any result was inspected)
The user's idea is to keep the random weights and shift each pair's relationship, as little as needed, toward the trained shape. Two extra conditions, same
random matrix as R as the starting point:
  P  the shared-structure embedding (C), rotated as close to R's random vectors as possible (orthogonal Procrustes)
  M  R's random matrix nudged by gradient until its pair-to-pair cosines match the consensus table (stopped at 98% of the best a 64-d embedding can do)
Expectation, written down now: P behaves like C (random downstream weights cannot tell a rotation apart), and M like C, since the shift needed is as large as the random vectors themselves.
