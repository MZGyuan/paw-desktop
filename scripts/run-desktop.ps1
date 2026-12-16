$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$desktop = Join-Path $root 'apps\desktop'
$python = Join-Path $desktop '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Missing Desktop environment. Run scripts\setup.ps1 first.' }
& $python (Join-Path $desktop 'run.py')