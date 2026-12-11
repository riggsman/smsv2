$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$backendDir = Join-Path $repoRoot "backend"
$frontendDir = Join-Path $repoRoot "frontend"
$venvPython = Join-Path $backendDir "env\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw "Python virtual environment not found at $venvPython"
}

function Stop-PortListeners {
    param([int[]]$Ports)

    $connections = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
        Where-Object { $_.LocalPort -in $Ports }

    $ownerIds = @($connections | Select-Object -ExpandProperty OwningProcess -Unique)

    foreach ($ownerId in $ownerIds) {
        if ($ownerId -eq $PID) {
            continue
        }

        $process = Get-Process -Id $ownerId -ErrorAction SilentlyContinue
        if ($process) {
            Stop-Process -Id $ownerId -Force
        }
    }
}

function Wait-ForPort {
    param(
        [int]$Port,
        [string]$Name,
        [int]$TimeoutSeconds = 60
    )

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)

    while ((Get-Date) -lt $deadline) {
        $listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        if ($listener) {
            return
        }
        Start-Sleep -Seconds 1
    }

    throw "$Name did not start on port $Port within $TimeoutSeconds seconds"
}

$backendLogDir = Join-Path $backendDir "logs"
$frontendLogDir = Join-Path $frontendDir "logs"
New-Item -ItemType Directory -Force -Path $backendLogDir | Out-Null
New-Item -ItemType Directory -Force -Path $frontendLogDir | Out-Null

Stop-PortListeners -Ports @(8000, 3000)

$env:NODE_ENV = "production"
$backendCommand = "& '$venvPython' -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
$frontendCommand = "Set-Location '$frontendDir'; `$env:NODE_ENV='production'; npm run start -- --hostname 127.0.0.1 --port 3000"

$backendProcess = Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-NoExit", "-Command", $backendCommand) -WorkingDirectory $backendDir -RedirectStandardOutput (Join-Path $backendLogDir "backend.out.log") -RedirectStandardError (Join-Path $backendLogDir "backend.err.log") -PassThru
$frontendProcess = Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-NoExit", "-Command", $frontendCommand) -WorkingDirectory $frontendDir -RedirectStandardOutput (Join-Path $frontendLogDir "frontend.out.log") -RedirectStandardError (Join-Path $frontendLogDir "frontend.err.log") -PassThru

Wait-ForPort -Port 8000 -Name "Backend"
Wait-ForPort -Port 3000 -Name "Frontend"

Write-Host "Backend PID: $($backendProcess.Id)"
Write-Host "Frontend PID: $($frontendProcess.Id)"
Write-Host "Backend: http://127.0.0.1:8000"
Write-Host "Frontend: http://127.0.0.1:3000"
