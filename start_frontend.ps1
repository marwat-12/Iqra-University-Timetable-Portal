# Starts Next.js Frontend on http://localhost:3000
$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\frontend"
Write-Host "Starting Iqra University Timetable Next.js Frontend on http://localhost:3000 ..." -ForegroundColor Cyan
npm run dev
