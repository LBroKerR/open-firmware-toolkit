param(
  [Parameter(Mandatory=$true)][string]$ProjectRoot,
  [string]$PortOverride
)

$ErrorActionPreference = "Stop"
Set-Location $ProjectRoot

if (-not $env:IDF_PATH) { throw "IDF_PATH is not set." }

$configPath = Join-Path $ProjectRoot "project.config\flash_config.csv"
if (-not (Test-Path $configPath)) { throw "Not found: $configPath" }

$cfg = @{}
Import-Csv $configPath | ForEach-Object { $cfg[$_.key] = $_.value }

$Port = if ($PortOverride -and $PortOverride.Trim().Length -gt 0) { $PortOverride } else { $cfg["port"] }
$FlashBaud = $cfg["flash_baud"]
$BuildDir = $cfg["build_dir"]

if (-not $Port) { throw "No port specified (config 'port' or PortOverride)." }
if (-not $FlashBaud) { $FlashBaud = "921600" }
if (-not $BuildDir) { $BuildDir = "build" }

$flasher = Join-Path $ProjectRoot "$BuildDir\flasher_args.json"
if (-not (Test-Path $flasher)) {
  throw "No build or missing flasher_args.json: $flasher. Run Build first."
}

& "$env:IDF_PATH\export.ps1" | Out-Null
$env:SDKCONFIG_DEFAULTS = "sdkconfig.defaults.auto"

idf.py -B $BuildDir -p $Port -b $FlashBaud flash
Write-Host "OK: flash completed. (Port=$Port, Baud=$FlashBaud)"