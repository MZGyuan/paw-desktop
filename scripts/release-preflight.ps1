$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
& (Join-Path $PSScriptRoot 'test-all.ps1')
& (Join-Path $root 'modules\personal-knowledge\scripts\release-preflight.ps1')
Write-Host 'PAW_0_1_0_PREFLIGHT_PASS'