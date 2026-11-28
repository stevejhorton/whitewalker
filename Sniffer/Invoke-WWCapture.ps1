<#
.SYNOPSIS
  WhiteWalker packet capture (pktmon engine). Runs elevated / SYSTEM. PS 5.1 compatible.

.DESCRIPTION
  Event mode (default, no args): run by a SYSTEM task triggered on Application / source
  WhiteWalkerFlareGun / EventID 810. Event 810 is written by CPR (SYSTEM) after it validates a
  user-dropped request file; this script only trusts 810 events whose record UserId is SYSTEM.
  It processes every 810 newer than the last one handled (state file), oldest first.

    810 payload:  SNIFFER:request|id=<guid>|sid=<requester SID>|spec=<tokens>
    spec tokens (joined by _ , all optional, case-insensitive):
      size<MB>  time<N>[s|m|h]  pkt<bytes>  port<N[-N..]|all>  proto<TCP-UDP-ICMP-ICMPv6-ARP|all>  if<ifIndex[-ifIndex..]|all>
      e.g.  size50_time30m_port443-80_protoTCP_if12

  Defaults when a token is missing: size = max, time = max, ports = all, protocols = all,
  interfaces = all NICs (pktmon 'nics'; inactive NICs carry nothing), pkt = 128.

  Direct mode: elevated run with explicit args (-Size -Time -Port -Protocol -Interface -PktSize).

  SYSTEM only ever writes to the staging dir; the user-context GUI copies the result out.
  Lifecycle events (CPR flare convention: eventcreate.exe, TAG:key=value|key=value):
    811 SNIFFER:started | 812 SNIFFER:completed | 819 SNIFFER:failed

.NOTES
  Size cap = stop at first fill (circular ring is a backstop). Time cap = hard stop.
  Admin-owned request files carry owner S-1-5-32-544; staged file then grants that group read.
  UNTESTED on Windows: verify pktmon status text, filter syntax and 'pktmon list --json' shape.
#>
[CmdletBinding(DefaultParameterSetName = 'Event')]
param(
    [Parameter(ParameterSetName = 'Direct')][int]$Size,          # MB
    [Parameter(ParameterSetName = 'Direct')][string]$Time,       # 90 | 90s | 30m | 2h
    [Parameter(ParameterSetName = 'Direct')][int[]]$Port,
    [Parameter(ParameterSetName = 'Direct')][string[]]$Protocol,
    [Parameter(ParameterSetName = 'Direct')][string[]]$Interface, # adapter names
    [Parameter(ParameterSetName = 'Direct')][int]$PktSize,
    [Parameter(ParameterSetName = 'Direct')][string]$RequesterSid
)

Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'
$Mode  = $PSCmdlet.ParameterSetName   # $PSCmdlet is null inside plain functions
$Bound = $PSBoundParameters

# ---- policy -------------------------------------------------------------
$CapRoot = Join-Path $env:ProgramData 'WhiteWalker\Capture'
$Cfg = @{
    Root           = $CapRoot
    StagingRoot    = Join-Path $CapRoot 'staging'
    StateFile      = Join-Path $CapRoot 'last_request.txt'
    EventSource    = 'WhiteWalkerFlareGun'
    SizeMB         = @(1, 100)          # default = max
    TimeSec        = @(5, 14400)        # 5s .. 4h, default = max
    PktSize        = @(64, 1514)
    DefaultPktSize = 128
    MaxPorts       = 8
    MaxPerRun      = 5
    MaxEventAgeMin = 60
    RetentionHours = 24
    Protocols      = @('TCP', 'UDP', 'ICMP', 'ICMPv6', 'ARP')
}
$IdRequest = 810; $IdStarted = 811; $IdDone = 812; $IdFail = 819

