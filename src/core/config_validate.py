import csv
from pathlib import Path
from .tools_registry import exec_dir_for_tool

def load_kv_csv(path: Path) -> dict[str, str]:
    cfg: dict[str, str] = {}
    with path.open("r", encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        for row in r:
            k = (row.get("key") or "").strip()
            v = (row.get("value") or "").strip()
            if k:
                cfg[k] = v
    return cfg

def validate_project(project_root: Path, tool_name: str | None) -> tuple[str, str]:
    """
    status: OK / CONFIG / MISSING
    CONFIG = tool missing OR config missing/invalid/incomplete
    """
    if not project_root.exists():
        return ("MISSING", "Project path does not exist.")

    if not tool_name:
        return ("CONFIG", "No tool configured for this project.")

    exec_dir = exec_dir_for_tool(tool_name)
    if not exec_dir.exists():
        return ("CONFIG", f"Tool not found: {exec_dir}")

    cfg_path = project_root / "project.config" / "flash_config.csv"
    if not cfg_path.exists():
        return ("CONFIG", f"Missing config: {cfg_path}")

    try:
        cfg = load_kv_csv(cfg_path)
    except Exception as e:
        return ("CONFIG", f"Config cannot be read: {e}")

    required = ["port", "build_dir"]
    missing = [k for k in required if not (cfg.get(k) or "").strip()]
    if missing:
        return ("CONFIG", f"Incomplete config. Missing keys: {', '.join(missing)}")

    return ("OK", "OK")

def read_default_port(project_root: Path) -> str | None:
    cfg_path = project_root / "project.config" / "flash_config.csv"
    if not cfg_path.exists():
        return None
    try:
        cfg = load_kv_csv(cfg_path)
    except Exception:
        return None
    port = (cfg.get("port") or "").strip()
    return port.upper() if port else None