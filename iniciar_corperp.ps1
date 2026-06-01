$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $ProjectRoot "backend"
$PythonExe = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $PythonExe)) {
    Write-Host "No existe el entorno virtual. Ejecuta la instalacion de dependencias primero." -ForegroundColor Red
    exit 1
}

Set-Location $BackendDir
$env:CORPERP_DEBUG = "0"
$env:CORPERP_PORT = "5000"
Write-Host "Sistema de Stock CorpERP iniciando en http://127.0.0.1:5000" -ForegroundColor Green
& $PythonExe app.py
