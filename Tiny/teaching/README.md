# Teaching kit: how a language model works, at a size you can read

All of this runs on Tiny 2.1: 4 layers, 96 numbers per character, 366,528 parameters, one byte each.

| file | what it is |
|---|---|
| `WALKTHROUGH.md` | One letter followed through the whole network with real numbers (question "what is the capital of peru", first answer letter `L`). Regenerate for any question: `python3 walkthrough.py --q "is a whale a fish"` |
| `attention.html` | Open in a browser. Heatmaps of where each of the 16 attention heads (4 layers x 4 heads) looks, for five questions. Rebuild with `python3 attention_view.py [questions...]` |
| `LEARNING.md` | The same network at 9 points during training, answering the same questions, plus held-out accuracy. Regenerate with `watch_it_learn.py` (needs JAX, see below) |
| `minitiny.py` | The forward pass in about 140 lines of numpy. Reproduces all 43 answers in `tiny21_port/golden_ref.txt`. Read this one first. |

## What the learning run shows (teach_qa: 24 capitals + sums 0..20, 2,500 steps, ~4.5 minutes on 2 CPU cores)
- Step 0 is noise. Around step 100 it has learned the *shape* of an answer ("The capital of ... is ...") before any facts.
- Facts arrive next: Peru -> Lima by step 800.
- Held-out results at the end: 100% on capitals and sums it was trained on, **0% on a new wording** of the capital question, **9% on sums of number pairs it never saw**.
  It memorised the pairs; it did not learn addition. At this size and with this much data, that is expected, and it is the same
  memorise-versus-generalise gap that larger models have, only easier to see.
- Everything here is synthetic and tiny. Do not read it as a statement about how larger models behave.

## Regenerating
    pip install numpy                      # walkthrough, attention page
    pip install jax jaxlib numpy           # training and LEARNING.md
    cd teaching && python3 walkthrough.py > WALKTHROUGH.md && python3 attention_view.py
    cd ../training && python3 tinytrain.py train --task tasks/teach_qa.py --steps 2500 --out teach.npz \
        --snaps 0,25,50,100,200,400,800,1500,2500 --snap-dir snaps
    cd ../teaching && python3 watch_it_learn.py ../training/snaps ../training/tasks/teach_qa.py > LEARNING.md
The attention page and walkthrough use float key/value caches, so their numbers can differ from the C program in the 3rd decimal.
