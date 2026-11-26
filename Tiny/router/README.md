# Panel-of-experts router (draft, synthetic training data)
    cd Tiny/router
    python3 panel.py "vpn drops when the laptop sleeps"   # full under-the-hood view, one trace row appended to trace.jsonl
    python3 panel.py                                       # interactive
    python3 panel.py --eval                                # held-out accuracy, decision-level safety table, calibration
    python3 panel.py --sweep                               # OOD-gate tradeoff table
    python3 panel.py --calibrate                           # re-derive the OOD limit after retraining
Needs `make` in ../tiny21_port (uses the new `tiny -c` candidate-scoring mode) and ../models/router.bin.
Experts are in panel.py (calculator, clock, lookup, playbook stubs, big-model stub). Copy tools.example.json to tools.json to hand a topic to an external program (question on stdin, fixed argv, timeout, no shell).
Retrain: `cd ../training && python3 tinytrain.py train --task tasks/router.py --ctx 128 --steps 8000 --out router.npz`, then export to ../models/router.bin.
