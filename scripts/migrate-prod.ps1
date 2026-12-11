$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$backendDir = Join-Path $repoRoot "backend"
$venvPython = Join-Path $backendDir "env\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw "Python virtual environment not found at $venvPython"
}

Push-Location $backendDir
try {
    $env:PYTHONPATH = "."
    & $venvPython -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) {
        throw "Alembic migration failed with exit code $LASTEXITCODE"
    }
} finally {
    Pop-Location
}
