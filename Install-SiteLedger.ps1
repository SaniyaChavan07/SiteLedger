#Requires -RunAsAdministrator
<#
.SYNOPSIS
    One-time installer for SiteLedger on a local Windows machine.
    Run once from an elevated PowerShell prompt after cloning the repository.

.DESCRIPTION
    1. Verifies prerequisites (Python, Node.js).
    2. Creates Python virtual environment and installs backend dependencies.
    3. Runs Alembic database migrations.
    4. Builds the React frontend (npm run build).
    5. Registers two Windows Services via NSSM:
         SiteLedger-Backend  -> uvicorn on port 8000
         SiteLedger-Frontend -> SPA file server on port 5173
    6. Starts both services and opens the browser.

.NOTES
    Prerequisites (install BEFORE running this script):
      - Python 3.12   https://www.python.org/downloads/
      - Node.js 20    https://nodejs.org/
      - PostgreSQL 16 https://www.postgresql.org/download/windows/
      - Git           https://git-scm.com/download/win

    backend\.env must exist and contain APP_ENV=production before running.
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# ── Paths ─────────────────────────────────────────────────────────────────────
$Root        = $PSScriptRoot
$Backend     = Join-Path $Root 'backend'
$Frontend    = Join-Path $Root 'frontend'
$Dist        = Join-Path $Frontend 'dist'
$Venv        = Join-Path $Backend '.venv'
$Python      = Join-Path $Venv 'Scripts\python.exe'
$Uvicorn     = Join-Path $Venv 'Scripts\uvicorn.exe'
$NssmDir     = Join-Path $Root 'tools\nssm'
$NssmExe     = Join-Path $NssmDir 'nssm.exe'
$ServeScript = Join-Path $Root 'tools\serve_frontend.py'
$LogDir      = Join-Path $Root 'logs'

# ── Helpers ───────────────────────────────────────────────────────────────────
function Write-Step([string]$msg) {
    Write-Host "`n==> $msg" -ForegroundColor Cyan
}

function Assert-Command([string]$cmd, [string]$hint) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        throw "Required command not found: '$cmd'. $hint"
    }
}

# ── 0. Preflight checks ───────────────────────────────────────────────────────
Write-Step "Checking prerequisites"
Assert-Command python "Install Python 3.12 from https://www.python.org/downloads/"
Assert-Command npm    "Install Node.js 20 from https://nodejs.org/"

Write-Host "  Python : $(python --version 2>&1)"
Write-Host "  Node   : $(node --version 2>&1)"

if (-not (Test-Path (Join-Path $Backend '.env'))) {
    throw "backend\.env not found. Copy backend\.env.example to backend\.env and fill in the values."
}

$envContent = Get-Content (Join-Path $Backend '.env') -Raw
if ($envContent -notmatch 'APP_ENV\s*=\s*production') {
    throw "backend\.env must contain APP_ENV=production."
}

New-Item -ItemType Directory -Force -Path $LogDir  | Out-Null
New-Item -ItemType Directory -Force -Path $NssmDir | Out-Null

