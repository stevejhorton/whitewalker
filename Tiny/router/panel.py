#!/usr/bin/env python3
"""Panel-of-experts router: a tiny model decides what a question is about, then the right expert(s) answer.

    python3 panel.py "vpn drops when the laptop sleeps"      # one question, full under-the-hood view
    python3 panel.py                                          # interactive
    python3 panel.py --eval                                   # held-out accuracy + calibration table
    python3 panel.py --trace trace.jsonl --quiet "..."       # machine log only

The model is the C binary (../tiny21_port/tiny -c = candidate scoring). For each question it scores every topic answer
('R1 network', 'R2 power', ...) and we turn the bit costs into probabilities. Nothing is hidden: every request writes one
JSONL trace row with the question, all candidate bits and probabilities, the decision and why, each expert's output
and timings.  Experts are plain Python functions; an expert can also hand off to an external program (see tools.example.json).
"""
import argparse, ast, hashlib, json, math, operator, os, re, subprocess, sys, time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '../training/tasks'))
import router as task                                           # topic list, names, held-out sets

# decision thresholds (all printed in the trace so you can see which one fired)
T_SINGLE = 0.80        # top topic at least this likely -> one expert
T_PAIR = 0.25          # second topic at least this likely (and top two cover >= PAIR_COVER) -> consult both
PAIR_COVER = 0.85
T_MASS = 0.50          # model's total probability on ANY valid answer; below this it 'wants to say something else' -> escalate
T_FLOOR = 0.45         # top topic below this -> too unsure -> escalate
T_OOD = None           # question text costs more than this many bits/char -> 'never seen text like this' -> escalate (set by calibration.json)

