import subprocess
from pathlib import Path
from typing import Callable

LogFn = Callable[[str], None]

def run_powershell_script(
    script_path: Path,
    project_root: Path,
    log: LogFn,
    port_override: str | None = None,
    stdin_pipe: bool = False,
    new_process_group: bool = False,
) -> subprocess.Popen:
    """
    Starts the PS script and returns Popen handle.
    stdout is captured. stderr is merged into stdout.
    """
    cmd = [
        "powershell",
        "-ExecutionPolicy", "Bypass",
        "-File", str(script_path),
        "-ProjectRoot", str(project_root),
    ]
    if port_override:
        cmd += ["-PortOverride", port_override]

    creationflags = 0
    if new_process_group:
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP  # needed for CTRL+BREAK

    p = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE if stdin_pipe else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        encoding="utf-8",
        errors="replace",
        creationflags=creationflags,
    )

    log("\n" + " ".join(cmd) + "\n\n")
    return p