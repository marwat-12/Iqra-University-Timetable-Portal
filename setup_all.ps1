# One-Time Windows PowerShell Setup Script for Iqra University Timetable Portal v18
$ErrorActionPreference = "Stop"

Write-Host "=== [1/2] Installing Python FastAPI + AI Backend Dependencies ===" -ForegroundColor Cyan
Set-Location "$PSScriptRoot\backend"
if (-not (Test-Path ".venv")) {
    python -m venv .venv
}
& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip
& ".\.venv\Scripts\pip.exe" install -r requirements.txt
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
}

Write-Host "`n=== [2/2] Installing Next.js + Tailwind + FullCalendar Frontend Dependencies ===" -ForegroundColor Cyan
Set-Location "$PSScriptRoot\frontend"
if (-not (Test-Path ".env.local")) {
    Copy-Item ".env.local.example" ".env.local"
}
npm install

Set-Location "$PSScriptRoot"
Write-Host "`nSetup Complete! Open TWO PowerShell windows and run:" -ForegroundColor Green
Write-Host "  Window 1: .\start_backend.ps1" -ForegroundColor Yellow
Write-Host "  Window 2: .\start_frontend.ps1" -ForegroundColor Yellow