# ── 1. Download NSSM if not present ──────────────────────────────────────────
if (-not (Test-Path $NssmExe)) {
    Write-Step "Downloading NSSM (service manager)"
    $zip = Join-Path $env:TEMP 'nssm.zip'
    Invoke-WebRequest -Uri 'https://nssm.cc/release/nssm-2.24.zip' `
                      -OutFile $zip -UseBasicParsing
    Expand-Archive -Path $zip -DestinationPath $env:TEMP -Force
    $src = Get-ChildItem "$env:TEMP\nssm-2.24" -Recurse -Filter 'nssm.exe' |
           Where-Object { $_.DirectoryName -match 'win64' } |
           Select-Object -First 1
    Copy-Item $src.FullName $NssmExe
    Write-Host "  NSSM saved to $NssmExe"
}

# ── 2. Python virtual environment + dependencies ──────────────────────────────
Write-Step "Creating Python virtual environment"
if (-not (Test-Path $Python)) {
    python -m venv $Venv
    Write-Host "  Virtual environment created at $Venv"
} else {
    Write-Host "  Virtual environment already exists."
}

Write-Step "Installing Python dependencies"
& $Python -m pip install --upgrade pip --quiet
& $Python -m pip install -r (Join-Path $Backend 'requirements.txt') --quiet
Write-Host "  Python packages installed."

# ── 3. Database migrations ────────────────────────────────────────────────────
Write-Step "Running Alembic database migrations"
Push-Location $Backend
try {
    & $Python -m alembic upgrade head
    Write-Host "  Migrations applied."
} finally {
    Pop-Location
}

# ── 4. Build React frontend ───────────────────────────────────────────────────
Write-Step "Installing frontend npm packages"
Push-Location $Frontend
try {
    npm ci --silent
    Write-Step "Building React frontend"
    npm run build
} finally {
    Pop-Location
}

if (-not (Test-Path $Dist)) {
    throw "Frontend build failed — dist/ folder not found at $Dist"
}
Write-Host "  Frontend built at $Dist"

# ── 5. Register Windows Services via NSSM ─────────────────────────────────────
function Register-NssmService {
    param(
        [string]$Name,
        [string]$Exe,
        [string]$Args,
        [string]$WorkDir,
        [string]$StdOut,
        [string]$StdErr,
        [string]$DisplayName,
        [string]$Description
    )
    $existing = Get-Service -Name $Name -ErrorAction SilentlyContinue
    if ($existing) {
        Write-Host "  Removing existing service: $Name"
        & $NssmExe stop $Name confirm 2>$null
        Start-Sleep -Seconds 2
        & $NssmExe remove $Name confirm
    }
    & $NssmExe install     $Name $Exe
    & $NssmExe set $Name AppParameters  $Args
    & $NssmExe set $Name AppDirectory   $WorkDir
    & $NssmExe set $Name AppStdout      $StdOut
    & $NssmExe set $Name AppStderr      $StdErr
    & $NssmExe set $Name AppRotateFiles 1
    & $NssmExe set $Name AppRotateBytes 5242880
    & $NssmExe set $Name Start          SERVICE_AUTO_START
    & $NssmExe set $Name ObjectName     LocalSystem
    & $NssmExe set $Name DisplayName    $DisplayName
    & $NssmExe set $Name Description    $Description
    Write-Host "  Registered: $Name"
}

Write-Step "Registering SiteLedger-Backend service"
Register-NssmService `
    -Name        'SiteLedger-Backend' `
    -Exe         $Uvicorn `
    -Args        'app.main:app --host 127.0.0.1 --port 8000 --workers 1' `
    -WorkDir     $Backend `
    -StdOut      (Join-Path $LogDir 'backend-stdout.log') `
    -StdErr      (Join-Path $LogDir 'backend-stderr.log') `
    -DisplayName 'SiteLedger Backend' `
    -Description 'Shree Jay Ganesh Enterprises — FastAPI backend on port 8000'

Write-Step "Registering SiteLedger-Frontend service"
Register-NssmService `
    -Name        'SiteLedger-Frontend' `
    -Exe         $Python `
    -Args        "`"$ServeScript`" `"$Dist`"" `
    -WorkDir     $Dist `
    -StdOut      (Join-Path $LogDir 'frontend-stdout.log') `
    -StdErr      (Join-Path $LogDir 'frontend-stderr.log') `
    -DisplayName 'SiteLedger Frontend' `
    -Description 'Shree Jay Ganesh Enterprises — React SPA file server on port 5173'

# ── 6. Start services ─────────────────────────────────────────────────────────
Write-Step "Starting services"
Start-Service 'SiteLedger-Backend'
Start-Sleep -Seconds 4
Start-Service 'SiteLedger-Frontend'
Start-Sleep -Seconds 2

Get-Service 'SiteLedger-Backend', 'SiteLedger-Frontend' |
    Format-Table Name, Status, StartType -AutoSize

Write-Host ""
Write-Host "Installation complete." -ForegroundColor Green
Write-Host "  Backend  -> http://localhost:8000"
Write-Host "  Frontend -> http://localhost:5173"
Write-Host "  Logs     -> $LogDir"
Write-Host ""
Write-Host "Opening browser..." -ForegroundColor Yellow
Start-Sleep -Seconds 2
Start-Process "http://localhost:5173"
