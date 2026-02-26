from pathlib import Path
from .paths import TOOLS_ROOT

def discover_tools() -> list[str]:
    """
    Tool is valid if Tools/<toolname>/executives exists.
    """
    if not TOOLS_ROOT.exists():
        return []
    tools: list[str] = []
    for d in TOOLS_ROOT.iterdir():
        if not d.is_dir():
            continue
        exec_dir = d / "executives"
        if exec_dir.exists() and exec_dir.is_dir():
            tools.append(d.name)
    tools.sort(key=lambda s: s.lower())
    return tools

def exec_dir_for_tool(tool_name: str) -> Path:
    return TOOLS_ROOT / tool_name / "executives"