# ----------------------------------------------------------------------------- model
class Model:
    def __init__(self, binpath, model):
        self.model = model
        self.sha = hashlib.sha256(open(model, 'rb').read()).hexdigest()[:8]
        self.p = subprocess.Popen([binpath, '-m', model, '-c'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  text=True, bufsize=1)
        self.cands = ['%s %s' % (c, task.NAMES[c]) for c in task.ORDER]

    def bits(self, q):
        q = re.sub(r'[^\x20-\x7e]', '?', q.strip())[:72]
        self.p.stdin.write(q + '\t' + '\t'.join(self.cands) + '\n'); self.p.stdin.flush()
        f = [float(x) for x in self.p.stdout.readline().split('\t')]
        self.qbpc = f[0]                                        # bits per character the model needs for the question text
        return f[1:]

    def route(self, q):
        t0 = time.perf_counter()
        b = self.bits(q)
        ms = (time.perf_counter() - t0) * 1000
        raw = [2.0 ** -x for x in b]
        mass = sum(raw)                                         # P(model says any valid topic answer verbatim)
        p = [x / mass for x in raw] if mass > 0 else [1 / len(b)] * len(b)
        ent = -sum(x * math.log2(x) for x in p if x > 0)
        order = sorted(range(len(p)), key=lambda i: -p[i])
        return dict(q_bits_per_char=round(self.qbpc, 3), cands=[dict(code=task.ORDER[i], name=task.NAMES[task.ORDER[i]], bits=round(b[i], 2), p=round(p[i], 4)) for i in order],
                    mass=round(mass, 4), entropy_bits=round(ent, 3), route_ms=round(ms, 2))

def decide(r):
    c = r['cands']; top, sec = c[0], c[1]
    why = []
    if T_OOD is not None and r['q_bits_per_char'] > T_OOD:
        why.append('question costs %.2f bits/char > %.2f: text unlike anything trained on' % (r['q_bits_per_char'], T_OOD)); return 'escalate', [], why
    if r['mass'] < T_MASS:
        why.append('mass %.2f < %.2f: model puts little probability on any known topic answer' % (r['mass'], T_MASS)); return 'escalate', [], why
    if top['code'] == 'R0':
        why.append('top topic is R0 unknown (p=%.2f)' % top['p']); return 'escalate', [], why
    if top['p'] < T_FLOOR:
        why.append('top p %.2f < floor %.2f' % (top['p'], T_FLOOR)); return 'escalate', [], why
    if top['p'] >= T_SINGLE:
        why.append('top p %.2f >= %.2f' % (top['p'], T_SINGLE)); return 'single', [top['code']], why
    if sec['p'] >= T_PAIR and top['p'] + sec['p'] >= PAIR_COVER and sec['code'] != 'R0':
        why.append('two topics close: %.2f + %.2f >= %.2f cover' % (top['p'], sec['p'], PAIR_COVER)); return 'panel', [top['code'], sec['code']], why
    why.append('top p %.2f between floor and single threshold, no clear runner-up' % top['p']); return 'single', [top['code']], why

# ----------------------------------------------------------------------------- experts
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
def _ev(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return n.value
    if isinstance(n, ast.BinOp) and type(n.op) in OPS: return OPS[type(n.op)](_ev(n.left), _ev(n.right))
    raise ValueError('not arithmetic')

def ex_math(q):
    s = q.lower()
    m = re.search(r'(\d+)\s*(?:plus|\+|and)\s*(\d+)', s) and ('+', re.search(r'(\d+)\s*(?:plus|\+|and)\s*(\d+)', s))
    t = re.search(r'subtract (\d+) from (\d+)', s)
    if t: expr = '%s-%s' % (t.group(2), t.group(1))
    else:
        s2 = re.sub(r'\bplus\b', '+', s); s2 = re.sub(r'\bminus\b', '-', s2)
        s2 = re.sub(r'\b(times|multiply|by)\b', '*', s2); s2 = re.sub(r'\b(add|and|sum of)\b', '+', s2)
        expr = ''.join(ch for ch in s2 if ch in '0123456789+-*/. ')
        expr = re.sub(r'\+\s*\*|\*\s*\*', '*', expr).strip()
    try:
        v = _ev(ast.parse(expr.strip(), mode='eval').body)
        return ('%s = %s' % (expr.strip(), int(v) if float(v).is_integer() else round(v, 4))), 'calculator (python ast, no eval)'
    except Exception as e:
        return 'could not parse arithmetic from the question', 'calculator'

def ex_clock(q):
    n = datetime.now(); s = q.lower()
    return (n.strftime('%A %d %B %Y') if ('date' in s or 'day' in s) and 'time' not in s else n.strftime('%H:%M:%S on %A %d %B %Y')), 'system clock'

CAPS = {'Peru': 'Lima', 'France': 'Paris', 'Japan': 'Tokyo', 'Italy': 'Rome', 'Spain': 'Madrid', 'Egypt': 'Cairo', 'Kenya': 'Nairobi',
        'Chile': 'Santiago', 'Norway': 'Oslo', 'Greece': 'Athens', 'Canada': 'Ottawa', 'India': 'New Delhi'}
def ex_facts(q):
    for c, cap in CAPS.items():
        if c.lower() in q.lower(): return 'The capital of %s is %s.' % (c, cap), 'lookup table (%d entries)' % len(CAPS)
    return 'no entry in the lookup table', 'lookup table'

PLAY = {
    'R1': ['Is the VPN connected, or is it the underlying Wi-Fi/ethernet dropping first?', 'ipconfig /all: lease time, gateway, DNS present?',
           'Try another network (hotspot): does it still drop?'],
    'R2': ['powercfg /batteryreport and /sleepstudy for drain and wake causes', 'Is the original charger/dock in use?',
           'Check for Kernel-Power 41 or unexpected shutdown events'],
    'R3': ['Event Viewer > Application: faulting module in event 1000/1002', 'Repair or reinstall; try safe mode (outlook /safe)',
           'Does a new Windows profile reproduce it?'],
    'R4': ['Check the account state in the identity portal (locked, expired, MFA method)', 'Treat the message as phishing until verified; report it',
           'Check system time/timezone: skewed clocks break MFA and certs'],
}
def ex_playbook(code):
    def f(q): return ' | '.join(PLAY[code]), 'playbook (stub, replace with a real expert model or runbook)'
    return f

def ex_escalate(q):
    return 'not handled locally -> would be sent to the big model: "%s"' % q, 'escalation stub'

EXPERT = {'R1': ex_playbook('R1'), 'R2': ex_playbook('R2'), 'R3': ex_playbook('R3'), 'R4': ex_playbook('R4'),
          'R5': ex_math, 'R6': ex_clock, 'R7': ex_facts, 'R0': ex_escalate}

def handoff(code, q, tools):
    """Optional external program for a topic: tools.json {"R1": {"argv": ["..."], "timeout": 10}}. The question goes on stdin, never into the command line."""
    spec = tools.get(code) or tools.get('escalate' if code == 'R0' else '')
    if not spec: return None
    t0 = time.perf_counter()
    try:
        p = subprocess.run(spec['argv'], input=q + '\n', capture_output=True, text=True, timeout=spec.get('timeout', 10))
        out = (p.stdout or p.stderr).strip()[:400]; rc = p.returncode
    except Exception as e:
        out, rc = 'handoff failed: %s' % e, -1
    return dict(argv=spec['argv'], rc=rc, output=out, ms=round((time.perf_counter() - t0) * 1000, 1))

# ----------------------------------------------------------------------------- run one question
def ask(model, q, tools, trace_path=None):
    t0 = time.perf_counter()
    r = model.route(q)
    mode, codes, why = decide(r)
    ran = [] if mode != 'escalate' else ['R0']
    ran = codes or ran
    results = []
    for c in ran:
        t1 = time.perf_counter()
        out, how = EXPERT[c](q)
        h = handoff(c, q, tools)
        results.append(dict(code=c, name=task.NAMES[c], tool=how, output=out, handoff=h, ms=round((time.perf_counter() - t1) * 1000, 2)))
    rec = dict(ts=datetime.now().isoformat(timespec='milliseconds'), question=q, model=os.path.basename(model.model), model_sha=model.sha,
               route=r, decision=dict(mode=mode, experts=ran, why=why,
                                      thresholds=dict(single=T_SINGLE, pair=T_PAIR, pair_cover=PAIR_COVER, mass=T_MASS, floor=T_FLOOR, ood_bits_per_char=T_OOD)),
               experts=results, total_ms=round((time.perf_counter() - t0) * 1000, 2))
    if trace_path:
        with open(trace_path, 'a') as f: f.write(json.dumps(rec) + '\n')
    return rec

def show(rec):
    r, d = rec['route'], rec['decision']
    print('\nQUESTION  %s' % rec['question'])
    print('ROUTER    %s (sha %s)  %.1f ms   mass=%.3f  entropy=%.2f bits  question=%.2f bits/char' % (
          rec['model'], rec['model_sha'], r['route_ms'], r['mass'], r['entropy_bits'], r['q_bits_per_char']))
    print('          mass = chance the model says ANY known topic answer; bits/char = how unfamiliar the question text is')
    for c in r['cands'][:5]:
        print('   %-4s %-9s %5.1f%% %s  (%.1f bits)' % (c['code'], c['name'], c['p'] * 100, '#' * int(round(c['p'] * 40)), c['bits']))
    print('DECISION  %s -> %s   because %s' % (d['mode'].upper(), ', '.join(d['experts']) or '-', '; '.join(d['why'])))
    for e in rec['experts']:
        print('EXPERT    %s %s [%s, %.2f ms]\n          %s' % (e['code'], e['name'], e['tool'], e['ms'], e['output']))
        if e['handoff']: print('          handoff %s rc=%s (%.0f ms): %s' % (e['handoff']['argv'], e['handoff']['rc'], e['handoff']['ms'], e['handoff']['output']))
    print('TOTAL     %.1f ms' % rec['total_ms'])

# ----------------------------------------------------------------------------- evaluation
def calibrate(model, path, pct=0.99, n=1500):
    import random
    r = random.Random(7); v = sorted(model.route(task.sample(r)[0])['q_bits_per_char'] for _ in range(n))
    thr = round(v[int(pct * (n - 1))], 3)
    json.dump(dict(ood_bits_per_char=thr, pct=pct, n=n, model_sha=model.sha), open(path, 'w'))
    print('calibrated: %.0f%% of training-style questions cost <= %.3f bits/char -> T_OOD=%.3f (%s)' % (pct * 100, thr, thr, path))

def sweep(model):
    global T_OOD
    sets = task.test_sets(); cache = {n: [(model.route(q), a.split()[0]) for q, a in items] for n, items in sets.items()}
    print('OOD gate sweep: bits/char limit -> per set  right / escalate / WRONG (%)')
    print('%-8s ' % 'limit' + ''.join('%-24s' % n for n in cache))
    for thr in [1.55, 2.5, 3.5, 4.5, 5.5, 99]:
        T_OOD = thr; row = '%-8s ' % thr
        for n, rs in cache.items():
            right = esc = wrong = 0
            for r, want in rs:
                mode, codes, _ = decide(r)
                if want == 'R0': right += mode == 'escalate'; wrong += mode != 'escalate'
                elif mode == 'escalate': esc += 1
                elif want in codes: right += 1
                else: wrong += 1
            k = len(rs); row += '%-24s' % ('%d/%d/%d' % (100 * right / k, 100 * esc / k, 100 * wrong / k))
        print(row)

def evaluate(model):
    sets = task.test_sets()
    print('%-16s %6s %8s %9s %10s %10s' % ('set', 'n', 'top1', 'mean p', 'mean mass', 'q bits/ch'))
    allrows = []
    for name, items in sets.items():
        ok = 0; ps = []; ms = []; qs = []
        for q, a in items:
            r = model.route(q); top = r['cands'][0]
            hit = (('%s %s' % (top['code'], top['name'])) == a)
            ok += hit; ps.append(top['p']); ms.append(r['mass']); qs.append(r['q_bits_per_char']); allrows.append((top['p'], hit))
        print('%-16s %6d %7.1f%% %9.3f %10.3f %10.3f' % (name, len(items), 100 * ok / len(items), sum(ps) / len(ps), sum(ms) / len(ms), sum(qs) / len(qs)))
    # mixed questions: do the two right topics take the top two places?
    n = ok2 = 0
    for a, b, qs in task.MIX:
        for q in qs:
            top2 = {c['code'] for c in model.route(q)['cands'][:2]}; n += 1; ok2 += top2 == {a, b}
    print('%-16s %6d %7.1f%%   (the two right topics are the top two)' % ('mixed_pair', n, 100 * ok2 / n))
    print('\nwhat the panel actually DID (decision level; wrong+confident is the dangerous cell)')
    print('%-16s %6s %9s %9s %9s' % ('set', 'n', 'right', 'escalate', 'WRONG'))
    for name, items in sets.items():
        right = esc = wrong = 0
        for q, a in items:
            mode, codes, _ = decide(model.route(q)); want = a.split()[0]
            if want == 'R0':
                if mode == 'escalate': right += 1
                else: wrong += 1
            elif mode == 'escalate': esc += 1
            elif want in codes: right += 1
            else: wrong += 1
        n = len(items); print('%-16s %6d %8.1f%% %8.1f%% %8.1f%%' % (name, n, 100 * right / n, 100 * esc / n, 100 * wrong / n))
    print('\ncalibration (does "p" mean what it says?)')
    print('%-12s %6s %9s' % ('top p', 'n', 'accuracy'))
    for lo, hi in [(0, .5), (.5, .8), (.8, .95), (.95, 1.01)]:
        b = [h for p, h in allrows if lo <= p < hi]
        if b: print('%-12s %6d %8.1f%%' % ('%.2f-%.2f' % (lo, min(hi, 1)), len(b), 100 * sum(b) / len(b)))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('questions', nargs='*')
    ap.add_argument('--model', default=os.path.join(HERE, '../models/router.bin'))
    ap.add_argument('--bin', default=os.path.join(HERE, '../tiny21_port/tiny'))
    ap.add_argument('--trace', default=os.path.join(HERE, 'trace.jsonl'))
    ap.add_argument('--tools', default=os.path.join(HERE, 'tools.json'))
    ap.add_argument('--eval', action='store_true'); ap.add_argument('--quiet', action='store_true'); ap.add_argument('--calibrate', action='store_true'); ap.add_argument('--sweep', action='store_true')
    ap.add_argument('--cal', default=os.path.join(HERE, 'calibration.json'))
    a = ap.parse_args()
    tools = json.load(open(a.tools)) if os.path.exists(a.tools) else {}
    m = Model(a.bin, a.model)
    global T_OOD
    if a.calibrate: calibrate(m, a.cal); 
    if os.path.exists(a.cal):
        c = json.load(open(a.cal))
        if c.get('model_sha') == m.sha: T_OOD = c['ood_bits_per_char']
        else: print('note: calibration.json is for another model; run --calibrate. OOD gate off.')
    if a.sweep: return sweep(m)
    if a.eval: return evaluate(m)
    if a.calibrate and not a.questions: return
    def one(q):
        rec = ask(m, q, tools, a.trace)
        if not a.quiet: show(rec)
    if a.questions:
        for q in a.questions: one(q)
    else:
        print('panel router - type a question, blank line to quit. Trace -> %s' % a.trace)
        while True:
            try: q = input('\n? ').strip()
            except EOFError: break
            if not q: break
            one(q)

if __name__ == '__main__':
    main()
