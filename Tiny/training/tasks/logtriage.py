"""Demo task: endpoint VPN-style log line -> likely cause and first fix.

SYNTHETIC. The log lines are made up from templates (not any real product's format);
this exists to show the pipeline end to end: generator -> train -> held-out test ->
export -> run in tiny.c. Replace the templates with your own (sanitised) data to make
a real triage model.

Held-out checks:
  seen_wording     new values, same templates as training
  unseen_wording   templates the network never saw (tests generalisation)
  unrelated_*      lines that are not a connection problem: must answer 'unknown'
"""
import random

ACTIONS = {
    'dns': 'dns: check resolver or DNS suffix',
    'cert': 'cert: renew or reinstall certificate',
    'auth': 'auth: reset the password',
    'mfa': 'mfa: approve prompt or re-enroll',
    'blocked': 'network: port blocked or no route',
    'mtu': 'mtu: lower the tunnel MTU',
    'proxy': 'proxy: refresh proxy credentials',
    'clock': 'time: sync the system clock',
    'posture': 'posture: fix the failed check',
    'udp': 'udp: allow UDP 443 or use TLS',
    'adapter': 'adapter: reinstall virtual adapter',
    'ok': 'ok: connected, nothing to fix',
    'unknown': 'unknown: escalate with full log',
}

# (training templates, held-out templates)
T = {
 'dns': (['dns lookup failed for {host}', 'could not resolve {host}', 'name resolution error: {host} not found',
          'getaddrinfo failed for {host} (NXDOMAIN)', 'resolver timeout while querying {host}'],
         ['unable to find address of {host}', 'no such host: {host}']),
 'cert': (['certificate verify failed: expired {n} days ago', 'tls error: certificate has expired',
           'server certificate rejected, untrusted issuer', 'client certificate not found in store',
           'x509: certificate signed by unknown authority'],
          ['peer certificate is not valid', 'cert chain validation failed for {host}']),
 'auth': (['authentication failed for user {user}', 'login rejected: bad password for {user}',
           'invalid credentials supplied by {user}', 'access denied for {user}: wrong username or password',
           'account {user} is locked after {n} failed attempts'],
          ['user {user} could not sign in', 'credential check failed ({user})']),
 'mfa': (['second factor not approved for {user}', 'mfa push expired after {n} seconds',
          'otp code rejected for {user}', 'no response to mfa prompt', 'token prompt timed out'],
         ['two-step verification failed for {user}', 'approval request was denied']),
 'blocked': (['connect to {ip}:{port} timed out', 'no route to host {ip}', 'connection refused by {ip} on port {port}',
              'tcp {port} blocked, no reply from {ip}', 'gateway {host} unreachable'],
             ['cannot reach {ip}:{port}', 'network is unreachable ({ip})']),
 'mtu': (['packet too big, fragmentation needed, mtu {mtu}', 'large packets dropped, path mtu is {mtu}',
          'icmp frag needed from {ip}, mtu {mtu}', 'tunnel stalls on big transfers, mtu {mtu}'],
         ['oversize frames discarded (mtu {mtu})', 'pmtu discovery failed, mtu {mtu}']),
 'proxy': (['proxy authentication required (407)', 'http 407 from proxy {host}', 'proxy {host} rejected credentials',
            'cannot reach proxy {host}:{port}'],
           ['proxy says authentication needed', '407 proxy auth required for {user}']),
 'clock': (['token not yet valid, clock skew {n}s', 'time skew of {n} seconds detected',
            'system clock is {n} minutes off', 'saml assertion expired, check the clock',
            'timestamp out of range, skew {n}s'],
           ['clock drift of {n}s breaks login', 'local time differs from server by {n}s']),
 'posture': (['posture check failed: antivirus not running', 'host check failed, os patch level too old',
              'endpoint compliance failed: disk not encrypted', 'firewall is off, posture rejected',
              'required security agent missing'],
             ['device is not compliant: av signatures out of date', 'compliance scan: patches missing']),
 'udp': (['dtls handshake failed, falling back to tls', 'udp 443 blocked, using tcp tunnel',
          'dtls timeout, tunnel is slow over tls', 'udp channel could not be established',
          'datagram tunnel down, tls only'],
         ['dtls not available, using tcp', 'udp tunnel failed to start']),
 'adapter': (['virtual adapter not found', 'tun device missing, cannot create interface',
              'failed to open network adapter driver', 'adapter driver failed to load (code {n})',
              'no virtual interface available'],
             ['tunnel interface could not be created', 'vpn adapter is disabled']),
 'ok': (['tunnel established, address {ip} assigned', 'connected to {host}, session up',
         'vpn connected, {n} routes installed', 'handshake complete, tunnel is up', 'connection healthy, rekey ok'],
        ['session established with {host}', 'link is up, ip {ip}']),
 'unknown': (['user opened the settings page', 'battery at {n} percent', 'printer queue paused',
              'update check scheduled for tomorrow', 'screen locked after {n} minutes idle',
              'bluetooth device paired', 'wifi signal strength {n} dbm', 'disk usage at {n} percent'],
             ['app window moved to monitor 2', 'volume set to {n}', 'camera in use by meeting app',
              'keyboard layout changed', 'calendar sync finished']),
}
CAUSES = [k for k in T if k != 'unknown']
HOSTW = ['vpn', 'gw', 'edge', 'auth', 'sso', 'proxy', 'mail', 'corp', 'hq', 'dc']
DOMS = ['example.com', 'corp.example.net', 'example.org']
USERS = ['alice', 'bob', 'carol', 'dave', 'erin', 'frank', 'grace', 'heidi', 'ivan', 'judy', 'mallory', 'oscar']
PORTS = [443, 8443, 80, 8080, 3128, 500, 4500, 22, 1194]
LEVELS = ['', '', '', '[warn] ', '[err] ', 'E: ', 'W: ']
COMP = ['', '', '', 'net: ', 'tun: ', 'agent: ', 'svc: ']


