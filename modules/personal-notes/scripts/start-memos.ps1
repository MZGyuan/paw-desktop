$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$exe = Join-Path $root 'engine\memos-26.11.3\bin\memos.exe'
$data = Join-Path $root 'data\memos'
$pidFile = Join-Path $data 'memos.pid'
if (!(Test-Path -LiteralPath $exe)) { throw "Verified Memos executable was not found: $exe" }
New-Item -ItemType Directory -Force -Path $data | Out-Null
if (Get-NetTCPConnection -State Listen -LocalPort 5230 -ErrorAction SilentlyContinue) { throw 'Port 5230 is already in use. Refusing to connect to an unknown instance.' }
$arguments = "--addr 127.0.0.1 --port 5230 --data `"$data`" --driver sqlite --instance-url http://127.0.0.1:5230 --log-level info"
$process = Start-Process -FilePath $exe -ArgumentList $arguments -PassThru -WindowStyle Normal
$process.Id | Set-Content -LiteralPath $pidFile -Encoding ascii
Write-Host "Memos started (PID $($process.Id)): http://127.0.0.1:5230"
Write-Host 'Create the first admin account in the browser. This script never reads or stores passwords.'