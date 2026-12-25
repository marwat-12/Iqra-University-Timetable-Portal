# Starts FastAPI + Uvicorn Backend on http://127.0.0.1:8000
$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\backend"
$py = if (Test-Path ".\.venv\Scripts\python.exe") { ".\.venv\Scripts\python.exe" } else { "python" }
Write-Host "Starting Iqra University Timetable FastAPI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
