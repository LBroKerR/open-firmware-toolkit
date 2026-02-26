import sys
from pathlib import Path

def app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]  # .../src/core/paths.py -> APP_ROOT

APP_ROOT = app_root()
TOOLS_ROOT = APP_ROOT / "Tools"
PROJECTS_DB = APP_ROOT / "projects.json"