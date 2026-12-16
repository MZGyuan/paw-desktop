$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$pidFile = Join-Path $root 'data\memos\memos.pid'
if (!(Test-Path -LiteralPath $pidFile)) { throw 'No project-managed Memos PID file exists. Refusing to terminate an unknown process.' }
$id = [int](Get-Content -LiteralPath $pidFile -Raw)
$process = Get-Process -Id $id -ErrorAction SilentlyContinue
if ($null -eq $process) { Remove-Item -LiteralPath $pidFile -Force; Write-Host 'Memos was already stopped; stale PID file removed.'; exit 0 }
if ($process.ProcessName -ne 'memos') { throw "PID $id does not belong to memos. Refusing to terminate it." }
Stop-Process -Id $id
Remove-Item -LiteralPath $pidFile -Force
Write-Host 'Memos stopped.'