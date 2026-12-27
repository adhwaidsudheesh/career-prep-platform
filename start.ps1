$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $Root "backend"
$FrontendDir = Join-Path $Root "frontend"
$EnvFile = Join-Path $Root ".env"
$EnvExample = Join-Path $Root ".env.example"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$SeedWorkbook = Join-Path $BackendDir "data\jobs_seed.xlsx"

if (-not (Test-Path $EnvFile) -and (Test-Path $EnvExample)) {
    Copy-Item $EnvExample $EnvFile
    Write-Host "[setup] Created .env from .env.example"
}

if (-not (Test-Path $VenvPython)) {
    Write-Host "[error] Backend venv not found at $VenvPython" -ForegroundColor Red
    Write-Host "Run: cd backend; python -m venv .venv; .venv\Scripts\Activate.ps1; pip install -r requirements.txt"
    exit 1
}

if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "[setup] Installing frontend dependencies..."
    Push-Location $FrontendDir
    npm install
    Pop-Location
}

if (Test-Path $SeedWorkbook) {
    Write-Host "[setup] Checking job workbook seed..."
    Push-Location $BackendDir
    & $VenvPython -c "from app.db.database import init_db, SessionLocal; from app.models.db_models import Job; init_db(); db=SessionLocal(); c=db.query(Job).count(); db.close(); exit(0 if c>0 else 2)"
    if ($LASTEXITCODE -eq 2) {
        Write-Host "[setup] Importing data\jobs_seed.xlsx..."
        & $VenvPython scripts\import_jobs.py data\jobs_seed.xlsx
    }
    Pop-Location
}

Write-Host ""
Write-Host "Starting Career Notebook..." -ForegroundColor Cyan
Write-Host "  Frontend: http://127.0.0.1:5173"
Write-Host "  Backend:  http://127.0.0.1:8000"
Write-Host "  API Docs: http://127.0.0.1:8000/docs"
Write-Host "Press Ctrl+C to stop both servers."
Write-Host ""

$BackendProc = $null
$FrontendProc = $null

try {
    $BackendProc = Start-Process -FilePath $VenvPython `
        -ArgumentList "-m", "uvicorn", "app.main:app", "--reload", "--host", "127.0.0.1", "--port", "8000" `
        -WorkingDirectory $BackendDir `
        -NoNewWindow -PassThru

    $FrontendProc = Start-Process -FilePath "npm.cmd" `
        -ArgumentList "run", "dev" `
        -WorkingDirectory $FrontendDir `
        -NoNewWindow -PassThru

    while (-not $BackendProc.HasExited -and -not $FrontendProc.HasExited) {
        Start-Sleep -Milliseconds 500
    }
}
finally {
    Write-Host "`nStopping servers..." -ForegroundColor Yellow
    if ($BackendProc -and -not $BackendProc.HasExited) {
        taskkill /PID $BackendProc.Id /T /F 2>$null | Out-Null
    }
    if ($FrontendProc -and -not $FrontendProc.HasExited) {
        # Kill npm.cmd child tree (vite) cleanly on Windows
        taskkill /PID $FrontendProc.Id /T /F 2>$null | Out-Null
    }
    Write-Host "Stopped."
}
