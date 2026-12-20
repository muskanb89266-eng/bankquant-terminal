<#
.SYNOPSIS
  One-command Windows launcher for BankQuant Terminal (Backend FastAPI + Frontend Vite).
#>
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$nodeDir = "C:\Users\Muskan\.local\tools\node-v22.14.0-win-x64"
if (Test-Path $nodeDir) {
    $env:PATH = "$nodeDir;" + $env:PATH
}

Write-Host "Starting BankQuant Terminal Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath "$root\backend\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory "$root\backend" `
    -PassThru

Start-Sleep -Seconds 2
Write-Host "Starting BankQuant Terminal Frontend on http://localhost:5173 ..." -ForegroundColor Green
Set-Location "$root\frontend"
try {
    npm.cmd run dev
} finally {
    if ($backendProc -and !$backendProc.HasExited) {
        Stop-Process -Id $backendProc.Id -Force
    }
}
