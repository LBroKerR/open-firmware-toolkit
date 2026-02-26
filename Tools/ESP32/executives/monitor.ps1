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
$MonBaud = $cfg["monitor_baud"]
$BuildDir = $cfg["build_dir"]

if (-not $Port) { throw "No port specified (config 'port' or PortOverride)." }
if (-not $MonBaud) { $MonBaud = "115200" }
if (-not $BuildDir) { $BuildDir = "build" }

& "$env:IDF_PATH\export.ps1" | Out-Null

$elf = Get-ChildItem (Join-Path $ProjectRoot "$BuildDir\*.elf") |
       Where-Object { $_.Name -notmatch "bootloader" } |
       Select-Object -First 1

if (-not $elf) {
  throw "Not found ELF file in: $ProjectRoot\$BuildDir\*.elf (build first)."
}

$MonitorPy = Join-Path $env:IDF_PATH "tools\idf_monitor.py"
if (-not (Test-Path $MonitorPy)) {
  throw "Not found: $MonitorPy"
}

python $MonitorPy -p $Port -b $MonBaud $elf.FullName --force-color