# ---- helpers ------------------------------------------------------------
function Write-WWEvent([int]$Id, [string]$Type, [string]$Tag, [hashtable]$Data) {
    # CPR convention: eventcreate.exe, ArgumentList as ONE quoted string, no double quotes in payload.
    $parts = @("SNIFFER:$Tag")
    foreach ($k in ($Data.Keys | Sort-Object)) {
        $v = $Data[$k]; if ($v -is [array]) { $v = $v -join ',' }
        $parts += ("{0}={1}" -f $k, ("$v" -replace '["\r\n|]', ' '))
    }
    $payload = $parts -join '|'
    if ($payload.Length -gt 900) { $payload = $payload.Substring(0, 900) }
    try {
        $p = Start-Process -FilePath 'eventcreate.exe' -WindowStyle Hidden -Wait -PassThru `
             -ArgumentList "/T $Type /ID $Id /L APPLICATION /SO $($Cfg.EventSource) /D `"$payload`""
        if ($p.ExitCode -ne 0) { Write-Warning "eventcreate exit $($p.ExitCode)" }
    } catch { Write-Warning "event write failed: $_" }
}

function Clamp([int]$v, [int[]]$range) { [Math]::Min([Math]::Max($v, $range[0]), $range[1]) }

function Test-Admin {
    $p = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function ConvertTo-Seconds([string]$n, [string]$unit) {
    $v = [int64]$n
    switch ($unit.ToLower()) { 'h' { $v *= 3600 } 'm' { $v *= 60 } default { } }
    [int][Math]::Min($v, [int]::MaxValue)    # clamped to policy later
}

function Initialize-CaptureDirs {
    foreach ($d in $Cfg.Root, $Cfg.StagingRoot) { New-Item -ItemType Directory -Force -Path $d | Out-Null }
    & icacls $Cfg.Root /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' | Out-Null
}

function Get-PktmonComponents {   # shape-agnostic: any object with Id + Name/Description
    $found = New-Object System.Collections.ArrayList
    $walk = {
        param($o)
        if ($null -eq $o) { return }
        if ($o -is [System.Collections.IEnumerable] -and $o -isnot [string]) { foreach ($i in $o) { & $walk $i }; return }
        if ($o -is [psobject]) {
            $names = $o.PSObject.Properties.Name
            if ($names -contains 'Id' -and ($names -contains 'Name' -or $names -contains 'Description')) { [void]$found.Add($o) }
            foreach ($pn in $names) { & $walk $o.$pn }
        }
    }
    & $walk ((& pktmon list --json) -join "`n" | ConvertFrom-Json)
    $found
}

function Test-PktmonRunning {
    $st = (& pktmon status) -join ' '
    ($st -match '(?i)\brunning\b') -and ($st -notmatch '(?i)not\s+running')
}

# ---- request intake -----------------------------------------------------
# Request = hashtable; ABSENT key means "use default".
function ConvertFrom-Spec([string]$spec) {
    $o = @{}
    foreach ($t in ($spec -split '_' | Where-Object { $_ })) {
        if     ($t -match '^size(\d{1,4})$')                      { $o.MaxSizeMB  = [int]$Matches[1] }
        elseif ($t -match '^time(\d{1,9})([smhSMH]?)$')           { $o.MaxTimeSec = ConvertTo-Seconds $Matches[1] $Matches[2] }
        elseif ($t -match '^pkt(\d{1,4})$')                       { $o.PktSize    = [int]$Matches[1] }
        elseif ($t -match '^port(all|\d{1,5}(-\d{1,5})*)$')       { if ($Matches[1] -ne 'all') { $o.Port = @($Matches[1] -split '-' | ForEach-Object { [int]$_ }) } }
        elseif ($t -match '^proto(all|[A-Za-z0-9]+(-[A-Za-z0-9]+)*)$') { if ($Matches[1] -ne 'all') { $o.Protocol = @($Matches[1] -split '-') } }
        elseif ($t -match '^if(all|\d{1,5}(-\d{1,5})*)$')         { if ($Matches[1] -ne 'all') { $o.IfIndex = @($Matches[1] -split '-' | ForEach-Object { [int]$_ }) } }
        else { throw "bad spec token: $t" }
    }
    $o
}

function Get-NextIntakeEvent {
    [long]$last = -1   # typed: [ref] to TryParse(long) fails on an int variable
    if (Test-Path $Cfg.StateFile) { [void][long]::TryParse((Get-Content $Cfg.StateFile -Raw).Trim(), [ref]$last) }
    $evs = @(Get-WinEvent -FilterHashtable @{ LogName = 'Application'; ProviderName = $Cfg.EventSource; Id = $IdRequest } `
                          -MaxEvents 100 -ErrorAction SilentlyContinue |
             Where-Object { $_.UserId -and $_.UserId.Value -eq 'S-1-5-18' -and $_.TimeCreated -gt (Get-Date).AddMinutes(-$Cfg.MaxEventAgeMin) })
    if ($evs.Count -eq 0) { return $null }
    if ($last -lt 0) { return ($evs | Sort-Object RecordId -Descending | Select-Object -First 1) }   # no state: newest only
    $evs | Where-Object { $_.RecordId -gt $last } | Sort-Object RecordId | Select-Object -First 1
}

function ConvertFrom-IntakeEvent($ev) {
    $kv = @{}
    $segs = $ev.Message -split '\|'
    if ($segs[0].Trim() -ne 'SNIFFER:request') { throw 'not a SNIFFER:request event' }
    foreach ($s in $segs | Select-Object -Skip 1) { $i = $s.IndexOf('='); if ($i -gt 0) { $kv[$s.Substring(0, $i).Trim()] = $s.Substring($i + 1).Trim() } }
    $r = ConvertFrom-Spec $(if ($kv.ContainsKey('spec')) { $kv['spec'] } else { '' })
    $r.Sid = $(if ($kv.ContainsKey('sid')) { $kv['sid'] } else { '' })
    $g = [guid]::Empty
    $r.Id = $(if ($kv.ContainsKey('id') -and [guid]::TryParse($kv['id'], [ref]$g)) { $g.ToString() } else { [guid]::NewGuid().ToString() })
    $r
}

function Confirm-Request($r) {
    $a = @{}   # what actually gets applied (reported back)
    $a.maxSizeMB  = $(if ($r.ContainsKey('MaxSizeMB'))  { Clamp $r.MaxSizeMB  $Cfg.SizeMB }  else { $Cfg.SizeMB[1] })
    $a.maxTimeSec = $(if ($r.ContainsKey('MaxTimeSec')) { Clamp $r.MaxTimeSec $Cfg.TimeSec } else { $Cfg.TimeSec[1] })
    $a.pktSize    = $(if ($r.ContainsKey('PktSize'))    { Clamp $r.PktSize    $Cfg.PktSize } else { $Cfg.DefaultPktSize })

    $ports = @(); if ($r.ContainsKey('Port')) { $ports = @($r.Port | Where-Object { $null -ne $_ }) }
    if ($ports.Count -gt $Cfg.MaxPorts) { throw "too many ports (max $($Cfg.MaxPorts))" }
    foreach ($p in $ports) { if ($p -lt 1 -or $p -gt 65535) { throw "bad port $p" } }
    $a.ports = @($ports | Sort-Object -Unique)

    $protos = @()
    if ($r.ContainsKey('Protocol')) {
        foreach ($p in @($r.Protocol | Where-Object { $_ })) {
            $m = $Cfg.Protocols | Where-Object { $_ -ieq $p }
            if (-not $m) { throw "protocol not allowed: $p" }
            $protos += $m
        }
    }
    $a.protocols = @($protos | Sort-Object -Unique)
    if ($a.ports.Count -gt 0 -and $a.protocols.Count -gt 0 -and -not ($a.protocols | Where-Object { $_ -in 'TCP', 'UDP' })) {
        throw 'ports require TCP or UDP'
    }

    $ifs = @()
    if ($r.ContainsKey('IfIndex')) {
        foreach ($i in $r.IfIndex) {
            $ad = Get-NetAdapter -InterfaceIndex $i -IncludeHidden -ErrorAction SilentlyContinue
            if (-not $ad) { throw "unknown interface index: $i" }
            $ifs += $ad
        }
        $a.interfaces = @($ifs | ForEach-Object { $_.Name })
    } else {   # default: all NICs; report which are currently up
        $a.interfaces = @(Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq 'Up' } | ForEach-Object { $_.Name })
    }
    $a.adapters = $ifs

    if ($r.Sid -and $r.Sid -notmatch '^S-1-5-[\d-]+$') { throw 'bad requester SID' }
    $a.sid = $r.Sid
    $a
}

# ---- one capture --------------------------------------------------------
function Invoke-Capture($req) {
    $started = $false; $etl = $null
    try {
        $a  = Confirm-Request $req
        $id = $req.Id
        if (Test-PktmonRunning) { throw 'pktmon already running (owned by something else)' }

        $etl  = Join-Path $Cfg.StagingRoot "WW_$id.etl"
        $pcap = Join-Path $Cfg.StagingRoot "WW_$id.pcapng"

        # filters: OR across filters. none requested = capture all
        & pktmon filter remove | Out-Null
        $tcpudp = @($a.protocols | Where-Object { $_ -in 'TCP', 'UDP' })
        if ($a.ports.Count -gt 0) {
            if ($tcpudp.Count -eq 0) { $tcpudp = @('TCP', 'UDP') }
            foreach ($t in $tcpudp) { foreach ($p in $a.ports) { & pktmon filter add "ww-$t-$p" -t $t -p $p | Out-Null } }
        } else {
            foreach ($t in $tcpudp) { & pktmon filter add "ww-$t" -t $t | Out-Null }
        }
        foreach ($t in @($a.protocols | Where-Object { $_ -in 'ICMP', 'ICMPv6' })) { & pktmon filter add "ww-$t" -t $t | Out-Null }
        if ($a.protocols -contains 'ARP') { & pktmon filter add 'ww-ARP' -d ARP | Out-Null }

        # components
        $comp = @('nics')
        if ($a.adapters.Count -gt 0) {
            $all = Get-PktmonComponents
            $ids = @()
            foreach ($ad in $a.adapters) {
                $hit = $all | Where-Object { ($_.PSObject.Properties['Name'] -and $_.Name -ieq $ad.Name) -or
                                              ($_.PSObject.Properties['Description'] -and $_.Description -ieq $ad.InterfaceDescription) } |
                       Select-Object -First 1
                if (-not $hit) { throw "no pktmon component for interface $($ad.Name)" }
                $ids += [string]$hit.Id
            }
            $comp = $ids
        }

        $capBytes = [int64]$a.maxSizeMB * 1MB
        $pa = @('start', '--capture', '--comp') + $comp +
              @('--pkt-size', [string]$a.pktSize, '--file-name', $etl, '--file-size', [string]$a.maxSizeMB, '--log-mode', 'circular')
        & pktmon @pa | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "pktmon start failed ($LASTEXITCODE)" }
        $started = $true
        Write-WWEvent $IdStarted 'INFORMATION' 'started' @{ requestId = $id; sid = $a.sid
            maxSizeMB = $a.maxSizeMB; maxTimeSec = $a.maxTimeSec; pktSize = $a.pktSize
            ports = $(if ($a.ports.Count) { $a.ports } else { 'all' }); protocols = $(if ($a.protocols.Count) { $a.protocols } else { 'all' })
            interfaces = $a.interfaces }

        $sw = [Diagnostics.Stopwatch]::StartNew(); $reason = 'time'
        while ($sw.Elapsed.TotalSeconds -lt $a.maxTimeSec) {
            Start-Sleep -Milliseconds 500
            if ((Test-Path $etl) -and ((Get-Item $etl).Length -ge ($capBytes * 0.98))) { $reason = 'size'; break }
        }
        $dur = [Math]::Round($sw.Elapsed.TotalSeconds, 1)

        & pktmon stop | Out-Null; $started = $false
        & pktmon filter remove | Out-Null
        & pktmon etl2pcap $etl --out $pcap | Out-Null
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path $pcap)) { throw 'etl2pcap failed' }
        Remove-Item $etl -Force -ErrorAction SilentlyContinue

        # lock down: SYSTEM + Admins full, requester read-only
        $grant = @('/inheritance:r', '/grant:r', '*S-1-5-18:F', '*S-1-5-32-544:F')
        if ($a.sid) { $grant += "*$($a.sid):R" }
        & icacls $pcap @grant | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'icacls failed' }

        Write-WWEvent $IdDone 'INFORMATION' 'completed' @{ requestId = $id; sid = $a.sid; file = (Split-Path $pcap -Leaf)
            bytes = (Get-Item $pcap).Length; durationSec = $dur; stopReason = $reason }
    }
    catch {
        Write-WWEvent $IdFail 'ERROR' 'failed' @{ requestId = $(if ($req) { $req.Id } else { '' }); sid = $(if ($req -and $req.ContainsKey('Sid')) { $req.Sid } else { '' }); error = "$_" }
        if ($etl) { Remove-Item $etl -Force -ErrorAction SilentlyContinue }
    }
    finally {
        if ($started) { & pktmon stop | Out-Null; & pktmon filter remove | Out-Null }
    }
}

# ---- main ---------------------------------------------------------------
if (-not (Test-Admin)) { throw 'must run elevated or as SYSTEM' }

$mutex = New-Object System.Threading.Mutex($false, 'Global\WhiteWalkerCapture')
if (-not $mutex.WaitOne(0)) { exit 2 }   # a run is active; its loop picks up newer 810 events
try {
    Initialize-CaptureDirs
    Get-ChildItem $Cfg.StagingRoot -Filter 'WW_*' -File -ErrorAction SilentlyContinue |
        Where-Object { $_.LastWriteTime -lt (Get-Date).AddHours(-$Cfg.RetentionHours) } |
        Remove-Item -Force -ErrorAction SilentlyContinue

    if ($Mode -eq 'Direct') {
        $r = @{ Sid = $RequesterSid; Id = [guid]::NewGuid().ToString() }
        if ($Bound.ContainsKey('Size'))     { $r.MaxSizeMB = $Size }
        if ($Bound.ContainsKey('PktSize'))  { $r.PktSize = $PktSize }
        if ($Bound.ContainsKey('Port'))     { $r.Port = @($Port) }
        if ($Bound.ContainsKey('Protocol')) { $r.Protocol = @($Protocol) }
        if ($Bound.ContainsKey('Time')) {
            if ($Time -notmatch '^(\d{1,9})([smhSMH]?)$') { throw "bad -Time '$Time' (use 90, 90s, 30m, 2h)" }
            $r.MaxTimeSec = ConvertTo-Seconds $Matches[1] $Matches[2]
        }
        if ($Bound.ContainsKey('Interface')) {
            $r.IfIndex = @($Interface | ForEach-Object {
                $ad = Get-NetAdapter -Name $_ -IncludeHidden -ErrorAction SilentlyContinue
                if (-not $ad) { throw "unknown interface: $_" }; $ad.InterfaceIndex })
        }
        Invoke-Capture $r
    } else {
        $done = 0
        while ($done -lt $Cfg.MaxPerRun) {
            $ev = Get-NextIntakeEvent
            if (-not $ev) { break }
            Set-Content -Path $Cfg.StateFile -Value $ev.RecordId -Encoding ASCII   # mark first: a crash must not replay it
            $req = $null
            try { $req = ConvertFrom-IntakeEvent $ev }
            catch { Write-WWEvent $IdFail 'ERROR' 'failed' @{ requestId = ''; error = "bad request: $_" }; $done++; continue }
            Invoke-Capture $req
            $done++
        }
    }
}
finally { $mutex.ReleaseMutex(); $mutex.Dispose() }
