param([string]$PythonExe = "D:\python 3.13\python.exe")
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (!(Test-Path $PythonExe)) { throw "Python not found: $PythonExe" }
& $PythonExe -c "import sys; assert (3,11) <= sys.version_info[:2] < (3,15); print(sys.executable)"
if (!(Test-Path .venv\Scripts\python.exe)) { & $PythonExe -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -e '.[dev]'
if (!(Test-Path .env)) { Copy-Item .env.example .env }
Write-Host 'Setup complete. Run .\scripts\run.ps1'
