param([switch]$Render)
$ErrorActionPreference = 'Stop'
$coverageRoot = Split-Path $PSScriptRoot -Parent
$coveragePython = Join-Path $coverageRoot '.venv/Scripts/python.exe'
Push-Location -LiteralPath $coverageRoot
try {
    if (!(Test-Path -LiteralPath $coveragePython)) { throw 'Missing project .venv Python; follow the existing development setup.' }
    & $coveragePython -B tools/doc_archive/archive.py check-location --summary
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $coveragePython -B tools/doc_archive/task_documents.py check
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $coveragePython -m pytest tests/test_feature_coverage.py -q --basetemp=.pytest-tmp/coverage-gate
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $coverageArguments = @('scripts/feature_coverage.py')
    if ($Render) { $coverageArguments += '--render' }
    & $coveragePython @coverageArguments
    exit $LASTEXITCODE
} finally { Pop-Location }
