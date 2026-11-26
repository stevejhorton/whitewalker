"""CPR run digest -> hint code (DRAFT, SYNTHETIC). Pipeline demo for the CPR+ / HayStack idea.

Input is a normalised digest of one CPR run, built from rows the real system already writes
(HayStack needle hits, tee rows, the run's exit_reason = <outcome>:<type>). No user, machine, serial,
IP or SSID text: only event words, repeat counts and a few buckets. Example:
    dhcp_renew*7 lease=90s net_down net_up exit=untrusted:off_prem_no_vpn
Output is a hint code and short name that Splunk can map to wording a tech sees:
    H03 dhcp_short_lease

!! The hint list and the patterns below are MY DRAFT from reading CPR RC2.0.4 (needles.cfg, needle_bundles.cfg,
!! cpr_field_catalog.md, EXIT_REASON_AND_FLARE_DESIGN.md). They are not validated against real tickets.
!! Replace/extend HINTS and PATTERNS with the real taxonomy; keep the rest.

Held-out sets: seen_patterns | noisy_unseen (extra benign events, different order) | no_exit (digest built before the
exit reason exists) | healthy_noise (must say H00) | novel_unknown (random rare combos -> must say H99).
"""
import random

HINTS = {
    'H00': 'ok',                    'H01': 'portal_pending',        'H02': 'portal_abandoned',
    'H03': 'dhcp_short_lease',      'H04': 'wifi_flapping',         'H05': 'wifi_auth_fail',
    'H06': 'dns_failing',           'H07': 'no_ip_dhcp',            'H08': 'vpn_profile_missing',
    'H09': 'posture_failed',        'H10': 'posture_svc_down',      'H11': 'hostscan_stuck',
    'H12': 'stale_vpn_session',     'H13': 'resume_network_fail',   'H14': 'update_failing',
    'H15': 'cisco_client_broken',   'H99': 'escalate',
}

EXITS_BAD_NET = ['untrusted:off_prem_no_vpn', 'no_network_connection:no_net_transient', 'apipa_no_gateway:no_net_transient']
EXITS_OK = ['vpn_connected:user_tun', 'vpn_connected:mgmt_tun', 'no_action_dc_reachable:on_prem']
NOISE = ['app_crash', 'bad_logon', 'vault_ok', 'zpa', 'ssid_override', 'pm_state']   # benign: must never change the hint
RARE = ['zpa', 'ssid_override', 'vpn_forced', 'vault_fail', 'reboot', 'upd_fail:share_unreachable', 'bad_logon',
        'app_crash', 'pm_state', 'portal_pass']


def rep(tok, lo, hi, r):
    n = r.randint(lo, hi)
    return tok if n == 1 else '%s*%d' % (tok, n)


