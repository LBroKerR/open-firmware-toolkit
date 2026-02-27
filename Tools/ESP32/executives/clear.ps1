param(
  [Parameter(Mandatory=$true)][string]$ProjectRoot,
  [string]$PortOverride
)

$ErrorActionPreference = "Stop"
Set-Location $ProjectRoot

Write-Host "==== CLEAR ALL STARTED ===="

if (Test-Path "build") { Remove-Item -Recurse -Force "build"; Write-Host "build deleted" }
if (Test-Path "sdkconfig") { Remove-Item -Force "sdkconfig"; Write-Host "sdkconfig deleted" }
if (Test-Path "sdkconfig.defaults.auto") { Remove-Item -Force "sdkconfig.defaults.auto"; Write-Host "sdkconfig.defaults.auto deleted" }

Write-Host "==== CLEAR ALL DONE ===="