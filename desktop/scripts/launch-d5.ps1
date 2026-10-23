param(
    [ValidateSet('researcher','admin','readonly','sales')][string]$Role='researcher',
    [switch]$Dev,
    [string]$WorkspaceId
)
$ErrorActionPreference='Stop'
$desktopRoot=Split-Path $PSScriptRoot -Parent
$repoRoot=(Resolve-Path -LiteralPath (Split-Path $desktopRoot -Parent)).Path
$env:VERDANTROCK_DEV_ROOT=$repoRoot
$env:VERDANTROCK_DEV_ROLE=$Role
# Host-selected isolated role. Renderer cannot select a role, path or executable.
# Start at the workspace manager, including when the previous session expired.
Remove-Item Env:VERDANTROCK_D13_CONFIG -ErrorAction SilentlyContinue
if ($Dev) {
    if ($WorkspaceId -notmatch '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$') {
        throw 'D5_DEV_WORKSPACE_REQUIRED: select an existing workspace in launch-d5 first, then supply its UUID with -Dev -WorkspaceId.'
    }
    $python=Join-Path $repoRoot '.venv\Scripts\python.exe'
    $manager=Join-Path $repoRoot 'scripts\d4_workspaces.py'
    $receipt=& $python -I -X utf8 $manager start --id $WorkspaceId --role $Role --operation-id ([guid]::NewGuid().ToString())
    if ($LASTEXITCODE -ne 0) { throw 'D5_DEV_START_FAILED: query the workspace manager; do not retry unknown writes.' }
    $state=($receipt | ConvertFrom-Json)
    $expected=Join-Path $repoRoot "data\test_tmp\d1_3_$WorkspaceId\desktop-connection.json"
    if (!$state.ok -or $state.data.configPath -ne $expected) { throw 'D5_DEV_CONFIG_INVALID' }
    $env:VERDANTROCK_D13_CONFIG=$expected
    & (Join-Path $PSScriptRoot 'windows.ps1') dev
    exit $LASTEXITCODE
}
$exe=Join-Path $desktopRoot 'artifacts\windows\verdantrock-desktop-dev.exe'
if (!(Test-Path -LiteralPath $exe)) {
    $exe=Join-Path $desktopRoot 'artifacts\windows\verdantrock-desktop-d5.exe'
}
if (!(Test-Path -LiteralPath $exe)) { throw 'D5_BUILD_MISSING: build the local debug version first.' }
Start-Process -FilePath $exe -WorkingDirectory $desktopRoot -WindowStyle Normal
