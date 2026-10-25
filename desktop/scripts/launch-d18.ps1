param(
    [ValidateSet('researcher','admin')][string]$Role='researcher',
    [string]$WorkspaceId,
    [switch]$Dev,
    [switch]$Stop
)
$ErrorActionPreference='Stop'
$desktopRoot=Split-Path $PSScriptRoot -Parent
$repoRoot=(Resolve-Path -LiteralPath (Split-Path $desktopRoot -Parent)).Path
$python=Join-Path $repoRoot '.venv\Scripts\python.exe'
$manager=Join-Path $repoRoot 'scripts\d4_workspaces.py'
$defaultEvidence=Join-Path $desktopRoot 'evidence\d18\workspace.json'
$exe=Join-Path $desktopRoot 'artifacts\windows\verdantrock-desktop-d18.exe'
if (!$Dev -and !$Stop -and !(Test-Path -LiteralPath $exe)) { throw 'D18_BUILD_MISSING: build the local development EXE first; no installer is required.' }
if (!$WorkspaceId) {
    if (!(Test-Path -LiteralPath $defaultEvidence)) {
        if ($Stop) { throw 'D18_WORKSPACE_REQUIRED' }
        & $python -I -X utf8 (Join-Path $repoRoot 'scripts\d18_prepare.py') | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'D18_PREPARE_FAILED: inspect the original result; do not repeatedly create workspaces.' }
    }
    $WorkspaceId=(Get-Content -LiteralPath $defaultEvidence -Raw | ConvertFrom-Json).workspace_id
}
if ($WorkspaceId -notmatch '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$') { throw 'D18_INVALID_WORKSPACE' }
$directory=Join-Path $repoRoot "data\test_tmp\d1_3_$WorkspaceId"
$marker=Get-Content -LiteralPath (Join-Path $directory 'd13-manifest.json') -Raw | ConvertFrom-Json
if ($marker.d18_mode -ne 'collection_control_offline' -or $marker.real_network_enabled -ne $false) { throw 'D18_OFFLINE_WORKSPACE_REQUIRED' }
$command=if ($Stop) { 'stop' } else { 'start' }
$receipt=& $python -I -X utf8 $manager $command --id $WorkspaceId --role $Role --operation-id ([guid]::NewGuid().ToString())
if ($LASTEXITCODE -ne 0) { throw 'D18_OWNED_SERVICE_OPERATION_FAILED: inspect the original receipt; do not kill shared processes.' }
if ($Stop) { $receipt; exit 0 }
$state=$receipt | ConvertFrom-Json
$configPath=Join-Path $directory 'desktop-connection.json'
if (!$state.ok -or $state.data.configPath -ne $configPath) { throw 'D18_CONFIG_INVALID' }
$env:VERDANTROCK_DEV_ROOT=$repoRoot
$env:VERDANTROCK_DEV_ROLE=$Role
$env:VERDANTROCK_D13_CONFIG=$configPath
if ($Dev) { & (Join-Path $PSScriptRoot 'windows.ps1') dev; exit $LASTEXITCODE }
# Closing the window leaves the owned backend running. -Stop is explicit and
# uses the existing manager's ownership/nonces and graceful stop receipts.
Start-Process -FilePath $exe -WorkingDirectory $desktopRoot -WindowStyle Normal
