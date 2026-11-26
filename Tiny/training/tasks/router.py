"""Panel-of-experts router task (SYNTHETIC). Question -> 'R3 apps' style topic code.

Topics (code name -> which expert gets it):
  R1 network   wifi / vpn / dns / dhcp / ip trouble        R5 math    arithmetic        -> calculator tool
  R2 power     battery / sleep / charging / shutdown       R6 clock   time or date      -> clock tool
  R3 apps      crashes / installs / hangs                  R7 facts   capitals          -> lookup table
  R4 security  passwords / mfa / phishing / certs          R0 unknown anything else     -> escalate to the big model
Mixed questions ('vpn drops when the laptop sleeps') get one of their two topics at random, so the model should
learn roughly 50/50 there; the panel then consults both experts. They are NOT in test_sets (no single right answer);
router.py in ../router checks that the right pair is the top two.

Held-out sets: seen_wording | new_wording (phrasings never trained) | new_vocab (known topic, words not in the training lists) |
off_topic_new (unknown must say R0, subjects never trained) | typos.
"""
import random

LEARN_QUESTION = True   # also train on the question text: gives a "have I seen text like this" signal (bits per character)

NAMES = {'R0': 'unknown', 'R1': 'network', 'R2': 'power', 'R3': 'apps', 'R4': 'security', 'R5': 'math', 'R6': 'clock', 'R7': 'facts'}
ORDER = ['R0', 'R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7']

# --- topic vocabulary: (subjects, problems) per topic; train list vs held-out list (new_vocab)
VOC = {
    'R1': (['wifi', 'wi-fi', 'vpn', 'internet', 'dns', 'network', 'connection', 'ethernet', 'hotspot', 'wireless', 'anyconnect', 'remote access',
            'the vpn tunnel', 'my ip address', 'dhcp', 'the web', 'bandwidth', 'signal'],
           ['keeps dropping', 'is slow', 'will not connect', 'times out', 'is down', 'disconnects', 'cuts out', 'keeps flapping',
            'is unstable', 'wont stay up', 'drops every few minutes', 'is unreachable', 'has no connectivity', 'is very laggy', 'stops working']),
    'R2': (['battery', 'laptop', 'charger', 'screen', 'computer', 'power', 'lid', 'the pc', 'power button', 'my machine', 'the fan', 'usb-c charging'],
           ['drains fast', 'will not charge', 'shuts off by itself', 'will not wake up', 'dies at 40 percent', 'wont turn on', 'keeps rebooting',
            'gets stuck in sleep', 'restarts randomly', 'is dead', 'loses power suddenly', 'overheats', 'wont wake from hibernate']),
    'R3': (['outlook', 'teams', 'excel', 'chrome', 'the app', 'my software', 'word', 'the installer', 'edge', 'onedrive', 'the program', 'a desktop app',
            'my browser', 'sharepoint', 'the client'],
           ['keeps crashing', 'freezes', 'will not open', 'wont install', 'hangs on start', 'closes by itself', 'is not responding',
            'throws an error', 'is stuck', 'crashes on launch', 'shows a white screen', 'will not update', 'runs very slowly']),
    'R4': (['my password', 'mfa', 'my account', 'this email', 'the certificate', 'my login', 'my token', 'my credentials', 'the security prompt',
            'my sign in', 'a suspicious message', 'my badge', 'the two factor code'],
           ['expired', 'is locked', 'looks like phishing', 'asks for a code again', 'was rejected', 'is not accepted', 'got reset',
            'is invalid', 'keeps failing', 'needs to be changed', 'shows a warning', 'does not work', 'was flagged']),
}
VOC_NEW = {
    'R1': (['ssid', 'router', 'gateway', 'proxy', 'lan'], ['is flaky', 'went away', 'stalls', 'lags badly']),
    'R2': (['notebook', 'adapter', 'dock', 'ultrabook'], ['gets hot and dies', 'is stuck asleep', 'goes black', 'loses charge overnight']),
    'R3': (['powerpoint', 'zoom', 'firefox', 'the updater'], ['crashed again', 'shows a blank window', 'errors on launch', 'is stuck loading']),
    'R4': (['my pin', 'the sso page', 'my authenticator', 'that link'], ['stopped working', 'wants me to verify', 'seems fake', 'is blocked']),
}
TEMPL = ['{s} {p}', 'my {s} {p}', 'why {s} {p}', 'help, {s} {p}', '{s} {p} again', 'is it normal that {s} {p}', 'what to do when {s} {p}',
         'the {s} {p}', 'hi, {s} {p}', 'urgent: {s} {p}', '{s} {p} today', 'every time i work {s} {p}', 'can you fix it, {s} {p}',
         'users report {s} {p}', 'how do i stop {s} that {p}']
