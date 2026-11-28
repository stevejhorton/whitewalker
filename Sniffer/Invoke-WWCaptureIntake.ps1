<#
.SYNOPSIS
  CPR-side intake for Sniffer capture requests. Runs as SYSTEM inside a CPR run.

.DESCRIPTION
  GUI (user) drops an EMPTY flag file named
      WWCAP_<guid>[_token]....req          e.g. WWCAP_<guid>_size50_time30m_port443_protoTCP_if12.req
  into %ProgramData%\WhiteWalker\Capture\requests (Authenticated Users: create/write only).
  This function never opens the file. It validates the NAME, takes the requester SID from the
  file OWNER (OS-stamped), applies a per-SID cooldown, deletes the file and writes the trusted
  SYSTEM event the capture task triggers on:
      Application / WhiteWalkerFlareGun / 810   SNIFFER:request|id=<guid>|sid=<sid>|spec=<tokens>
  Full token validation, clamping and defaults live in Invoke-WWCapture.ps1.

  Integration into CPR = dot-source/merge this file and call Invoke-SnifferIntake once per run.
  Initialize-SnifferRequestDir should also run from install.ps1 so the folder exists before the GUI.
#>

$SnifferRoot        = Join-Path $env:ProgramData 'WhiteWalker\Capture'
$SnifferRequestDir  = Join-Path $SnifferRoot 'requests'
$SnifferCooldownDir = Join-Path $SnifferRoot 'cooldown'
$SnifferCooldownSec = 120
$SnifferMaxPerPass  = 5
$SnifferMaxAgeMin   = 60

function Initialize-SnifferRequestDir {
    foreach ($d in $SnifferRoot, $SnifferRequestDir, $SnifferCooldownDir) { New-Item -ItemType Directory -Force -Path $d | Out-Null }
    & icacls $SnifferRoot /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' | Out-Null
    # mirror CPR Initialize-TelemetrySpool: Authenticated Users create/write/read, ObjectInherit only
    $acl = Get-Acl $SnifferRequestDir
    $sid = New-Object System.Security.Principal.SecurityIdentifier('S-1-5-11')
    $fs  = [System.Security.AccessControl.FileSystemRights]
    $rights = $fs::CreateFiles -bor $fs::AppendData -bor $fs::WriteData -bor $fs::ReadData -bor $fs::ReadAttributes -bor $fs::Synchronize
    $acl.AddAccessRule((New-Object System.Security.AccessControl.FileSystemAccessRule($sid, $rights, 'ObjectInherit', 'None', 'Allow')))
    Set-Acl -Path $SnifferRequestDir -AclObject $acl
}

function Invoke-SnifferIntake {
    if (-not (Test-Path $SnifferRequestDir)) { return 0 }
    $sent = 0
    $files = @(Get-ChildItem $SnifferRequestDir -File -ErrorAction SilentlyContinue | Sort-Object CreationTime)
    foreach ($f in $files) {
        if ($sent -ge $SnifferMaxPerPass) { break }
        $drop = $true   # every file seen is consumed: valid -> event, anything else -> deleted
        try {
            $isLink = [bool]($f.Attributes -band [IO.FileAttributes]::ReparsePoint)
            $stale  = $f.CreationTime -lt (Get-Date).AddMinutes(-$SnifferMaxAgeMin)
            if (-not $isLink -and -not $stale -and
                $f.Name -match '^WWCAP_([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})((?:_[A-Za-z0-9-]{1,40}){0,8})\.req$') {
                $id   = $Matches[1]
                $spec = $Matches[2].TrimStart('_')
                $sid  = (Get-Acl -LiteralPath $f.FullName).GetOwner([System.Security.Principal.SecurityIdentifier]).Value
                if ($sid -match '^S-1-5-[\d-]+$') {
                    $cd = Join-Path $SnifferCooldownDir $sid
                    $recent = (Test-Path $cd) -and ((Get-Item $cd).LastWriteTime -gt (Get-Date).AddSeconds(-$SnifferCooldownSec))
                    if (-not $recent) {
                        $payload = "SNIFFER:request|id=$id|sid=$sid|spec=$spec"
                        $p = Start-Process -FilePath 'eventcreate.exe' -WindowStyle Hidden -Wait -PassThru `
                             -ArgumentList "/T INFORMATION /ID 810 /L APPLICATION /SO WhiteWalkerFlareGun /D `"$payload`""
                        if ($p.ExitCode -eq 0) { Set-Content -Path $cd -Value (Get-Date -Format o) -Encoding ASCII; $sent++ }
                        else { $drop = $false }   # event write failed: keep the file for the next run
                    }
                }
            }
        } catch { $drop = $false }
        if ($drop) { Remove-Item -LiteralPath $f.FullName -Force -ErrorAction SilentlyContinue }
    }
    $sent
}
