"""Demo: protocol monitor for a made-up device-control protocol (SYNTHETIC).

One 'line' is one whole exchange, messages separated by '|':
   HELLO v2 id=A17|OK 200 ready|GET temp ch=3|VAL temp ch=3 21.4|PING|PONG|BYE|OK 200 closed
The model trains on NORMAL exchanges only (no attack labels), as a next-symbol predictor.
At test time a line's surprise (bits per symbol) says how typical it is. A deterministic
parser must still enforce the protocol; this is a second opinion that raises flags.

Held-out anomaly sets (never seen in training), roughly easiest to hardest:
  junk_bytes       random binary spliced into an exchange
  unknown_verb     a command word the protocol does not have
  no_hello         commands before HELLO
  wrong_reply      reply does not match the question (GET temp answered by VAL hum)
  out_of_range     syntactically fine values that are physically impossible
  repeat_flood     the same command repeated many times
  cmd_injection    shell-like text inside an otherwise valid field
"""
import random

SENS = {'temp': (15.0, 32.0, 1), 'hum': (20, 85, 0), 'pres': (985, 1040, 0)}


def _val(kind, r):
    lo, hi, dec = SENS[kind]
    return '%.1f' % r.uniform(lo, hi) if dec else str(r.randint(lo, hi))


def _cmd(r):
    k = r.random()
    if k < 0.55:
        kind, ch = r.choice(list(SENS)), r.randint(1, 8)
        return ['GET %s ch=%d' % (kind, ch), 'VAL %s ch=%d %s' % (kind, ch, _val(kind, r))], kind, ch
    if k < 0.8:
        n, st = r.randint(1, 4), r.choice(['on', 'off'])
        return ['SET led %d %s' % (n, st), 'OK 200 led %d %s' % (n, st)], None, None
    return ['PING', 'PONG'], None, None


def exchange(r, ncmd=None):
    msgs = ['HELLO v2 id=A%02d' % r.randint(1, 99), 'OK 200 ready']
    for _ in range(ncmd if ncmd is not None else r.randint(1, 5)):
        msgs += _cmd(r)[0]
    msgs += ['BYE', 'OK 200 closed']
    return '|'.join(msgs)


def sample_seq(rng):
    return exchange(rng)


# ---- anomalies ----
def _a_junk(r):
    m = exchange(r).split('|')
    i = r.randrange(len(m))
    junk = ''.join(c for c in (chr(r.choice([1, 2, 7, 27, 127, 128, 200, 255, r.randint(1, 255)])) for _ in range(r.randint(3, 12))) if c not in '\n\r|')
    m.insert(i, junk)
    return '|'.join(m)


def _a_verb(r):
    m = exchange(r).split('|')
    i = r.randrange(2, len(m) - 2)
    m.insert(i, r.choice(['EXEC /bin/sh', 'UPLOAD fw.bin', 'DUMP mem', 'SHUTDOWN now', 'ROOT', 'DEBUG on']))
    return '|'.join(m)


def _a_nohello(r):
    m = exchange(r).split('|')[2:]
    return '|'.join(m)


def _a_wrongreply(r):
    while True:
        msgs = exchange(r).split('|')
        idx = [i for i, x in enumerate(msgs) if x.startswith('VAL ')]
        if idx:
            break
    i = r.choice(idx)
    q = msgs[i - 1].split()
    other = r.choice([k for k in SENS if k != q[1]])
    msgs[i] = 'VAL %s %s %s' % (other, q[2], _val(other, r))
    return '|'.join(msgs)


def _a_range(r):
    while True:
        msgs = exchange(r).split('|')
        idx = [i for i, x in enumerate(msgs) if x.startswith('VAL ')]
        if idx:
            break
    i = r.choice(idx)
    p = msgs[i].split()
    p[3] = r.choice(['9999', '-40.0', '0', '65535', '999.9'])
    msgs[i] = ' '.join(p)
    return '|'.join(msgs)


def _a_flood(r):
    cmd = _cmd(r)[0]
    msgs = ['HELLO v2 id=A%02d' % r.randint(1, 99), 'OK 200 ready'] + cmd * r.randint(6, 12)
    while len('|'.join(msgs + ['BYE', 'OK 200 closed'])) > 240:
        msgs = msgs[:-2]
    return '|'.join(msgs + ['BYE', 'OK 200 closed'])


def _a_inject(r):
    msgs = exchange(r).split('|')
    i = r.randrange(2, len(msgs) - 2)
    inj = r.choice([';cat /etc/passwd', '$(id)', '`reboot`', '&& wget x', '../../etc/shadow', "' OR 1=1 --"])
    msgs[i] = msgs[i] + inj if not msgs[i].startswith('VAL') else msgs[i] + ' ' + inj
    return '|'.join(msgs)


ANOMS = {'junk_bytes': _a_junk, 'unknown_verb': _a_verb, 'no_hello': _a_nohello, 'wrong_reply': _a_wrongreply,
         'out_of_range': _a_range, 'repeat_flood': _a_flood, 'cmd_injection': _a_inject}


def score_sets(n=150):
    r = random.Random(777)
    sets = {'normal': [exchange(r) for _ in range(n * 2)]}
    for name, fn in ANOMS.items():
        sets[name] = [fn(r) for _ in range(n)]
    return sets
