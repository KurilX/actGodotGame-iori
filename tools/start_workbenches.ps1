# Portable Windows launcher. No packages installed; no changes to PATH.
[CmdletBinding()]
param([string]$Python, [switch]$Check, [switch]$Stop, [switch]$Restart)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Benches = @(
    @{Port=8760; Script='hub_server.py'; Name='hub'; Mods=@()},
    @{Port=8777; Script='layout_server.py'; Name='align'; Mods=@()},
    @{Port=8778; Script='sheet_studio_server.py'; Name='sheet'; Mods=@('numpy','PIL','scipy')},
    @{Port=8779; Script='video_kframe_server.py'; Name='kframe'; Mods=@('numpy','PIL','scipy','imageio_ffmpeg')},
    @{Port=8791; Script='ark_gen_server.py'; Name='arkgen'; Mods=@()}
)
function Get-Listeners {
    $map=@{}
    foreach ($line in (& netstat -ano -p TCP 2>$null)) {
        if($line -match '^\s*TCP\s+\S+:(\d+)\s+\S+\s+LISTENING\s+(\d+)\s*$'){
            $map[[int]$Matches[1]]=[int]$Matches[2]
        }
    }
    return $map
}
# Only stop processes started by THIS launcher/worktree; PID reuse must not count.
$hash=[Security.Cryptography.SHA256]::Create()
try {$key=[BitConverter]::ToString($hash.ComputeHash([Text.Encoding]::UTF8.GetBytes($Root.ToUpperInvariant()))).Replace('-','')} finally {$hash.Dispose()}
$receipts=Join-Path $env:LOCALAPPDATA ('SequenceWorkbench\'+$key)
function Get-Owned($b,[int]$processId){
    $path=Join-Path $receipts ($b.Port.ToString()+'.json')
    if(!$processId -or !(Test-Path -LiteralPath $path)){return $false}
    try {
        $r=Get-Content -Raw -LiteralPath $path | ConvertFrom-Json
        $proc=Get-Process -Id $processId -ErrorAction Stop
        return ($processId -eq $r.id -and $proc.StartTime.ToUniversalTime().Ticks.ToString() -eq $r.started -and $r.script -eq $b.Script)
    } catch {return $false}
}
$ports=Get-Listeners
if(!$Check -and ($Stop -or $Restart)){
    foreach ($b in $Benches){
        $processId=$ports[[int]$b.Port]
        if(!$processId){continue}
        if(!(Get-Owned $b $processId)){Write-Output "[keep] $($b.Name): port $($b.Port) owned elsewhere (pid $processId)";continue}
        Stop-Process -Id $processId -ErrorAction Stop
        Wait-Process -Id $processId -Timeout 4 -ErrorAction SilentlyContinue
        Write-Output "[stop] $($b.Name): pid $processId"
    }
    if($Stop){return}
    $ports=Get-Listeners
}
# Explicit means explicit: if unavailable, report it rather than silently using something else.
$candidates=@()
if($Python){$candidates+=@($Python)}
else {
    foreach($v in @('.venv','venv')){$candidates+=@(Join-Path $Root "$v\Scripts\python.exe")}
    foreach($n in @('python.exe','python3.exe')){
        $candidates+=@(Get-Command $n -All -ErrorAction SilentlyContinue | ForEach-Object {$_.Source})
    }
    $pycmd=Get-Command py.exe -ErrorAction SilentlyContinue
    if($pycmd){$candidates+=@(& $pycmd.Source -3 -c 'import sys; print(sys.executable)' 2>$null)}
    $uv=Get-Command uv.exe -ErrorAction SilentlyContinue
    if($uv){$candidates+=@(& $uv.Source python find --no-python-downloads 2>$null)}
}
function Test-Dependencies([string]$exe,$mods){
    $code='import importlib,sys; assert sys.version_info >= (3,10), "Python 3.10 or newer required"; [importlib.import_module(m) for m in sys.argv[1:]]'
    $msg=(& $exe -c $code @mods 2>&1 | Out-String)
    if($LASTEXITCODE -ne 0){return $msg.Trim().Split([char]10)[-1]}
    return ''
}
$best=$null;$bestMissing=10;$probes=@{}
foreach($p in @($candidates | Select-Object -Unique)){
    if(!$p -or !(Test-Path -LiteralPath $p -PathType Leaf) -or $p -match '\\WindowsApps\\'){continue}
    try{$exe=(Resolve-Path -LiteralPath $p).Path
        if(Test-Dependencies $exe @()){continue}
        $results=@{};$missing=0
        foreach($b in $Benches){$results[$b.Name]=Test-Dependencies $exe $b.Mods;if($results[$b.Name]){$missing++}}
        if($missing -lt $bestMissing){$best=$exe;$bestMissing=$missing;$probes=$results}
        if(!$missing){break}
    }catch{continue}
}
if(!$best){Write-Output '[blocked] No working Python 3.10+. Pass -Python <full path> or create .venv\Scripts\python.exe.';exit 2}
Write-Output "[python] $best"
$fail=0
foreach($b in $Benches){
    $port=[int]$b.Port;$processId=$ports[$port];$script=Join-Path $PSScriptRoot $b.Script
    if($processId){$kind=if(Get-Owned $b $processId){'owned'}else{'external/conflict'};Write-Output "[keep] $($b.Name): $port $kind pid $processId";continue}
    if(!(Test-Path -LiteralPath $script) -or $probes[$b.Name]){$fail++;Write-Output "[blocked] $($b.Name): check $($b.Script) / modules [$($b.Mods -join ', ')]. $($probes[$b.Name])";continue}
    if($Check){Write-Output "[ready] $($b.Name): port $port free";continue}
    if((Get-Listeners)[$port]){Write-Output "[keep] $($b.Name): port claimed before start";continue}
    $null=New-Item -ItemType Directory -Path $receipts -Force
    $handshake=Join-Path $receipts ([Guid]::NewGuid().ToString('N')+'.pid')
    $helper=Join-Path $PSScriptRoot '_workbench_process.py'
    $proc=Start-Process -FilePath $best -ArgumentList @('-X','utf8',('"'+$helper+'"'),('"'+$handshake+'"'),('"'+$script+'"'),'--port',"$port") -WorkingDirectory $Root -WindowStyle Hidden -PassThru
    $ready=$false;$serverId=0
    for($i=0;$i -lt 20;$i++){
        if(!$serverId -and (Test-Path -LiteralPath $handshake)){$serverId=[int](Get-Content -Raw -LiteralPath $handshake)}
        if($serverId -and (Get-Listeners)[$port] -eq $serverId){$ready=$true;break}
        if($proc.HasExited){break}
        Start-Sleep -Milliseconds 300
    }
    if(Test-Path -LiteralPath $handshake){Remove-Item -LiteralPath $handshake}
    if($ready){
        $serverProcess=Get-Process -Id $serverId
        $record=@{id=$serverId;started=$serverProcess.StartTime.ToUniversalTime().Ticks.ToString();script=$b.Script}
        $record|ConvertTo-Json|Set-Content -Encoding UTF8 -LiteralPath (Join-Path $receipts "$port.json")
        Write-Output "[up] $($b.Name) http://127.0.0.1:$port/ (pid $serverId)"
    }else{$fail++;Write-Output "[pending/down] $($b.Name) port $port; inspect before retrying"}
}
if($fail){exit 2}
