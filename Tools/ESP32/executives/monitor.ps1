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
$MonBaud = $cfg["monitor_baud"]
$BuildDir = $cfg["build_dir"]

if (-not $Port) { throw "Nincs port megadva (config 'port' vagy PortOverride)." }
if (-not $MonBaud) { $MonBaud = "115200" }
if (-not $BuildDir) { $BuildDir = "build" }

& "$env:IDF_PATH\export.ps1" | Out-Null

$elf = Get-ChildItem (Join-Path $ProjectRoot "$BuildDir\*.elf") |
       Where-Object { $_.Name -notmatch "bootloader" } |
       Select-Object -First 1

if (-not $elf) {
  throw "Nem találok ELF-et itt: $ProjectRoot\$BuildDir\*.elf (buildelj előbb)."
}

$MonitorPy = Join-Path $env:IDF_PATH "tools\idf_monitor.py"
if (-not (Test-Path $MonitorPy)) {
  throw "Nem találom: $MonitorPy"
}

python $MonitorPy -p $Port -b $MonBaud $elf.FullName --force-color