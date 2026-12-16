$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (!(Test-Path "$root\.venv\Scripts\python.exe")) { throw '未找到 .venv。请先运行 .\scripts\setup.ps1。' }
Set-Location $root
& "$root\.venv\Scripts\python.exe" run.py