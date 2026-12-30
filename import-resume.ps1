param([Parameter(Mandatory=$true)][string]$Tex,[Parameter(Mandatory=$true)][string]$Pdf)
$ErrorActionPreference='Stop'
$a=(Resolve-Path -LiteralPath $Tex).Path
$b=(Resolve-Path -LiteralPath $Pdf).Path
Set-Location -LiteralPath $PSScriptRoot
& .venv\Scripts\python.exe -m pilot import $a $b
exit $LASTEXITCODE
