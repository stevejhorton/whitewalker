# Sniffer

On-demand packet capture for endpoints. User asks, SYSTEM captures, user collects.

## Flow
1. GUI (user) drops an **empty** flag file in `%ProgramData%\WhiteWalker\Capture\requests` (CPR spool ACL pattern). Args live in the filename:
   `WWCAP_<guid>_size50_time30m_port443-80_protoTCP_if12.req`
2. CPR (SYSTEM) runs `Invoke-SnifferIntake` (`Invoke-WWCaptureIntake.ps1`) on its normal run. It never opens the file: validates the name, takes the requester SID from the file owner, applies a per-SID cooldown, deletes the file, writes event **810** (`SNIFFER:request|id|sid|spec`) via `eventcreate`.
3. A SYSTEM task triggers on Application / `WhiteWalkerFlareGun` / 810 and runs `Invoke-WWCapture.ps1` (no args). It only trusts 810 events written by SYSTEM, processes everything newer than its state file, validates, captures with `pktmon`, converts to pcapng, writes **only** to `...\Capture\staging`, ACLs the file read-only to the requester.
4. Flares (CPR convention, `WhiteWalkerFlareGun`, `TAG:key=value|...`, all carry `id`): 811 started, 812 completed, 819 failed. Needles pick these up.
5. GUI sees 812 for its id and copies the file to the browsed path **as the user**.

SYSTEM never writes to a user-chosen path.

## Spec tokens (all optional, `_`-separated, case-insensitive)
| token | meaning | default |
|---|---|---|
| `size<MB>` | size cap, 1-100 | 100 |
| `time<N>[s\|m\|h]` | time cap, 5 s - 4 h (bare N = seconds) | 4h |
| `port<N[-N..]\|all>` | up to 8 ports | all |
| `proto<TCP-UDP-ICMP-ICMPv6-ARP\|all>` | protocols | all |
| `if<ifIndex[-ifIndex..]\|all>` | interfaces by ifIndex | all NICs |
| `pkt<bytes>` | bytes kept per packet, 64-1514 | 128 |

Out-of-range size/time/pkt are clamped; the applied values are reported in 811. Bad ports, protocols, interfaces, SID or tokens are rejected (819). Ports with only ICMP/ARP are rejected.
Capture stops at the first fill of the size cap or the time cap, whichever comes first.

## Direct run (elevated)
`.\Invoke-WWCapture.ps1 -Size 20 -Time 30m -Port 443 -Protocol TCP -Interface Ethernet` (any arg omitted = default above)

## Open items
- Wire `Invoke-SnifferIntake` into a CPR run (see `CPR+/CPR/main/`, BUILD.ps1) and `Initialize-SnifferRequestDir` into install.ps1.
- SYSTEM task XML: event trigger on 810, principal S-1-5-18, `IgnoreNew`.
- Latency: capture starts only after CPR's next run (lease/unlock). GUI should say "armed".
- Verify on Windows: `pktmon status` text, `pktmon filter add` syntax per build, `pktmon list --json` shape, `etl2pcap` pcapng output, eventcreate payload limits, UserId on eventcreate events is S-1-5-18.
- Not built: GUI, needles.
