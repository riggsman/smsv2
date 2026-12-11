$ErrorActionPreference = "Stop"

$connections = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
    Where-Object { $_.LocalPort -in @(8000, 3000) }

$ownerIds = @($connections | Select-Object -ExpandProperty OwningProcess -Unique)

foreach ($ownerId in $ownerIds) {
    $process = Get-Process -Id $ownerId -ErrorAction SilentlyContinue
    if ($process) {
        Stop-Process -Id $ownerId -Force
    }
}
