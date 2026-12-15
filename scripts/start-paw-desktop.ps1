$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (!(Test-Path "$root\.venv\Scripts\python.exe")) { throw "未找到 PAW Desktop 环境。请先运行 scripts\setup.ps1。" }
Start-Process -FilePath "$root\.venv\Scripts\python.exe" -ArgumentList '-m','app.desktop' -WorkingDirectory $root
