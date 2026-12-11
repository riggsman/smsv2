$ErrorActionPreference = "Stop"

$health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health"
if ($health.status -ne "healthy") {
    throw "Backend health check failed: $($health | ConvertTo-Json -Compress)"
}

$ready = Invoke-RestMethod -Uri "http://127.0.0.1:8000/ready"
if ($ready.status -ne "ready") {
    throw "Backend readiness check failed: $($ready | ConvertTo-Json -Compress)"
}

$frontend = Invoke-WebRequest -Uri "http://127.0.0.1:3000" -UseBasicParsing
if ($frontend.StatusCode -ne 200) {
    throw "Frontend check failed with status $($frontend.StatusCode)"
}

Write-Host "Production smoke checks passed."
