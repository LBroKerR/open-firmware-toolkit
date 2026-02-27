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

$Port     = if ($PortOverride -and $PortOverride.Trim().Length -gt 0) { $PortOverride } else { $cfg["port"] }
$MonBaud  = $cfg["monitor_baud"]
$BuildDir = $cfg["build_dir"]

if (-not $Port) { throw "No port specified (config 'port' or PortOverride)." }
if (-not $MonBaud)  { $MonBaud  = "115200" }
if (-not $BuildDir) { $BuildDir = "build" }

# Activate IDF (so idf.py is available)
& "$env:IDF_PATH\export.ps1" | Out-Null

# Make sure build exists (elf needed for monitor)
$elf = Get-ChildItem (Join-Path $ProjectRoot "$BuildDir\*.elf") |
       Where-Object { $_.Name -notmatch "bootloader" } |
       Select-Object -First 1

if (-not $elf) {
  throw "Not found ELF file in: $ProjectRoot\$BuildDir\*.elf (build first)."
}

# Start monitor in a NEW console window -> real TTY, no GUI PIPE issues
$cmd = "idf.py -p $Port -b $MonBaud monitor"
Write-Host "Starting ESP-IDF monitor in new window: $cmd"

# New console, keep it open
cmd /c start "ESP-IDF Monitor ($Port)" cmd /k $cmd