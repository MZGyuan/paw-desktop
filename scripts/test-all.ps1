$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$modules = @('apps\desktop', 'modules\research', 'modules\personal-notes', 'modules\personal-knowledge')
foreach ($modulePath in $modules) {
    $moduleRoot = Join-Path $root $modulePath
    $python = Join-Path $moduleRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python)) { throw "Missing environment: $python. Run scripts\setup.ps1 first." }
    Write-Host "=== Testing $modulePath ==="
    Push-Location $moduleRoot
    try { & $python -m pytest -q -ra } finally { Pop-Location }
}