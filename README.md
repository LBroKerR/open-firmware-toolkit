# Multi-Tool Embedded Toolkit Manager (Windows)

A portable Tkinter-based GUI for managing multiple embedded toolchains
(ESP32 and others) from a single interface.

This application allows you to: - Register multiple firmware projects -
Assign a specific toolchain per project - Build / Flash / Clear /
Monitor directly from GUI - Select COM port dynamically - Send input to
serial monitor - Detect invalid or missing project configurations

------------------------------------------------------------------------

# 1. System Requirements

Before running the application, the following must be pre-installed:

## Required

-   Windows 10 or Windows 11
-   Python 3.10 or newer
-   Python package:
    -   `pyserial`

Install dependency manually:

``` bash
pip install pyserial
```

------------------------------------------------------------------------

# 2. Application Folder Structure

The application root must contain:

    <APP_ROOT>/
      app_main.py
      projects.json (auto-generated)
      Tools/
        <tool_name>/
          executives/
            build.ps1
            flash.ps1
            clear.ps1
            monitor.ps1
          lib/ (optional)
      src/
        core/
        ui/

Tools are discovered automatically from:

    Tools/<tool_name>/executives/

------------------------------------------------------------------------

# 3. Project Concept

A "project" is an external firmware directory that:

-   Exists on disk
-   Contains required configuration files
-   Is registered inside the GUI

Projects are stored in:

    projects.json

Example structure:

``` json
{
  "projects": [
    {
      "path": "C:\\work\\my_project",
      "tool": "esp32"
    }
  ],
  "active": "C:\\work\\my_project"
}
```

------------------------------------------------------------------------

# 4. Generic Project Root Requirements

Each project must contain:

    <PROJECT_ROOT>/project.config/

Required file:

    project.config/flash_config.csv

Minimum required fields:

``` csv
key,value
port,COM3
build_dir,build
```

Optional: - baud - additional tool-specific config files

------------------------------------------------------------------------

# 5. Tool System

Each tool must provide PowerShell scripts under:

    Tools/<tool_name>/executives/

Required scripts:

-   build.ps1
-   flash.ps1
-   clear.ps1
-   monitor.ps1

Each script must accept:

``` powershell
param(
  [Parameter(Mandatory=$true)][string]$ProjectRoot,
  [string]$PortOverride
)
```

Scripts must: - Exit with non-zero code on failure - Print output to
stdout - Handle port override if provided

------------------------------------------------------------------------

# 6. ESP32 Tool Requirements

For ESP32 tool usage:

## Tool folder must exist:

    Tools/esp32/executives/

## ESP-IDF must be installed

Environment must provide:

-   Valid ESP-IDF installation
-   IDF_PATH environment variable set
-   export.ps1 or export.bat available under IDF_PATH

Typical script behavior:

``` powershell
& "$env:IDF_PATH\export.ps1" | Out-Null
idf.py build
```

------------------------------------------------------------------------

# 7. ESP32 Project Requirements

An ESP32 project must:

-   Be a valid ESP-IDF project root
-   Contain CMakeLists.txt
-   Contain main/ directory or components
-   Allow `idf.py build` to run successfully

Recommended project.config files:

-   flash_config.csv
-   build_config.csv
-   partition.csv (if custom partition table used)

Example partition table:

``` csv
# Name,   Type, SubType, Offset,   Size
nvs,      data, nvs,     0x9000,   0x6000
phy_init, data, phy,     0xf000,   0x1000
factory,  app,  factory, 0x10000,  0x1F0000
spiffs,   data, spiffs,            0x1E0000
```

------------------------------------------------------------------------

# 8. Project Status Indicators

-   OK → everything valid
-   CONFIG (yellow) → missing config or invalid tool
-   MISSING (red) → project path does not exist

------------------------------------------------------------------------

# 9. COM Port Handling

-   Ports are detected dynamically using pyserial
-   If user selects a port in GUI, it overrides config port
-   If not selected, config port is used

------------------------------------------------------------------------

# 10. Adding a New Tool

1.  Create folder:

```{=html}
<!-- -->
```
    Tools/<newtool>/executives/

2.  Add required PowerShell scripts

3.  Restart application

Tool appears automatically in dropdown.

------------------------------------------------------------------------

# 11. Troubleshooting

### idf.py not found

Ensure: - IDF_PATH is correctly set - export.ps1 runs without error

### COM port access denied

Close: - PuTTY - Another monitor instance

### Project shows CONFIG

Check: - project.config exists - flash_config.csv contains required
keys - tool folder exists

------------------------------------------------------------------------

# 12. Architecture Overview

The application is modular:

    src/core/
      projects_store.py
      tools_registry.py
      ports.py
      runner.py

    src/ui/
      app_window.py
      ansi_text.py

Core handles logic. UI handles rendering. Tools execute external
scripts.

------------------------------------------------------------------------

# License

Internal development tool. Customize as needed.
