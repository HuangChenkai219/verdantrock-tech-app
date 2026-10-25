param([switch]$Stop)
$ErrorActionPreference='Stop'
$desktopRoot=Split-Path $PSScriptRoot -Parent
$repoRoot=Split-Path $desktopRoot -Parent
$python=Join-Path $repoRoot '.venv/Scripts/python.exe'
$workspace=Get-Content -LiteralPath (Join-Path $desktopRoot 'evidence/d18/workspace.json') -Raw | ConvertFrom-Json
$exe=Join-Path $desktopRoot 'artifacts/windows/verdantrock-desktop-acra-csv.exe'
if (!$Stop -and !(Test-Path -LiteralPath $exe)) {throw 'CSV_DEVELOPMENT_BUILD_MISSING'}
$operation=if ($Stop) {'stop'} else {'start'}
$receipt=& $python -I -X utf8 (Join-Path $repoRoot 'scripts/d4_workspaces.py') $operation --id $workspace.workspace_id --role admin --operation-id ([guid]::NewGuid().ToString())
if ($LASTEXITCODE -ne 0) {throw 'CSV_OWNED_WORKSPACE_OPERATION_FAILED'}
if ($Stop) {$receipt;exit 0}
$state=$receipt | ConvertFrom-Json
$expected=Join-Path $workspace.directory 'desktop-connection.json'
if (!$state.ok -or !$state.data.running -or $state.data.configPath -ne $expected) {throw 'CSV_WORKSPACE_CONNECTION_INVALID'}
$env:VERDANTROCK_D13_CONFIG=$expected
$env:VERDANTROCK_DEV_ROOT=$repoRoot
$env:VERDANTROCK_DEV_ROLE='admin'
Start-Process -FilePath $exe -WorkingDirectory $desktopRoot -WindowStyle Normal
