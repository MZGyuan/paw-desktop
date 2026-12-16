param([string]$PythonExe = "python")

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

function Install-ModuleEnvironment {
    param([Parameter(Mandatory = $true)][string]$ModulePath)
    $moduleRoot = Join-Path $root $ModulePath
    $python = Join-Path $moduleRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        $creator = if (Test-Path -LiteralPath $PythonExe) { (Get-Item -LiteralPath $PythonExe).FullName } else { $PythonExe }
        & $creator -m venv (Join-Path $moduleRoot '.venv')
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $python)) {
            throw "Failed to create module environment: $python"
        }
    }
    & $python -m pip install --upgrade pip
    & $python -m pip install -e "${moduleRoot}[dev]"
}

Install-ModuleEnvironment 'apps\desktop'
Install-ModuleEnvironment 'modules\research'
Install-ModuleEnvironment 'modules\personal-notes'
Install-ModuleEnvironment 'modules\personal-knowledge'

foreach ($example in @('apps\desktop\.env.example', 'modules\research\.env.example', 'modules\personal-notes\.env.example')) {
    $source = Join-Path $root $example
    $target = $source -replace '\.env\.example$', '.env'
    if (-not (Test-Path -LiteralPath $target)) {
        Copy-Item -LiteralPath $source -Destination $target
    }
}

Write-Host 'PAW 0.1.0 module environments are ready. Configure local-only .env files before starting services.'