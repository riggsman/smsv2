$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$backendDir = Join-Path $repoRoot "backend"
$frontendDir = Join-Path $repoRoot "frontend"
$venvActivate = Join-Path $backendDir "env\Scripts\Activate.ps1"

if (-not (Test-Path -LiteralPath $venvActivate)) {
    throw "Python virtual environment not found at $venvActivate"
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
            Write-Host "Stopped PID $ownerId ($($process.ProcessName)) listening on $($Ports -join ', ')"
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
            Write-Host "$Name is listening on port $Port"
            return
        }
        Start-Sleep -Seconds 1
    }

    throw "$Name did not start on port $Port within $TimeoutSeconds seconds"
}

Stop-PortListeners -Ports @(8000, 3000)

$backendCommand = "Set-Location '$backendDir'; . '$venvActivate'; uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
$frontendCommand = "Set-Location '$frontendDir'; npm run dev"

$backendProcess = Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-NoExit", "-Command", $backendCommand) -WorkingDirectory $backendDir -PassThru
$frontendProcess = Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-NoExit", "-Command", $frontendCommand) -WorkingDirectory $frontendDir -PassThru

Write-Host "Started backend launcher PID $($backendProcess.Id)"
Write-Host "Started frontend launcher PID $($frontendProcess.Id)"

Wait-ForPort -Port 8000 -Name "Backend"
Wait-ForPort -Port 3000 -Name "Frontend"

Write-Host "Backend: http://localhost:8000"
Write-Host "Frontend: http://localhost:3000"
