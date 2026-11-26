#!/usr/bin/env python3
"""Local CPR hint pipeline (no PowerShell needed).

  queue JSONL (haystack_syslog_queue.jsonl format: {"ts","payload","extraInfo"}, payload = key="value" pairs)
    -> group rows into runs (by machine, a gap of RUN_GAP seconds starts a new run)
    -> digest line per run (event words + counts; no user/machine/IP/SSID)
    -> tiny model (C binary, ../tiny21_port/tiny -m ../models/cprhints.bin)
    -> hint row appended to an OUTPUT file in the same JSONL shape:
       action=cpr_hint EvtTime machine user hint=H04 hint_name=wifi_flapping digest="..."

Never feeds its own cpr_hint rows back in. Machine/user/EvtTime are copied from the run's last row.
Usage:  cpr_digest.py QUEUE.jsonl [--out hints.jsonl] [--model ../models/cprhints.bin] [--gap 90] [--quiet]
"""
import argparse, json, os, re, subprocess, sys
from datetime import datetime

KV = re.compile(r'(\w+)=(?:"([^"]*)"|(\S+))')

# real needle Label / tee action  ->  model token.  Unmapped events are ignored (not noise tokens).
LABEL = {
    'wlan_connected': 'wifi_up', 'wlan_connect_failed': 'wifi_fail', 'wlan_disconnected': 'wifi_drop',
    'network_connected': 'net_up', 'net_connected': 'net_up',
    'network_disconnected': 'net_down', 'net_disconnected': 'net_down',
    'dhcp_plummed': 'dhcp_renew', 'dhcp_renewed': 'dhcp_renew', 'dhcp_not_plummed': 'dhcp_fail',
    'dns_timeout': 'dns_to', 'failed_logon': 'bad_logon', 'app_crash': 'app_crash', 'app_crash_any': 'app_crash',
    'app_hang': 'app_crash', 'wake_from_sleep': 'wake', 'resume_from_sleep': 'wake',
    'unexpected_reboot': 'reboot', 'power_state_change': 'pm_state', 'ms_powermgmt_state_change': 'pm_state',
}
ACTION = {
    'cap_portal_redirect': 'portal_redir', 'cap_portal_remediation_passed': 'portal_pass',
    'cap_portal_remediation_failed': 'portal_fail:aband', 'zpa_detected': 'zpa',
    'ssid_crosscheck_override': 'ssid_override', 'vpn_disconnect_forced': 'vpn_forced',
    'xml_vault_passed': 'vault_ok', 'xml_vault_failed': 'vault_fail', 'xml_vault_restore': 'vault_restore',
    'cpr_self_update_failed': 'upd_fail:share_unreachable',
    'ise_posture_redirect': 'ise_redir', 'ise_posture_failed': 'ise_fail:noncompliant',
}
SKIP_ACTIONS = {'cpr_hint'}          # never read our own output
DUP_OK = {'wifi_drop', 'wifi_up', 'net_down', 'dhcp_renew', 'dhcp_fail', 'dns_to', 'wifi_fail', 'vpn_forced', 'hostscan', 'upd_fail:share_unreachable'}


def parse(payload):
    return {m.group(1): (m.group(2) if m.group(2) is not None else m.group(3)) for m in KV.finditer(payload)}


def ts(row, f):
    for v in (f.get('EvtTime'), row.get('ts')):
        if v:
            try: return datetime.fromisoformat(v.replace('Z', '+00:00')).timestamp()
            except ValueError: pass
    return 0.0


def token(f):
    a = (f.get('action') or '').lower()
    if a in SKIP_ACTIONS: return None
    if a == 'needle_hit': return LABEL.get((f.get('Label') or '').lower())
    if a == 'network_state' and f.get('lease_sec', '').isdigit():
        return 'lease=%ss' % f['lease_sec']
    if a == 'cpr_run_exit' or f.get('exit_reason'):
        return 'exit=' + f.get('exit_reason', '')
    return ACTION.get(a)


def runs(rows, gap):
    by = {}
    for r in rows:
        f = parse(r.get('payload', ''))
        if f.get('action', '').lower() in SKIP_ACTIONS: continue
        by.setdefault(f.get('machine', '?'), []).append((ts(r, f), f))
    for m, evs in by.items():
        evs.sort(key=lambda x: x[0])
        cur, last = [], None
        for t, f in evs:
            if last is not None and t - last > gap and cur:
                yield m, cur; cur = []
            cur.append((t, f)); last = t
        if cur: yield m, cur


def digest(evs):
    toks, exit_tok, lease = [], None, None
    for _, f in evs:
        t = token(f)
        if not t: continue
        if t.startswith('exit='): exit_tok = t; continue
        if t.startswith('lease='): lease = t; continue
        toks.append(t)
    out = []
    for t in toks:                                # run-length encode, keep first-seen order of each distinct token
        if out and out[-1][0] == t: out[-1][1] += 1
        else: out.append([t, 1])
    merged, seen = [], {}
    for t, n in out:
        if t in seen: seen[t][1] += n
        else: seen[t] = [t, n]; merged.append(seen[t])
    s = ' '.join(t if n == 1 else '%s*%d' % (t, n) for t, n in merged)
    if lease: s += ' ' + lease
    if exit_tok: s += ' ' + exit_tok
    return s.strip()[:140]


def ask(model_bin, model, lines):
    inp = '\n'.join(lines) + '\n'
    p = subprocess.run([model_bin, '-m', model], input=inp, capture_output=True, text=True, timeout=120)
    ans = re.findall(r'^>\s+(H\d\d)\s+(\S+)', p.stdout, re.M)
    return ans


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('queue'); ap.add_argument('--out', default='hints.jsonl')
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument('--model', default=os.path.join(here, '../models/cprhints.bin'))
    ap.add_argument('--bin', default=os.path.join(here, '../tiny21_port/tiny'))
    ap.add_argument('--gap', type=float, default=90); ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(a.queue) if l.strip()]
    rs = [(m, evs, digest(evs)) for m, evs in runs(rows, a.gap)]
    rs = [x for x in rs if x[2]]
    ans = ask(a.bin, a.model, [d for _, _, d in rs])
    if len(ans) != len(rs): sys.exit('model answered %d of %d digests' % (len(ans), len(rs)))
    n_out = 0
    with open(a.out, 'a') as o:
        for (m, evs, d), (code, name) in zip(rs, ans):
            if code == 'H00': 
                if not a.quiet: print('%-12s H00 ok            | %s' % (m, d))
                continue
            f = evs[-1][1]
            payload = 'action=cpr_hint machine="%s" user="%s" EvtTime="%s" hint="%s" hint_name="%s" digest="%s"' % (
                m, f.get('user', ''), f.get('EvtTime', ''), code, name, d)
            o.write(json.dumps({'ts': f.get('EvtTime', ''), 'payload': payload, 'extraInfo': ''}) + '\n'); n_out += 1
            if not a.quiet: print('%-12s %s %-18s| %s' % (m, code, name, d))
    print('%d runs, %d hint rows -> %s' % (len(rs), n_out, a.out))

if __name__ == '__main__':
    main()
