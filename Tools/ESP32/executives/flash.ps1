param(
  [Parameter(Mandatory=$true)][string]$ProjectRoot,
  [string]$PortOverride
)

$ErrorActionPreference = "Stop"
Set-Location $ProjectRoot

if (-not $env:IDF_PATH) { throw "IDF_PATH nincs beállítva." }

$configPath = Join-Path $ProjectRoot "project.config\flash_config.csv"
if (-not (Test-Path $configPath)) { throw "Nem találom: $configPath" }

$cfg = @{}
Import-Csv $configPath | ForEach-Object { $cfg[$_.key] = $_.value }

$Port = if ($PortOverride -and $PortOverride.Trim().Length -gt 0) { $PortOverride } else { $cfg["port"] }
$FlashBaud = $cfg["flash_baud"]
$BuildDir = $cfg["build_dir"]

if (-not $Port) { throw "Nincs port megadva (config 'port' vagy PortOverride)." }
if (-not $FlashBaud) { $FlashBaud = "921600" }
if (-not $BuildDir) { $BuildDir = "build" }

$flasher = Join-Path $ProjectRoot "$BuildDir\flasher_args.json"
if (-not (Test-Path $flasher)) {
  throw "Nincs build vagy hiányzik a flasher_args.json: $flasher. Futtass Build-et előbb."
}

& "$env:IDF_PATH\export.ps1" | Out-Null
$env:SDKCONFIG_DEFAULTS = "sdkconfig.defaults.auto"

idf.py -B $BuildDir -p $Port -b $FlashBaud flash
Write-Host "OK: flash kész. (Port=$Port, Baud=$FlashBaud)"