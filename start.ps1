param([switch]$NoOpen)
$ErrorActionPreference="Stop"
Set-Location -LiteralPath $PSScriptRoot
if (!(Test-Path .venv\Scripts\python.exe)) { throw "Run setup.ps1 first." }
if ($NoOpen) { & .venv\Scripts\python.exe -m pilot serve --no-open } else { & .venv\Scripts\python.exe -m pilot serve }
exit $LASTEXITCODE
