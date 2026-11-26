#!/usr/bin/env python3
"""Writes a sample haystack_syslog_queue.jsonl in the real row shape, several fake machines, one scenario each."""
import json, sys
from datetime import datetime, timedelta
out = sys.argv[1] if len(sys.argv) > 1 else 'sample_queue.jsonl'
t0 = datetime(2026, 11, 26, 8, 0, 0)
rows = []
def ev(m, u, t, action, **kw):
    f = 'action=%s machine="%s" user="%s" EvtTime="%s"' % (action, m, u, t.strftime('%Y-%m-%dT%H:%M:%S'))
    for k, v in kw.items(): f += ' %s="%s"' % (k, v)
    rows.append({'ts': t.strftime('%Y-%m-%dT%H:%M:%S'), 'payload': f, 'extraInfo': ''})
def needle(m, u, t, label): ev(m, u, t, 'needle_hit', Label=label)
def exit_(m, u, t, r): ev(m, u, t, 'cpr_run_exit', exit_reason=r)

# WS0001: wifi flapping then no network
m, u, t = 'WS0001', 'user_a', t0
for i in range(5):
    needle(m, u, t, 'wlan_disconnected'); t += timedelta(seconds=4)
    needle(m, u, t, 'wlan_connected'); t += timedelta(seconds=5)
    needle(m, u, t, 'net_disconnected'); t += timedelta(seconds=3)
exit_(m, u, t, 'no_network_connection:no_net_transient')
# WS0002: DNS timeouts, VPN not up
m, u, t = 'WS0002', 'user_b', t0 + timedelta(minutes=10)
needle(m, u, t, 'net_connected')
for i in range(7): t += timedelta(seconds=3); needle(m, u, t, 'dns_timeout')
exit_(m, u, t + timedelta(seconds=2), 'untrusted:off_prem_no_vpn')
# WS0003: healthy
m, u, t = 'WS0003', 'user_c', t0 + timedelta(minutes=20)
needle(m, u, t, 'dhcp_renewed'); exit_(m, u, t + timedelta(seconds=5), 'vpn_connected:user_tun')
# WS0004: captive portal then user gives up
m, u, t = 'WS0004', 'user_d', t0 + timedelta(minutes=30)
ev(m, u, t, 'cap_portal_redirect', url='x'); ev(m, u, t + timedelta(seconds=40), 'cap_portal_remediation_failed', portal_type='x')
needle(m, u, t + timedelta(seconds=50), 'net_disconnected'); exit_(m, u, t + timedelta(seconds=55), 'untrusted:off_prem_no_vpn')
# WS0005: wake from sleep, wifi failed
m, u, t = 'WS0005', 'user_e', t0 + timedelta(minutes=40)
needle(m, u, t, 'wake_from_sleep'); needle(m, u, t + timedelta(seconds=3), 'wlan_connect_failed')
needle(m, u, t + timedelta(seconds=6), 'net_disconnected'); exit_(m, u, t + timedelta(seconds=9), 'no_network_connection:no_net_transient')
# WS0006: ISE posture service missing
m, u, t = 'WS0006', 'user_f', t0 + timedelta(minutes=50)
ev(m, u, t, 'ise_posture_redirect'); exit_(m, u, t + timedelta(seconds=4), 'ise_redirect_no_posture_service:on_prem')
# WS0007: never seen combination
m, u, t = 'WS0007', 'user_g', t0 + timedelta(minutes=60)
ev(m, u, t, 'zpa_detected'); needle(m, u, t + timedelta(seconds=2), 'unexpected_reboot'); ev(m, u, t + timedelta(seconds=3), 'xml_vault_failed')
exit_(m, u, t + timedelta(seconds=6), 'state_unknown:cpr_error')
with open(out, 'w') as f:
    for r in sorted(rows, key=lambda r: r['ts']): f.write(json.dumps(r) + '\n')
print('wrote', len(rows), 'rows ->', out)
