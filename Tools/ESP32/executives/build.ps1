param(
  [Parameter(Mandatory=$true)][string]$ProjectRoot,
  [string]$PortOverride
)

$ErrorActionPreference = "Stop"
Set-Location $ProjectRoot

if (-not $env:IDF_PATH) { throw "IDF_PATH does not exist or is not set properly." }

# Projekt config helye:
$configPath = Join-Path $ProjectRoot "project.config\build_config.csv"
if (-not (Test-Path $configPath)) { throw "Not founded: $configPath" }

$config = @{}
Import-Csv $configPath | ForEach-Object { $config[$_.key] = $_.value }

$Target   = $config["target"]
$BuildDir = $config["build_dir"]

# auto defaults generálás
$autoCfg = Join-Path $ProjectRoot "sdkconfig.defaults.auto"
$sdkLines = @()

if ($config.ContainsKey("partition_csv")) {
  $sdkLines += "CONFIG_PARTITION_TABLE_CUSTOM=y"
  $sdkLines += "CONFIG_PARTITION_TABLE_CUSTOM_FILENAME=`"$($config["partition_csv"])`""
}

if ($config.ContainsKey("cpu_freq_mhz")) {
  $sdkLines += "CONFIG_ESP32_DEFAULT_CPU_FREQ_MHZ=$($config["cpu_freq_mhz"])"
}

if ($config.ContainsKey("flash_size_mb")) {
  foreach ($opt in 2,4,8,16) {
    $sdkLines += "CONFIG_ESPTOOLPY_FLASHSIZE_${opt}MB=" + ($(if ($opt -eq [int]$config["flash_size_mb"]) {"y"} else {"n"}))
  }
}

if ($config.ContainsKey("flash_mode")) {
  foreach ($m in "QIO","DIO","QOUT","DOUT") {
    $sdkLines += "CONFIG_ESPTOOLPY_FLASHMODE_${m}=" + ($(if ($m -eq $config["flash_mode"]) {"y"} else {"n"}))
  }
}

if ($config.ContainsKey("flash_freq_mhz")) {
  foreach ($f in 20,26,40,80) {
    $sdkLines += "CONFIG_ESPTOOLPY_FLASHFREQ_${f}M=" + ($(if ($f -eq [int]$config["flash_freq_mhz"]) {"y"} else {"n"}))
  }
}

$sdkLines | Out-File -Encoding ASCII $autoCfg

& "$env:IDF_PATH\export.ps1" | Out-Null
$env:SDKCONFIG_DEFAULTS = "sdkconfig.defaults.auto"

idf.py set-target $Target 
idf.py -B $BuildDir reconfigure 
idf.py -B $BuildDir build 

Write-Host "OK: build done."
