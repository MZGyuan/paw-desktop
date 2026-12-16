param([string]$PythonExe = 'D:\python 3.13\python.exe')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (!(Test-Path $PythonExe)) { throw "未找到真实 Python 解释器：$PythonExe。请以 -PythonExe 传入 Python 3.11–3.14 的 python.exe；不要使用 Windows Store alias。" }
& $PythonExe -m venv "$root\.venv"
& "$root\.venv\Scripts\python.exe" -m pip install --upgrade pip
& "$root\.venv\Scripts\python.exe" -m pip install -e "$root[dev]"
Write-Host '环境已创建。复制 .env.example 为 .env，填写本地 Memos 地址和令牌后运行 scripts\run.ps1。'