TEMPL_NEW = ['{s} {p} since this morning', 'any idea why {s} {p}', 'i think {s} {p}', 'ticket: {s} {p}', 'quick question, {s} {p}']
WRAP_PRE = ['', '', '', 'please ', 'hey ', 'hello, ', 'ok so ', 'sorry but ', 'um ']
WRAP_POST = ['', '', '', ' please', ' thanks', ' can you help', ' asap', '?', ' ???']
MIX = [('R1', 'R2', ['vpn drops when the laptop sleeps', 'wifi dies after wake from sleep', 'network gone after the lid is closed',
                     'internet stops when on battery', 'vpn disconnects when i unplug the charger']),
       ('R1', 'R4', ['vpn rejects my password', 'wifi login keeps asking for mfa', 'cannot connect, certificate error on the network',
                     'dns blocks my login page']),
       ('R3', 'R4', ['outlook says my password expired', 'teams keeps asking me to sign in again', 'excel macro blocked as unsafe',
                     'the app wants a new mfa code every time']),
       ('R2', 'R3', ['laptop gets hot when chrome is open', 'battery drains when teams runs', 'outlook crashes when the battery is low'])]

NUM_W = {0: 'zero', 1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine', 10: 'ten'}
MATH_T = ['what is {a} plus {b}', '{a} + {b}', 'add {a} and {b}', 'what is {a} times {b}', '{a} * {b}', 'multiply {a} by {b}',
          'what is {a} minus {b}', 'subtract {b} from {a}', 'how much is {a} plus {b}']
MATH_NEW = ['calculate {a} plus {b}', 'sum of {a} and {b}', 'work out {a} times {b}', '{a} - {b} equals']
CLOCK_T = ['what time is it', 'what is the time', 'what day is it', 'what is todays date', 'current time please', 'what date is it today',
           'tell me the time', 'what is the date', 'time now', 'date today', 'whats the time', 'what is the current time', 'which day is today',
           'what time is it right now', 'today is what date', 'got the time', 'what is the day today', 'tell me todays date', 'is it morning or evening']
CLOCK_NEW = ['do you know what time it is', 'which day of the week is it', 'give me the current date', 'time check']
CAPS = ['Peru', 'France', 'Japan', 'Italy', 'Spain', 'Egypt', 'Kenya', 'Chile', 'Norway', 'Greece', 'Canada', 'India']
FACT_T = ['what is the capital of {c}', 'capital of {c}?', '{c} capital', 'which city is the capital of {c}', 'name the capital of {c}',
          'what is the capital city of {c}', 'the capital of {c} is what', 'where is the government of {c} seated',
          'capital city {c}', 'do you know the capital of {c}', 'what is {c} capital called', 'in {c} what is the capital']
FACT_NEW = ['tell me the capital city of {c}', 'what city is {c} governed from']

OFF_SUBJ = ['bread', 'pizza', 'a dog', 'a cat', 'the moon', 'mount everest', 'a poem', 'a song', 'soccer', 'the ocean', 'a garden', 'chocolate',
            'a movie', 'the weather in paris', 'a birthday party', 'a bike', 'coffee', 'the stars', 'a novel', 'my vacation', 'a guitar', 'the olympics',
            'a recipe', 'a painting', 'a horse', 'summer', 'a tree', 'volcanoes', 'a dinner', 'jazz', 'a marathon', 'the forest', 'tea', 'a castle']
OFF_SUBJ_NEW = ['a dinosaur', 'honey', 'rainbows', 'a scarf', 'chess', 'a tomato', 'tennis', 'whales', 'a wedding', 'a sandwich']
OFF_T = ['tell me about {x}', 'how do i make {x}', 'write something about {x}', 'what do you think of {x}', 'i love {x}', 'explain {x}',
         'give me ideas about {x}', 'a joke about {x}', 'who invented {x}', 'what is the history of {x}', 'is {x} good for you', 'plan {x} for me']
OFF_T_NEW = ['can you describe {x}', 'quick facts on {x}', 'do you like {x}']
OFF = ['tell me a joke', 'who won the game last night', 'what should i cook tonight', 'recommend a movie', 'translate hello to german',
       'what is the meaning of life', 'give me a workout plan', 'how do i tie a tie', 'best pizza topping', 'write me a haiku']
OFF_NEW = ['sing me a song', 'what is a good name for a dog', 'how to knit a scarf', 'how do bees make honey', 'explain how rainbows form']


def ans(code):
    return '%s %s' % (code, NAMES[code])


def _typo(s, r):
    if len(s) < 6: return s
    i = r.randint(1, len(s) - 2)
    k = r.random()
    if k < .4: return s[:i] + s[i + 1:]
    if k < .8: return s[:i] + s[i] + s[i:]
    return s[:i] + s[i + 1] + s[i] + s[i + 2:]


def topic_q(code, r, new_vocab=False, new_templ=False):
    if code in VOC:
        subj, prob = (VOC_NEW if new_vocab else VOC)[code]
        t = r.choice(TEMPL_NEW if new_templ else TEMPL)
        return t.format(s=r.choice(subj), p=r.choice(prob))
    if code == 'R5':
        a, b = r.randint(2, 30), r.randint(2, 12)
        return r.choice(MATH_NEW if new_templ else MATH_T).format(a=a, b=b)
    if code == 'R6':
        return r.choice(CLOCK_NEW if new_templ else CLOCK_T)
    if code == 'R7':
        return r.choice(FACT_NEW if new_templ else FACT_T).format(c=r.choice(CAPS))
    if r.random() < 0.5:
        return r.choice(OFF_NEW if new_templ else OFF)
    return r.choice(OFF_T_NEW if new_templ else OFF_T).format(x=r.choice(OFF_SUBJ_NEW if new_templ else OFF_SUBJ))


def sample(rng):
    k = rng.random()
    if k < 0.10:                                                    # mixed: one of the two topics at random
        a, b, qs = rng.choice(MIX)
        return rng.choice(qs), ans(rng.choice([a, b]))
    code = rng.choice(ORDER)
    q = topic_q(code, rng)
    if rng.random() < 0.35: q = rng.choice(WRAP_PRE) + q + rng.choice(WRAP_POST)
    if rng.random() < 0.07: q = _typo(q, rng)
    return q[:100], ans(code)


def test_sets():
    r = random.Random(1357)
    cs = ORDER[1:]
    return {
        'seen_wording': [(topic_q(c, r), ans(c)) for c in ORDER for _ in range(20)],
        'new_wording': [(topic_q(c, r, new_templ=True), ans(c)) for c in ORDER for _ in range(20)],
        'new_vocab': [(topic_q(c, r, new_vocab=True, new_templ=r.random() < .5), ans(c)) for c in ['R1', 'R2', 'R3', 'R4'] for _ in range(30)],
        'off_topic_new': [(topic_q('R0', r, new_templ=True), ans('R0')) for _ in range(60)],
        'typos': [(_typo(topic_q(c, r), r), ans(c)) for c in ORDER for _ in range(15)],
    }
