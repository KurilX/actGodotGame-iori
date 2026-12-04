# actGame local workbenches - one-click start / stop
#
# Usage (from project root):
#   powershell -NoProfile -File tools\start_workbenches.ps1           # start all (skip running)
#   powershell -NoProfile -File tools\start_workbenches.ps1 -Stop     # stop all
#   powershell -NoProfile -File tools\start_workbenches.ps1 -Restart  # restart all
#
# Why not a .bat: cmd's `start "" /b` child processes die with the script,
# and Chinese comments in .bat break under the GBK console codepage.
#
# NOTE: keep this file ASCII-only! PowerShell 5.1 reads .ps1 as GBK on this
# machine (system locale zh-CN), so UTF-8 Chinese anywhere in the file corrupts
# the parser and later code silently misbehaves. All comments stay in English.
#
# The hub (port 8760) is first in the list: it is the navigation page at
# http://127.0.0.1:8760/ and can start/stop the other benches by itself.

param(
    [switch]$Stop,
    [switch]$Restart
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Python = 'D:\Program Files\Python312\python.exe'

$Benches = @(
    @{ Port = 8760; Script = 'hub_server.py';           Name = 'hub' }
    @{ Port = 8777; Script = 'layout_server.py';        Name = 'frame-align' }
    @{ Port = 8778; Script = 'sheet_studio_server.py';  Name = 'sheet-studio' }
    @{ Port = 8779; Script = 'video_kframe_server.py';  Name = 'video-kframe' }
    @{ Port = 8791; Script = 'ark_gen_server.py';       Name = 'ark-gen' }
)

function Get-AllListeners {
    # One netstat snapshot -> hashtable port => pid. Calling netstat once per
    # port (5x) took seconds; this is one process spawn total.
    $map = @{}
    $lines = & netstat -ano -p TCP 2>$null
    foreach ($line in $lines) {
        if ($line -match "^\s*TCP\s+\S+:(\d+)\s+\S+\s+LISTENING\s+(\d+)\s*$") {
            $p = [int]$Matches[1]
            if (-not $map.ContainsKey($p)) { $map[$p] = [int]$Matches[2] }
        }
    }
    return $map
}

function Get-Listener([int]$Port) {
    # Get-NetTCPConnection blocks for tens of seconds on this machine (WMI stall),
    # which made -Stop time out. Parse netstat instead: milliseconds.
    # NOTE: keep this file ASCII-only. PowerShell reads .ps1 as GBK here,
    # so UTF-8 Chinese comments corrupt the following lines.
    $map = Get-AllListeners
    if ($map.ContainsKey($Port)) {
        return [pscustomobject]@{
            OwningProcess = $map[$Port]
            Port          = $Port
            State         = 'Listen'
        }
    }
    return $null
}

function Stop-Bench($b) {
    $c = Get-Listener $b.Port
    if (-not $c) {
        Write-Host "[skip] $($b.Name) port $($b.Port) not running" -ForegroundColor DarkGray
        return
    }
    $procId = $c.OwningProcess
    try {
        Stop-Process -Id $procId -Force -ErrorAction Stop
        Write-Host "[stop] $($b.Name) port $($b.Port) pid $procId" -ForegroundColor Yellow
    } catch {
        Write-Host "[fail] $($b.Name) cannot stop pid $procId : $_" -ForegroundColor Red
    }
}

function Start-Bench($b) {
    $c = Get-Listener $b.Port
    if ($c -and -not $Restart) {
        Write-Host "[skip] $($b.Name) port $($b.Port) already running (pid $($c.OwningProcess))" -ForegroundColor DarkGray
        return
    }
    $args = @('-X', 'utf8', (Join-Path 'tools' $b.Script), '--port', "$($b.Port)")
    Start-Process -FilePath $Python -ArgumentList $args -WorkingDirectory $Root -WindowStyle Hidden -PassThru | Out-Null
    Write-Host "[start] $($b.Name) port $($b.Port)" -ForegroundColor Green
}

if ($Stop -or $Restart) {
    foreach ($b in $Benches) { Stop-Bench $b }
    if ($Stop) { exit 0 }
    Start-Sleep -Seconds 2
}

foreach ($b in $Benches) { Start-Bench $b }

Write-Host ''
# Retry loop: Python + ONNX import takes a few seconds, a single 4s wait
# reports false DOWN when the machine is busy. One netstat snapshot per round.
$ok = 0
for ($attempt = 1; $attempt -le 15; $attempt++) {
    Start-Sleep -Milliseconds 900
    $map = Get-AllListeners
    $ok = 0
    foreach ($b in $Benches) {
        if ($map.ContainsKey([int]$b.Port)) { $ok++ }
    }
    if ($ok -eq $Benches.Count) { break }
}

$final = Get-AllListeners
foreach ($b in $Benches) {
    if ($final.ContainsKey([int]$b.Port)) {
        Write-Host "  OK   http://127.0.0.1:$($b.Port)/  $($b.Name)  (pid $($final[[int]$b.Port]))" -ForegroundColor Green
    } else {
        Write-Host "  DOWN http://127.0.0.1:$($b.Port)/  $($b.Name)" -ForegroundColor Red
    }
}
Write-Host ''
if ($ok -eq $Benches.Count) {
    Write-Host "all $ok/$($Benches.Count) workbenches ready." -ForegroundColor Green
} else {
    Write-Host "only $ok/$($Benches.Count) up, check output above." -ForegroundColor Yellow
}
