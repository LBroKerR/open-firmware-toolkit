import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from ..core.projects_store import (
    load_db, save_db, ensure_entry,
    get_entry, remove_entry, normalize_path
)
from ..core.tools_registry import discover_tools, exec_dir_for_tool
from ..core.ports import enumerate_com_ports
from ..core.config_validate import validate_project, read_default_port
from ..core.runner import run_powershell_script
from .ansi_text import AnsiText


class AppWindow(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Toolkit Manager")
        self.geometry("1180x800")

        # --- Theme ---
        self.bg = "#0f111a"
        self.fg = "#c0caf5"
        self.muted = "#a9b1d6"
        self.err = "#f7768e"
        self.warn = "#e0af68"
        self.configure(bg=self.bg)

        # --- ttk dark style (Treeview + basic ttk widgets) ---
        style = ttk.Style(self)
        # "clam" is the most reliable for custom dark colors on Windows
        try:
            style.theme_use("clam")
        except Exception:
            pass

        # Treeview base
        style.configure(
            "Treeview",
            background="#111827",
            foreground=self.fg,
            fieldbackground="#111827",
            bordercolor="#1f2937",
            rowheight=24,
        )
        style.map(
            "Treeview",
            background=[("selected", "#2563eb")],
            foreground=[("selected", "#ffffff")],
        )
        style.configure(
            "Treeview.Heading",
            background="#1f2937",
            foreground=self.fg,
        )

        # Combobox (ttk)
        style.configure(
            "TCombobox",
            fieldbackground="#111827",
            background="#111827",
            foreground=self.fg,
            arrowcolor=self.fg,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", "#111827")],
            foreground=[("readonly", self.fg)],
        )

        # Optional: better looking buttons in dark UI (ttk Buttons if you ever use them)
        style.configure(
            "TButton",
            background="#1f2937",
            foreground=self.fg,
            bordercolor="#1f2937",
            focusthickness=0,
            focuscolor="#1f2937",
        )
        style.map(
            "TButton",
            background=[("active", "#273449")],
            foreground=[("active", self.fg)],
        )

        # --- State ---
        self.db = load_db()
        self.active_project: Path | None = None

        self.available_tools = discover_tools()
        self.selected_tool = tk.StringVar(
            value=self.available_tools[0] if self.available_tools else ""
        )

        self.port_map: dict[str, str] = {}
        self.selected_port_display = tk.StringVar(value="")
        self._last_ports_snapshot: list[str] = []

        # --- Layout ---
        main = tk.Frame(self, bg=self.bg)
        main.pack(fill="both", expand=True, padx=10, pady=10)

        left = tk.Frame(main, bg=self.bg)
        left.pack(side="left", fill="y", padx=(0, 10))

        right = tk.Frame(main, bg=self.bg)
        right.pack(side="left", fill="both", expand=True)

        # =========================================================
        # LEFT PANEL — PROJECTS
        # =========================================================

        tk.Label(
            left, text="Projects",
            bg=self.bg, fg=self.fg,
            font=("Segoe UI", 12, "bold")
        ).pack(anchor="w")

        self.tree = ttk.Treeview(
            left,
            columns=("name", "status"),
            show="headings",
            height=18
        )
        self.tree.heading("name", text="Name")
        self.tree.heading("status", text="Status")
        self.tree.column("name", width=260, anchor="w")
        self.tree.column("status", width=140, anchor="w")
        self.tree.pack(fill="both", expand=True, pady=(6, 8))

        # These affect text color per-row (background is controlled by ttk style)
        self.tree.tag_configure("missing", foreground=self.err)
        self.tree.tag_configure("warn", foreground=self.warn)
        self.tree.tag_configure("ok", foreground=self.fg)

        btnrow = tk.Frame(left, bg=self.bg)
        btnrow.pack(fill="x")

        tk.Button(btnrow, text="Add Project", command=self.add_project).pack(side="left", padx=(0, 6))
        tk.Button(btnrow, text="Remove", command=self.remove_project).pack(side="left", padx=(0, 6))
        tk.Button(btnrow, text="Rescan", command=self.rescan_projects).pack(side="left")

        self.tree.bind("<<TreeviewSelect>>", self.on_project_selected)

        hint = tk.Label(
            left,
            text="Click a project to set active.\nMissing is red, Config/Tool issues are yellow.",
            bg=self.bg,
            fg=self.muted,
            justify="left",
        )
        hint.pack(anchor="w", pady=(8, 0))

        # =========================================================
        # RIGHT PANEL — CONTROLS
        # =========================================================

        top = tk.Frame(right, bg=self.bg)
        top.pack(fill="x")

        self.active_label = tk.Label(
            top,
            text="Active: (none)",
            bg=self.bg,
            fg=self.fg,
            font=("Segoe UI", 11, "bold")
        )
        self.active_label.pack(side="left")

        # ---- Tool selector ----
        toolrow = tk.Frame(right, bg=self.bg)
        toolrow.pack(fill="x", pady=(10, 6))

        tk.Label(toolrow, text="Tool:", bg=self.bg, fg=self.fg).pack(side="left")

        self.tool_combo = ttk.Combobox(
            toolrow,
            textvariable=self.selected_tool,
            values=self.available_tools,
            width=35,
            state="readonly" if self.available_tools else "disabled",
        )
        self.tool_combo.pack(side="left", padx=6)
        self.tool_combo.bind("<<ComboboxSelected>>", self.on_tool_changed)

        tk.Button(toolrow, text="Rescan tools", command=self.rescan_tools).pack(side="left", padx=6)

        # ---- COM selector ----
        portrow = tk.Frame(right, bg=self.bg)
        portrow.pack(fill="x", pady=(0, 6))

        tk.Label(portrow, text="COM port:", bg=self.bg, fg=self.fg).pack(side="left")

        self.port_combo = ttk.Combobox(
            portrow,
            textvariable=self.selected_port_display,
            width=70,
            state="readonly"
        )
        self.port_combo.pack(side="left", padx=6)

        tk.Button(portrow, text="Refresh ports", command=self.refresh_ports).pack(side="left", padx=6)

        # ---- Action buttons ----
        btns = tk.Frame(right, bg=self.bg)
        btns.pack(fill="x", pady=(0, 8))

        tk.Button(btns, text="Clear All", command=lambda: self.run_action("clear.ps1")).pack(side="left", padx=4)
        tk.Button(btns, text="Build", command=lambda: self.run_action("build.ps1")).pack(side="left", padx=4)
        tk.Button(btns, text="Flash", command=lambda: self.run_action("flash.ps1")).pack(side="left", padx=4)
        tk.Button(btns, text="Monitor", command=self.start_monitor).pack(side="left", padx=12)

        # ---- Log ----
        self.log = AnsiText(right, bg=self.bg, fg=self.fg, muted=self.muted)
        self.log.pack(fill="both", expand=True)

        # Init
        self.refresh_ports()
        self.start_port_watcher()
        self.rescan_projects(first=True)

        self.append_log("Ready.\n")

    # =============================================================
    # Utilities
    # =============================================================

    def append_log(self, text: str):
        def _append():
            self.log.append_ansi(text)
        self.after(0, _append)

    def _set_active_label(self):
        if self.active_project is None:
            self.active_label.config(text="Active: (none)")
        else:
            self.active_label.config(text=f"Active: {self.active_project.name}")

    def get_selected_com(self):
        disp = self.selected_port_display.get().strip()
        if not disp:
            return None
        return self.port_map.get(disp)

    # =============================================================
    # Tools
    # =============================================================

    def rescan_tools(self):
        self.available_tools = discover_tools()
        self.tool_combo["values"] = self.available_tools
        # keep selection sane
        cur = self.selected_tool.get().strip()
        if cur not in self.available_tools:
            self.selected_tool.set(self.available_tools[0] if self.available_tools else "")

    def on_tool_changed(self, _evt=None):
        if self.active_project is None:
            return
        entry = ensure_entry(self.db, str(self.active_project))
        entry["tool"] = self.selected_tool.get()
        save_db(self.db)
        self.rescan_projects()

    def _resolve_exec_dir(self):
        tool = self.selected_tool.get().strip()
        if not tool:
            return None
        d = exec_dir_for_tool(tool)
        return d if d.exists() else None

    # =============================================================
    # COM ports
    # =============================================================

    def refresh_ports(self):
        ports = enumerate_com_ports()
        self.port_map = {disp: com for com, disp in ports}
        self.port_combo["values"] = list(self.port_map.keys())

        # keep current if still exists, else select first
        cur = self.selected_port_display.get().strip()
        if cur in self.port_map:
            return
        if self.port_map:
            self.selected_port_display.set(list(self.port_map.keys())[0])
        else:
            self.selected_port_display.set("")

    def start_port_watcher(self):
        self._poll_ports()

    def _poll_ports(self):
        ports = enumerate_com_ports()
        snapshot = [com for com, _ in ports]
        if snapshot != self._last_ports_snapshot:
            self._last_ports_snapshot = snapshot
            self.refresh_ports()
        self.after(1000, self._poll_ports)

    # =============================================================
    # Projects
    # =============================================================

    def rescan_projects(self, first=False):
        self.tree.delete(*self.tree.get_children())

        projects = self.db.get("projects", [])
        active = self.db.get("active")
        active_norm = normalize_path(active) if active else None

        for e in projects:
            p = Path(e["path"])
            tool = e.get("tool")
            status, _ = validate_project(p, tool)

            tag = "ok"
            if status == "MISSING":
                tag = "missing"
            elif status == "CONFIG":
                tag = "warn"

            self.tree.insert("", "end", iid=e["path"], values=(p.name, status), tags=(tag,))

        if first and active_norm:
            self.set_active_project(Path(active_norm))

    def add_project(self):
        d = filedialog.askdirectory()
        if not d:
            return

        entry = ensure_entry(self.db, d)
        # if tool selected, save it into project
        entry["tool"] = self.selected_tool.get()
        save_db(self.db)

        self.rescan_projects()
        self.set_active_project(Path(d))

    def remove_project(self):
        sel = self.tree.selection()
        if not sel:
            return
        remove_entry(self.db, sel[0])
        save_db(self.db)
        self.rescan_projects()

    def on_project_selected(self, _evt=None):
        sel = self.tree.selection()
        if not sel:
            return
        self.set_active_project(Path(sel[0]))

    def set_active_project(self, p: Path):
        self.active_project = p
        self.db["active"] = str(p)
        save_db(self.db)

        # try apply default port from project config
        default_port = read_default_port(p)
        if default_port:
            for disp, com in self.port_map.items():
                if com.upper() == default_port:
                    self.selected_port_display.set(disp)
                    break

        # also apply the project's saved tool to dropdown, if present
        entry = get_entry(self.db, str(p))
        if entry and entry.get("tool"):
            t = entry["tool"]
            if t in self.available_tools:
                self.selected_tool.set(t)

        self._set_active_label()

    # =============================================================
    # Actions
    # =============================================================

    def _require_active(self):
        if self.active_project is None:
            messagebox.showerror("Error", "No active project selected.")
            return None
        if not self.active_project.exists():
            messagebox.showerror("Error", f"Active project path does not exist:\n{self.active_project}")
            return None
        return self.active_project

    def run_action(self, script_name):
        project_root = self._require_active()
        if not project_root:
            return

        exec_dir = self._resolve_exec_dir()
        if exec_dir is None:
            messagebox.showerror("Error", "Invalid tool selected (missing executives folder).")
            return

        script_path = exec_dir / script_name
        if not script_path.exists():
            messagebox.showerror("Error", f"Script not found:\n{script_path}")
            return

        port_override = self.get_selected_com()

        def worker():
            self.append_log(f"\n=== RUN: {script_name} ({self.selected_tool.get()}) ===\n")
            p = run_powershell_script(
                script_path,
                project_root,
                self.append_log,
                port_override=port_override,
                stdin_pipe=False,
                new_process_group=False,
            )

            assert p.stdout is not None
            for line in p.stdout:
                self.append_log(line)

            rc = p.wait()
            self.append_log(f"\n=== EXIT CODE: {rc} ===\n")
            if rc != 0:
                messagebox.showerror("Error", f"{script_name} failed (exit code {rc}).")

        threading.Thread(target=worker, daemon=True).start()

    # =============================================================
    # Monitor (runs in separate console window, TTY-safe)
    # =============================================================

    def start_monitor(self):
        project_root = self._require_active()
        if not project_root:
            return

        exec_dir = self._resolve_exec_dir()
        if exec_dir is None:
            messagebox.showerror("Error", "Invalid tool selected (missing executives folder).")
            return

        script_path = exec_dir / "monitor.ps1"
        if not script_path.exists():
            messagebox.showerror("Error", f"monitor.ps1 not found:\n{script_path}")
            return

        port_override = self.get_selected_com()

        def worker():
            self.append_log(f"\n=== RUN: monitor.ps1 ({self.selected_tool.get()}) ===\n")
            p = run_powershell_script(
                script_path,
                project_root,
                self.append_log,
                port_override=port_override,
                stdin_pipe=False,
                new_process_group=False,
            )

            assert p.stdout is not None
            for line in p.stdout:
                self.append_log(line)

            rc = p.wait()
            self.append_log(f"\n=== MONITOR LAUNCHED (exit code {rc}) ===\n")
            self.append_log("Monitor runs in a separate console window.\n")

        threading.Thread(target=worker, daemon=True).start()