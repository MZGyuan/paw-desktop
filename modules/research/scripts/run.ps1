$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (!(Test-Path .venv\Scripts\python.exe)) { throw 'Virtual environment missing. Run .\scripts\setup.ps1.' }
& .\.venv\Scripts\python.exe run.py