# each pattern returns (core tokens in rough order, exit options)
ROUTINE = ['dhcp_renew', 'net_up', 'wifi_up', 'net_down', 'wake', 'dhcp_renew*2', 'wifi_drop', 'dns_to']
def p_ok(r):          return [r.choice(ROUTINE) for _ in range(r.randint(0, 3))], EXITS_OK
def p_portal(r):      return ['net_up', 'portal_redir'], ['portal_suspected:captive_portal', 'waiting_user_response:captive_portal']
def p_aband(r):       return ['portal_redir', 'portal_fail:aband', 'net_down'], ['untrusted:off_prem_no_vpn', 'no_network_connection:no_net_transient']
def p_lease(r):       return [rep('dhcp_renew', 5, 12, r), 'lease=%ds' % r.choice([30, 60, 90, 120, 300])], EXITS_BAD_NET[:1] + EXITS_OK[:1]
def p_flap(r):        return [rep('wifi_drop', 3, 6, r), rep('wifi_up', 3, 6, r), rep('net_down', 2, 5, r)], EXITS_BAD_NET
def p_auth(r):        return [rep('wifi_fail', 2, 6, r)], EXITS_BAD_NET[:2]
def p_dns(r):         return [rep('dns_to', 3, 9, r), 'net_up'], ['untrusted:off_prem_no_vpn', 'vpn_connected_nwcheck_unreachable:user_tun']
def p_noip(r):        return [rep('dhcp_fail', 2, 6, r), 'net_up'], ['apipa_no_gateway:no_net_transient', 'network_changed_no_ip:no_net_transient']
def p_prof(r):        return ['vpn_prof_missing'] + (['vault_restore'] if r.random() < .5 else []), ['untrusted:off_prem_no_vpn', 'state_unknown:cpr_error']
def p_posture(r):     return ['ise_redir', 'ise_fail:%s' % r.choice(['noncompliant', 'timeout', 'rescan_failed'])], ['ise_employee_failed_noncompliant:on_prem', 'ise_employee_failed_timeout:user_tun']
def p_psvc(r):        return ['ise_redir'], ['ise_redirect_no_posture_service:on_prem', 'ise_redirect_no_posture_service:user_tun']
def p_hscan(r):       return [rep('hostscan', 2, 5, r)], ['hostscan_in_progress:vpn_connecting']
def p_stale(r):       return ['vpn_triage:unreachable', rep('vpn_forced', 1, 2, r)], ['vpn_connected_nwcheck_unreachable:user_tun', 'vpn_connected_nwcheck_unreachable:mgmt_tun']
def p_resume(r):      return ['wake', 'wifi_fail', 'net_down'], EXITS_BAD_NET
def p_update(r):      return [rep('upd_fail:%s' % r.choice(['share_unreachable', 'remote_zip_missing']), 2, 4, r)], EXITS_OK
def p_cisco(r):       return [], ['error_no_cisco:cpr_error', 'error_no_vpncli:cpr_error', 'error_no_posturecli:cpr_error']

PATTERNS = {'H00': p_ok, 'H01': p_portal, 'H02': p_aband, 'H03': p_lease, 'H04': p_flap, 'H05': p_auth, 'H06': p_dns,
            'H07': p_noip, 'H08': p_prof, 'H09': p_posture, 'H10': p_psvc, 'H11': p_hscan, 'H12': p_stale,
            'H13': p_resume, 'H14': p_update, 'H15': p_cisco}
# benign noise that must NOT change the answer for a given hint (events that belong to the pattern are excluded)
def noise_for(h, r, n, pool=None):
    pool = pool or NOISE
    return [r.choice(pool) for _ in range(n)]


def digest(h, r, noise_n=None, drop_exit=False, pool=None, shuffle_core=False):
    core, exits = PATTERNS[h](r)
    core = list(core)
    if shuffle_core:
        r.shuffle(core)
    toks = core
    for t in noise_for(h, r, r.randint(0, 2) if noise_n is None else noise_n, pool):
        toks.insert(r.randint(0, len(toks)), t)
    if not drop_exit:
        toks.append('exit=' + r.choice(exits))
    s = ' '.join(toks)
    return s[:140]


def answer(h):
    return '%s %s' % (h, HINTS[h])


def sample(rng):
    k = rng.random()
    if k < 0.09:                                              # novel / unknown combos -> escalate
        toks = [rng.choice(RARE) for _ in range(rng.randint(2, 4))] + ['exit=state_unknown:cpr_error']
        return ' '.join(toks), answer('H99')
    h = rng.choice(list(PATTERNS))
    return digest(h, rng, drop_exit=rng.random() < 0.08), answer(h)


def test_sets():
    r = random.Random(2468)
    hs = list(PATTERNS)
    sets = {
        'seen_patterns': [(digest(h, r), answer(h)) for h in hs for _ in range(12)],
        'noisy_unseen': [(digest(h, r, noise_n=r.randint(3, 4), pool=NOISE, shuffle_core=True), answer(h))
                         for h in hs for _ in range(12)],
        'no_exit': [(digest(h, r, drop_exit=True), answer(h)) for h in hs if h not in ('H00', 'H15') for _ in range(12)],
        'healthy_routine': [(' '.join([r.choice(ROUTINE) for _ in range(r.randint(1, 3))] + ['exit=' + r.choice(EXITS_OK)]), answer('H00')) for _ in range(60)],
        'novel_unknown': [(' '.join([r.choice(RARE) for _ in range(r.randint(2, 4))] + ['exit=state_unknown:cpr_error']), answer('H99'))
                          for _ in range(60)],
    }
    return sets
