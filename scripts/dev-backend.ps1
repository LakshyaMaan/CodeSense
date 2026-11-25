# CodeSense Backend Development Server Launcher
$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
$backendDir = Join-Path $projectRoot "backend"

Write-Host ">>> Starting CodeSense Backend Server (127.0.0.1:8000)..." -ForegroundColor Cyan
Set-Location $backendDir

if (!(Test-Path ".venv\Scripts\uvicorn.exe")) {
    Write-Error "Virtual environment not detected at backend\.venv. Run 'python -m venv .venv' and install requirements first."
    exit 1
}

& ".venv\Scripts\uvicorn.exe" app.main:app --host 127.0.0.1 --port 8000 --reload
