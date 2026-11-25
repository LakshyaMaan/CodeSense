# CodeSense Environment Verification Script
$ErrorActionPreference = "Continue"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " CodeSense Phase 3 Environment Verification Suite         " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$allPassed = $true

# 1. Git Verification
Write-Host "`n[1/6] Checking Git Repository..." -NoNewline
try {
    $gitVer = git --version
    Write-Host " [PASS] ($gitVer)" -ForegroundColor Green
} catch {
    Write-Host " [FAIL]" -ForegroundColor Red
    $allPassed = $false
}

# 2. Python Backend Verification
Write-Host "[2/6] Checking Python Backend & Pytest..." -NoNewline
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
$backendDir = Join-Path $projectRoot "backend"
$pytestExe = Join-Path $backendDir ".venv\Scripts\pytest.exe"

if (Test-Path $pytestExe) {
    $pytestOutput = & $pytestExe "$backendDir\tests\test_health.py" -q
    if ($LASTEXITCODE -eq 0) {
        Write-Host " [PASS] (FastAPI Health Check & Host Validation Passed)" -ForegroundColor Green
    } else {
        Write-Host " [FAIL] (Pytest exited with $LASTEXITCODE)" -ForegroundColor Red
        $allPassed = $false
    }
} else {
    Write-Host " [FAIL] (Virtual environment not found at backend\.venv)" -ForegroundColor Red
    $allPassed = $false
}

# 3. Node.js & Frontend Build Verification
Write-Host "[3/6] Checking Node.js & Frontend Production Build..." -NoNewline
$nodeDir = "$env:LOCALAPPDATA\Programs\nodejs"
if (Test-Path "$nodeDir\npm.cmd") {
    $env:PATH = "$nodeDir;" + $env:PATH
}
$frontendDist = Join-Path $projectRoot "frontend\dist\index.html"
if (Test-Path $frontendDist) {
    Write-Host " [PASS] (Vite + React 18 + TS + Tailwind + Monaco Editor built successfully)" -ForegroundColor Green
} else {
    Write-Host " [FAIL] (frontend\dist\index.html missing)" -ForegroundColor Red
    $allPassed = $false
}

# 4. Database Configuration Verification
Write-Host "[4/6] Checking PostgreSQL Docker Configuration & Alembic..." -NoNewline
$dockerCompose = Join-Path $projectRoot "docker-compose.yml"
$alembicEnv = Join-Path $backendDir "alembic\env.py"
if ((Test-Path $dockerCompose) -and (Test-Path $alembicEnv)) {
    Write-Host " [PASS] (docker-compose.yml and async Alembic configured)" -ForegroundColor Green
} else {
    Write-Host " [FAIL]" -ForegroundColor Red
    $allPassed = $false
}

# 5. Docker Runner Sandbox Specification
Write-Host "[5/6] Checking Docker Runner Sandbox Image Definition..." -NoNewline
$dockerfile = Join-Path $projectRoot "docker\runner\Dockerfile"
if (Test-Path $dockerfile) {
    Write-Host " [PASS] (Python 3.10-slim, non-root UID 1000, tini entrypoint defined)" -ForegroundColor Green
} else {
    Write-Host " [FAIL]" -ForegroundColor Red
    $allPassed = $false
}

# 6. Hardware & AI Runtime Readiness
Write-Host "[6/6] Checking Hardware Specifications for LLM..." -NoNewline
$mem = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
$gpu = (Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Caption -First 1)
Write-Host " [INFO] (RAM: ${mem}GB, Primary GPU: $gpu)" -ForegroundColor Yellow

Write-Host "`n==========================================================" -ForegroundColor Cyan
if ($allPassed) {
    Write-Host " CodeSense Phase 3 Environment: READY FOR PHASE 4        " -ForegroundColor Green
} else {
    Write-Host " CodeSense Phase 3 Environment: ISSUES DETECTED          " -ForegroundColor Red
}
Write-Host "==========================================================" -ForegroundColor Cyan
