<#
.SYNOPSIS
  Run the kit's tests on Windows. They use the Python standard library only,
  call no network, and need no Paradime account. Git Bash must be on PATH,
  because the hook tests run the hooks the way a host does.

.EXAMPLE
  .\tests\run-tests.ps1
  .\tests\run-tests.ps1 -Verbose
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$Python = $null
$Prefix = @()
foreach ($candidate in @(@("python3", @()), @("python", @()), @("py", @("-3")))) {
  if (Get-Command $candidate[0] -ErrorAction SilentlyContinue) {
    & $candidate[0] @($candidate[1]) -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
    if ($LASTEXITCODE -eq 0) { $Python = $candidate[0]; $Prefix = $candidate[1]; break }
  }
}
if (-not $Python) { Write-Error "Python 3.11 or later is required to run the tests."; exit 127 }

$UnittestArgs = @("-m", "unittest", "discover", "-s", ".", "-p", "test_*.py")
if ($VerbosePreference -ne "SilentlyContinue") { $UnittestArgs += "-v" }

& $Python @Prefix @UnittestArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if (Get-Command node -ErrorAction SilentlyContinue) {
  & node --check ..\bin\install.mjs
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
Write-Host "All checks passed."