def fill(t, r):
    ip = r.choice(['192.0.2.', '198.51.100.', '203.0.113.', '10.%d.%d.' % (r.randint(0, 250), r.randint(0, 250))]) + str(r.randint(1, 254))
    return t.format(host='%s%d.%s' % (r.choice(HOSTW), r.randint(1, 99), r.choice(DOMS)), ip=ip,
                    user=r.choice(USERS), n=r.randint(2, 900), port=r.choice(PORTS), mtu=r.randint(1200, 1500))


def noisy(s, r):
    if r.random() < 0.3:
        s = '%02d:%02d:%02d %s' % (r.randint(0, 23), r.randint(0, 59), r.randint(0, 59), s)
    s = r.choice(LEVELS) + r.choice(COMP) + s
    if r.random() < 0.12:
        s = s.upper()
    if r.random() < 0.06 and len(s) > 6:                  # swap two neighbouring letters
        i = r.randrange(2, len(s) - 2)
        s = s[:i] + s[i + 1] + s[i] + s[i + 2:]
    if r.random() < 0.15:
        s += ' (code %d)' % r.randint(1, 9999)
    return s


def make(kind, which, r):
    for _ in range(20):
        line = noisy(fill(r.choice(T[kind][which]), r), r)
        if len(line) <= 66:
            return line
    return fill(r.choice(T[kind][0]), r)[:66]


def sample(rng):
    kind = 'unknown' if rng.random() < 0.14 else rng.choice(CAUSES)
    return make(kind, 0, rng), ACTIONS[kind]


def test_sets():
    r = random.Random(12345)
    sets = {}
    seen = [(make(k, 0, r), ACTIONS[k]) for k in CAUSES for _ in range(25)]
    unseen = [(make(k, 1, r), ACTIONS[k]) for k in CAUSES for _ in range(25)]
    sets['seen_wording'] = seen
    sets['unseen_wording'] = unseen
    sets['unrelated_seen'] = [(make('unknown', 0, r), ACTIONS['unknown']) for _ in range(100)]
    sets['unrelated_unseen'] = [(make('unknown', 1, r), ACTIONS['unknown']) for _ in range(100)]
    return sets
