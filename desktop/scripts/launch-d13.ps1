param([ValidateSet('researcher','admin','readonly','sales')][string]$Role='researcher', [string]$StopDirectory='', [switch]$ReviewWrites, [switch]$ExportWrites)
$ErrorActionPreference='Stop'
$repoRoot=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$python=Join-Path $repoRoot '.venv\Scripts\python.exe'
$script=Join-Path $repoRoot 'scripts\d1_3_desktop.py'
if($ExportWrites){$ReviewWrites=$true}
$developmentStage=if($ExportWrites){'D1.4-B'}elseif($ReviewWrites){'D1.4-A'}else{'D1.3'}
if ($StopDirectory) {
    & $python -B $script stop --directory $StopDirectory
    exit $LASTEXITCODE
}
$exe=Join-Path $repoRoot $(if($ExportWrites){'desktop\artifacts\windows\verdantrock-desktop-d14b.exe'}elseif($ReviewWrites){'desktop\artifacts\windows\verdantrock-desktop-d14a.exe'}else{'desktop\artifacts\windows\verdantrock-desktop-d13.exe'})
if (!(Test-Path -LiteralPath $exe)) { throw 'Desktop executable missing; build and copy the validated artifact first.' }
Push-Location -LiteralPath $repoRoot
try {
    $prepareArgs=@('-B',$script,'prepare');if($ReviewWrites){$prepareArgs+='--review-writes'}
    if($ExportWrites){$prepareArgs+='--export-writes'}
    $prepared=(& $python @prepareArgs | ConvertFrom-Json)
    if ($LASTEXITCODE -ne 0 -or !$prepared.directory) { throw 'Isolated preparation failed' }
    $directory=$prepared.directory
    $supervisor=Start-Process -FilePath $python -ArgumentList @('-B',('"'+$script+'"'),'serve','--directory',('"'+$directory+'"')) -WorkingDirectory $repoRoot -WindowStyle Hidden -PassThru
    $settings=Get-Content (Join-Path $directory 'settings.json') -Raw | ConvertFrom-Json
    $ready=$false
    for($attempt=0;$attempt -lt 80;$attempt++) {
        if($supervisor.HasExited){throw 'Owned supervisor stopped; inspect the isolated api.log/worker.log.'}
        try {$health=Invoke-RestMethod -Uri ("http://127.0.0.1:"+$settings.port+'/v1/health') -TimeoutSec 1; if($health.data.mode -eq 'development' -and !$health.data.real_network_enabled){$ready=$true;break}} catch {}
        Start-Sleep -Milliseconds 200
    }
    if(!$ready){& $python -B $script stop --directory $directory;throw 'Isolated API readiness timed out'}
    $configDirectory=if($Role -eq 'researcher'){$directory}else{$directory+'_'+$Role}
    $oldConfig=$env:VERDANTROCK_D13_CONFIG
    try {
        $env:VERDANTROCK_D13_CONFIG=Join-Path $configDirectory 'desktop-connection.json'
        Start-Process -FilePath $exe -WorkingDirectory (Split-Path $exe -Parent) -WindowStyle Normal
    } finally { $env:VERDANTROCK_D13_CONFIG=$oldConfig }
    Write-Output "$developmentStage isolated API/Worker directory: $directory"
    Write-Output 'Desktop close does not stop shared services. Stop only this owned environment with:'
    Write-Output ('.\desktop\scripts\launch-d13.ps1 -StopDirectory "'+$directory+'"')
} finally {Pop-Location}
