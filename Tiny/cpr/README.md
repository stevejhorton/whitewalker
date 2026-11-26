# Local CPR hint pipeline (draft, synthetic training data)
    python3 make_sample_queue.py sample_queue.jsonl     # fake queue in the real JSONL row shape
    python3 cpr_digest.py sample_queue.jsonl --out hints.jsonl
Needs `../tiny21_port/tiny` built (`make` there) and `../models/cprhints.bin`.
Point it at a real `haystack_syslog_queue.jsonl` copy to try your own rows. Rows whose needle Label or action
is not in the LABEL/ACTION maps in cpr_digest.py are ignored. Hint codes/patterns are my draft (see training/tasks/cpr_hints.py).
