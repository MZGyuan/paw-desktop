param(
    [string]$Host = '127.0.0.1',
    [int]$Port = 7864
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$env:PKS_HOST = $Host
$env:PKS_PORT = $Port
& (Join-Path $root '.venv\Scripts\python.exe') (Join-Path $root 'run.py')