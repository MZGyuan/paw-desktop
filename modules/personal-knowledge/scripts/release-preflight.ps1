param(
    [string]$LogDirectory = (Join-Path ([System.IO.Path]::GetTempPath()) ("pks-release-preflight-" + (Get-Date -Format 'yyyyMMddTHHmmss')))
)

$ErrorActionPreference = 'Stop'
$pksRoot = Split-Path -Parent $PSScriptRoot
$notesRoot = Join-Path (Split-Path -Parent $pksRoot) 'personal-notes'
$pksPython = Join-Path $pksRoot '.venv\Scripts\python.exe'
$notesPython = Join-Path $notesRoot '.venv\Scripts\python.exe'
$e2eScript = Join-Path $pksRoot 'scripts\verify_personal_notes_revocation_e2e.py'

foreach ($path in @($pksPython, $notesPython, $e2eScript)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Required preflight file was not found: $path"
    }
}

New-Item -ItemType Directory -Path $LogDirectory -Force | Out-Null

function Invoke-PreflightStep {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$WorkingDirectory,
        [Parameter(Mandatory = $true)][string]$Python,
        [Parameter(Mandatory = $true)][string[]]$Arguments
    )

    $stdoutPath = Join-Path $LogDirectory "$Name.stdout.log"
    $stderrPath = Join-Path $LogDirectory "$Name.stderr.log"
    $exitPath = Join-Path $LogDirectory "$Name.exit.log"
    $process = Start-Process -FilePath $Python -ArgumentList $Arguments -WorkingDirectory $WorkingDirectory -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -PassThru -Wait
    Set-Content -LiteralPath $exitPath -Value $process.ExitCode -Encoding ascii
    if ($process.ExitCode -ne 0) {
        throw "$Name failed with exit code $($process.ExitCode). stdout=$stdoutPath stderr=$stderrPath"
    }
    return [pscustomobject]@{ Name = $Name; StdoutPath = $stdoutPath; StderrPath = $stderrPath; ExitCode = $process.ExitCode }
}

try {
    $pksTests = Invoke-PreflightStep -Name 'pks-pytest' -WorkingDirectory $pksRoot -Python $pksPython -Arguments @('-m', 'pytest', '-q', '-ra')
    $notesTests = Invoke-PreflightStep -Name 'personal-notes-pytest' -WorkingDirectory $notesRoot -Python $notesPython -Arguments @('-m', 'pytest', '-q', '-ra')
    $e2e = Invoke-PreflightStep -Name 'personal-notes-revocation-e2e' -WorkingDirectory $pksRoot -Python $pksPython -Arguments @('scripts\verify_personal_notes_revocation_e2e.py')

    $e2eOutput = Get-Content -LiteralPath $e2e.StdoutPath -Raw
    foreach ($marker in @('"status": "E2E_PASS"', 'E2E_CLEANUP_ROOT_REMAINS=False')) {
        if ($e2eOutput -notlike "*$marker*") {
            throw "personal-notes-revocation-e2e exited 0 but did not emit required marker: $marker. stdout=$($e2e.StdoutPath)"
        }
    }

    Write-Output "PREFLIGHT_PASS LOG_DIRECTORY=$LogDirectory"
    Write-Output "PKS_TEST_LOG=$($pksTests.StdoutPath)"
    Write-Output "PERSONAL_NOTES_TEST_LOG=$($notesTests.StdoutPath)"
    Write-Output "E2E_LOG=$($e2e.StdoutPath)"
}
catch {
    Write-Error "PREFLIGHT_FAIL LOG_DIRECTORY=$LogDirectory $($_.Exception.Message)"
    exit 1
}