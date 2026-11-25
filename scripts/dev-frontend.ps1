# CodeSense Frontend Development Server Launcher
$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
$frontendDir = Join-Path $projectRoot "frontend"

$nodeDir = "$env:LOCALAPPDATA\Programs\nodejs"
if (Test-Path "$nodeDir\npm.cmd") {
    $env:PATH = "$nodeDir;" + $env:PATH
}

Write-Host ">>> Starting CodeSense Frontend Dev Server (127.0.0.1:5173)..." -ForegroundColor Cyan
Set-Location $frontendDir

npm run dev
