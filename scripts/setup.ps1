param([string]$PythonExe = "D:\python 3.13\python.exe")
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (!(Test-Path $PythonExe)) { $PythonExe = "python" }
& $PythonExe -m venv "$root\.venv"
& "$root\.venv\Scripts\python.exe" -m ensurepip --upgrade
& "$root\.venv\Scripts\python.exe" -m pip install --upgrade pip
& "$root\.venv\Scripts\python.exe" -m pip install -e "$root[dev]"
if (!(Test-Path "$root\.env")) { Copy-Item "$root\.env.example" "$root\.env" }
Write-Host "PAW Desktop 环境已安装。可运行 scripts\create-desktop-shortcut.ps1 创建快捷方式。"
