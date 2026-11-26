"""Teaching task: capitals and small sums (SYNTHETIC, tiny, for watching a model learn).

Two skills in one network:
  capitals  pure memory: 24 countries, several ways to ask
  sums      a rule: a plus b for 0..20; about 1 pair in 5 is held out of training,
            so 'sums_unseen_pairs' asks whether it learned addition or just memorised pairs
Held-out checks:
  capitals_seen_phrasing, capitals_new_phrasing (a wording never trained), sums_seen_pairs, sums_unseen_pairs
"""
import random

CAPS = {'Peru': 'Lima', 'France': 'Paris', 'Japan': 'Tokyo', 'Italy': 'Rome', 'Spain': 'Madrid', 'Egypt': 'Cairo',
        'Kenya': 'Nairobi', 'Chile': 'Santiago', 'Cuba': 'Havana', 'Norway': 'Oslo', 'Greece': 'Athens',
        'Ghana': 'Accra', 'Austria': 'Vienna', 'Poland': 'Warsaw', 'Portugal': 'Lisbon', 'Canada': 'Ottawa',
        'India': 'New Delhi', 'China': 'Beijing', 'Russia': 'Moscow', 'Brazil': 'Brasilia', 'Germany': 'Berlin',
        'Ireland': 'Dublin', 'Turkey': 'Ankara', 'Mexico': 'Mexico City'}
TRAIN_T = ['what is the capital of {c}', 'capital of {c}?', '{c} capital', 'which city is the capital of {c}',
           'name the capital of {c}']
NEW_T = ['tell me the capital city of {c}', 'what city is {c} governed from']
SUM_T = ['what is {a} plus {b}', '{a} plus {b}?', 'add {a} and {b}', '{a} + {b} = ?']


def held(a, b):
    return (a * 7 + b * 3) % 5 == 0


def sum_ans(a, b):
    return '%d plus %d is %d.' % (a, b, a + b)


def sample(rng):
    if rng.random() < 0.5:
        c = rng.choice(list(CAPS))
        return rng.choice(TRAIN_T).format(c=c), 'The capital of %s is %s.' % (c, CAPS[c])
    while True:
        a, b = rng.randint(0, 20), rng.randint(0, 20)
        if not held(a, b):
            break
    return rng.choice(SUM_T).format(a=a, b=b), sum_ans(a, b)


def test_sets():
    r = random.Random(4242)
    cs = list(CAPS)
    ans = lambda c: 'The capital of %s is %s.' % (c, CAPS[c])
    seen_pairs = [(a, b) for a in range(21) for b in range(21) if not held(a, b)]
    new_pairs = [(a, b) for a in range(21) for b in range(21) if held(a, b)]
    return {
        'capitals_seen_phrasing': [(TRAIN_T[i % 5].format(c=c), ans(c)) for i, c in enumerate(cs * 2)][:48],
        'capitals_new_phrasing': [(NEW_T[i % 2].format(c=c), ans(c)) for i, c in enumerate(cs * 2)][:48],
        'sums_seen_pairs': [(r.choice(SUM_T).format(a=a, b=b), sum_ans(a, b)) for a, b in r.sample(seen_pairs, 80)],
        'sums_unseen_pairs': [(r.choice(SUM_T).format(a=a, b=b), sum_ans(a, b)) for a, b in r.sample(new_pairs, 80)],
    }


# a fixed set of probe questions for the 'watch it learn' report
PROBES = ['what is the capital of Peru', 'capital of Japan?', 'what is 7 plus 5', '12 + 9 = ?',
          'what is 14 plus 6', 'what is 3 plus 3', 'what is 5 plus 5', 'tell me the capital city of Norway']
PROBE_NOTES = {'what is 3 plus 3': 'this pair of numbers was NEVER in the training data',
               'what is 5 plus 5': 'this pair of numbers was NEVER in the training data',
               'tell me the capital city of Norway': 'this wording was NEVER in the training data'}
