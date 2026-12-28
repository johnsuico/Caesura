# One-command demo reset (Windows): wipe volumes, rebuild, migrate, seed.
$ErrorActionPreference = "Stop"
Set-Location -Path (Join-Path $PSScriptRoot "..")

Write-Host "Tearing down containers and volumes..."
docker compose down -v

Write-Host "Building and starting stack..."
docker compose up -d --build

Write-Host "Waiting for backend health..."
$ready = $false
for ($i = 0; $i -lt 60; $i++) {
    try {
        Invoke-RestMethod -Uri "http://localhost:8000/api/health/" -TimeoutSec 2 | Out-Null
        $ready = $true
        break
    } catch { Start-Sleep -Seconds 2 }
}
if (-not $ready) { Write-Error "Backend did not become healthy in time." }

Write-Host "Seeding demo data..."
docker compose exec -T backend python manage.py seed_demo --reset

Write-Host "Done. Frontend: http://localhost:4200  Backend: http://localhost:8000/api/"
