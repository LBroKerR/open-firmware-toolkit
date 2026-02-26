import threading
import subprocess
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from ..core.projects_store import load_db, save_db, ensure_entry, get_entry, remove_entry, normalize_path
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

        # Theme
        self.bg = "#0f111a"
        self.fg = "#c0caf5"
        self.muted = "#a9b1d6"
        self.err = "#f7768e"
        self.warn = "#e0af68"
        self.configure(bg=self.bg)

        # State
        self.db = load_db()
        self.active_project: Path | None = None

        self.available_tools = discover_tools()
        self.selected_tool = tk.StringVar(value=self.available_tools[0] if self.available_tools else "")

        # Monitor proc
        self.monitor_proc: subprocess.Popen | None = None

        # COM
        self.port_map: dict[str, str] = {}   # display -> COMx
        self.selected_port_display = tk.StringVar(value="")
        self._last_ports_snapshot: list[str] = []

        # ----- Layout -----
        main = tk.Frame(self, bg=self.bg)
        main.pack(fill="both", expand=True, padx=10, pady=10)

        left = tk.Frame(main, bg=self.bg)
        left.pack(side="left", fill="y", padx=(0, 10))

        right = tk.Frame(main, bg=self.bg)
        right.pack(side="left", fill="both", expand=True)

        # ----- Projects (left) -----
        tk.Label(left, text="Projects", bg=self.bg, fg=self.fg, font=("Segoe UI", 12, "bold")).pack(anchor="w")

        self.tree = ttk.Treeview(left, columns=("name", "status"), show="headings", height=18)
        self.tree.heading("name", text="Name")
        self.tree.heading("status", text="Status")
        self.tree.column("name", width=260, anchor="w")
        self.tree.column("status", width=140, anchor="w")
        self.tree.pack(fill="both", expand=True, pady=(6, 8))

        self.tree.tag_configure("missing", foreground=self.err)
        self.tree.tag_configure("warn", foreground=self.warn)
        self.tree.tag_configure("ok", foreground=self.fg)
        self.tree.tag_configure("active", background="#111827")

        btnrow = tk.Frame(left, bg=self.bg)
        btnrow.pack(fill="x")
        tk.Button(btnrow, text="Add Project", command=self.add_project).pack(side="left", padx=(0, 6))
        tk.Button(btnrow, text="Remove", command=self.remove_project).pack(side="left", padx=(0, 6))
        tk.Button(btnrow, text="Rescan", command=self.rescan_projects).pack(side="left")

        hint = tk.Label(
            left,
            text="Click a project to set active.\nMissing is red, Config/Tool issues are yellow.",
            bg=self.bg,
            fg=self.muted,
            justify="left",
        )
        hint.pack(anchor="w", pady=(8, 0))

        self.tree.bind("<<TreeviewSelect>>", self.on_project_selected)
        self.tree.bind("<Double-1>", self.on_project_double_click)

        # ----- Controls (right) -----
        top = tk.Frame(right, bg=self.bg)
        top.pack(fill="x")

        self.active_label = tk.Label(top, text="Active: (none)", bg=self.bg, fg=self.fg, font=("Segoe UI", 11, "bold"))
        self.active_label.pack(side="left")

        # Tool row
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
        tk.Button(toolrow, text="Rescan tools", command=self.rescan_tools).pack(side="left", padx=6)
        self.tool_combo.bind("<<ComboboxSelected>>", self.on_tool_changed)

        # COM row
        portrow = tk.Frame(right, bg=self.bg)
        portrow.pack(fill="x", pady=(0, 6))

        tk.Label(portrow, text="COM port:", bg=self.bg, fg=self.fg).pack(side="left")
        self.port_combo = ttk.Combobox(portrow, textvariable=self.selected_port_display, width=70, state="readonly")
        self.port_combo.pack(side="left", padx=6)
        tk.Button(portrow, text="Refresh ports", command=self.refresh_ports).pack(side="left", padx=6)

        # Action buttons
        btns = tk.Frame(right, bg=self.bg)
        btns.pack(fill="x", pady=(0, 8))

        tk.Button(btns, text="Clear All", command=lambda: self.run_action("clear.ps1")).pack(side="left", padx=4)
        tk.Button(btns, text="Build", command=lambda: self.run_action("build.ps1")).pack(side="left", padx=4)
        tk.Button(btns, text="Flash", command=lambda: self.run_action("flash.ps1")).pack(side="left", padx=4)

        tk.Button(btns, text="Monitor", command=self.start_monitor).pack(side="left", padx=12)
        tk.Button(btns, text="Stop Monitor", command=self.stop_monitor).pack(side="left", padx=4)

        # Log
        self.log = AnsiText(right, bg=self.bg, fg=self.fg, muted=self.muted)
        self.log.pack(fill="both", expand=True)

        # Console input (for monitor)
        input_row = tk.Frame(right, bg=self.bg)
        input_row.pack(fill="x", pady=(6, 0))

        tk.Label(input_row, text="Send:", bg=self.bg, fg=self.fg).pack(side="left")

        self.console_in = tk.Entry(
            input_row,
            bg="#111827",
            fg=self.fg,
            insertbackground=self.fg,
        )
        self.console_in.pack(side="left", fill="x", expand=True, padx=6)

        tk.Button(input_row, text="Send", command=self.send_to_monitor).pack(side="left")
        self.console_in.bind("<Return>", lambda _e: self.send_to_monitor())

        # Init data
        self.refresh_ports()
        self.start_port_watcher()
        self.rescan_projects(first=True)

        if not self.available_tools:
            self.append_log("WARNING: No tools found (Tools/<tool>/executives is missing).\n")
        else:
            self.append_log("Ready. Select a project on the left.\n")

    # ----------------- UI helpers -----------------
    def append_log(self, text: str):
        def _append():
            self.log.append_ansi(text)
        self.after(0, _append)

    def _set_active_label(self):
        if self.active_project is None:
            self.active_label.config(text="Active: (none)")
        else:
            self.active_label.config(text=f"Active: {self.active_project.name}")

    # ----------------- Tools -----------------
    def rescan_tools(self):
        self.available_tools = discover_tools()
        self.tool_combo["values"] = self.available_tools

        cur = (self.selected_tool.get() or "").strip()
        if not self.available_tools:
            self.selected_tool.set("")
            self.append_log("\nNo tools found under Tools/<tool>/executives.\n")
            self.rescan_projects()
            return

        if cur not in self.available_tools:
            self.selected_tool.set(self.available_tools[0])

        self.append_log(f"\nTools refreshed: {', '.join(self.available_tools)}\n")
        self.rescan_projects()

    def on_tool_changed(self, _evt=None):
        tool = (self.selected_tool.get() or "").strip()
        if not tool:
            return

        if self.active_project is not None:
            entry = ensure_entry(self.db, str(self.active_project))
            entry["tool"] = tool
            save_db(self.db)
            self.append_log(f"\nTool saved for project: {self.active_project.name} -> {tool}\n")

        self.rescan_projects()

    def _resolve_exec_dir(self) -> Path | None:
        tool = (self.selected_tool.get() or "").strip()
        if not tool:
            return None
        d = exec_dir_for_tool(tool)
        return d if d.exists() else None

    # ----------------- COM ports -----------------
    def refresh_ports(self):
        ports = enumerate_com_ports()
        self.port_map = {disp: com for com, disp in ports}
        values = [disp for _, disp in ports]
        self.port_combo["values"] = values

        cur = self.selected_port_display.get().strip()
        if cur and cur in self.port_map:
            return

        if values:
            self.selected_port_display.set(values[0])
        else:
            self.selected_port_display.set("")

    def start_port_watcher(self):
        self._poll_ports()

    def _poll_ports(self):
        ports = enumerate_com_ports()
        snapshot = [com for com, _ in ports]

        if snapshot != self._last_ports_snapshot:
            current = self.get_selected_com()
            self._last_ports_snapshot = snapshot
            self.refresh_ports()
            if current:
                for disp, com in self.port_map.items():
                    if com == current:
                        self.selected_port_display.set(disp)
                        break

        self.after(1000, self._poll_ports)

    def get_selected_com(self) -> str | None:
        disp = self.selected_port_display.get().strip()
        if not disp:
            return None
        return self.port_map.get(disp)

    # ----------------- Projects -----------------
    def rescan_projects(self, first: bool = False):
        self.tree.delete(*self.tree.get_children())

        projects = self.db.get("projects", [])
        active = self.db.get("active")
        active_norm = normalize_path(active) if active else None

        # normalize + unique
        uniq = []
        seen = set()
        for e in projects:
            p = e.get("path", "")
            if not p:
                continue
            rp = normalize_path(p)
            if rp in seen:
                continue
            seen.add(rp)
            uniq.append({"path": rp, "tool": e.get("tool")})

        self.db["projects"] = uniq
        save_db(self.db)

        for e in uniq:
            p = Path(e["path"])
            tool = e.get("tool")
            status, _msg = validate_project(p, tool)

            tags = []
            if status == "MISSING":
                tags.append("missing")
            elif status == "CONFIG":
                tags.append("warn")
            else:
                tags.append("ok")

            if active_norm and normalize_path(e["path"]) == active_norm:
                tags.append("active")

            self.tree.insert("", "end", iid=e["path"], values=(p.name, status), tags=tuple(tags))

        # set active on startup
        if first and active_norm:
            self.set_active_project(Path(active_norm), silent=True)
        elif first and uniq and not active_norm:
            first_existing = next((Path(e["path"]) for e in uniq if Path(e["path"]).exists()), None)
            if first_existing:
                self.set_active_project(first_existing, silent=True)

        self._set_active_label()
        self._highlight_active_row()

    def add_project(self):
        d = filedialog.askdirectory()
        if not d:
            return

        rp = normalize_path(d)
        entry = ensure_entry(self.db, rp)

        cur_tool = (self.selected_tool.get() or "").strip()
        if cur_tool:
            entry["tool"] = cur_tool

        save_db(self.db)
        self.rescan_projects()
        self.set_active_project(Path(rp))
        self.append_log(f"\nProject added: {rp}\n")

    def remove_project(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Info", "No project selected.")
            return
        project_path = sel[0]
        remove_entry(self.db, project_path)
        save_db(self.db)
        self.rescan_projects()
        self.append_log(f"\nProject removed from list (not deleted): {project_path}\n")

    def on_project_selected(self, _evt=None):
        sel = self.tree.selection()
        if not sel:
            return

        project_path = sel[0]
        p = Path(project_path)
        name, status = self.tree.item(project_path, "values")

        entry = get_entry(self.db, project_path)
        tool = entry.get("tool") if entry else None

        if not p.exists():
            messagebox.showerror(
                "Project not found",
                f"The project path does not exist.\n\nName: {name}\n\nPath:\n{project_path}\n\n"
                "Fix: check the folder, or remove it from the list and import again.",
            )
            return

        st, msg = validate_project(p, tool)
        if st == "CONFIG":
            messagebox.showwarning(
                "Project issue",
                f"Project configuration is incomplete or the tool is missing.\n\n"
                f"Name: {name}\nTool: {tool}\nReason: {msg}\n\nPath:\n{project_path}"
            )

        self.set_active_project(p)

    def on_project_double_click(self, _evt=None):
        sel = self.tree.selection()
        if not sel:
            return
        project_path = sel[0]
        p = Path(project_path)
        entry = get_entry(self.db, project_path)
        tool = entry.get("tool") if entry else None
        name, status = self.tree.item(project_path, "values")
        messagebox.showinfo("Project details", f"Name: {name}\nStatus: {status}\nTool: {tool}\nPath:\n{p}")

    def set_active_project(self, project_root: Path, silent: bool = False):
        rp = normalize_path(str(project_root))
        self.active_project = Path(rp)
        self.db["active"] = rp

        entry = ensure_entry(self.db, rp)

        # Apply project tool to dropdown (if available)
        proj_tool = (entry.get("tool") or "").strip()
        if proj_tool and proj_tool in self.available_tools:
            self.selected_tool.set(proj_tool)
        elif not proj_tool:
            # if no tool set, use current dropdown if possible
            cur = (self.selected_tool.get() or "").strip()
            if cur:
                entry["tool"] = cur
            elif self.available_tools:
                entry["tool"] = self.available_tools[0]
                self.selected_tool.set(self.available_tools[0])

        save_db(self.db)

        # Apply default COM from project config (if exists)
        default_port = read_default_port(self.active_project)
        if default_port:
            self.refresh_ports()
            for disp, com in self.port_map.items():
                if com.upper() == default_port:
                    self.selected_port_display.set(disp)
                    break

        self._set_active_label()
        self._highlight_active_row()

        if not silent:
            self.append_log(f"\nActive project: {rp}\n")

    def _highlight_active_row(self):
        active = self.db.get("active")
        active_norm = normalize_path(active) if active else None
        for item in self.tree.get_children():
            tags = set(self.tree.item(item, "tags"))
            tags.discard("active")
            if active_norm and normalize_path(item) == active_norm:
                tags.add("active")
            self.tree.item(item, tags=tuple(tags))

    # ----------------- Actions -----------------
    def _require_active_project(self) -> Path | None:
        if self.active_project is None:
            messagebox.showerror("Error", "No active project selected.")
            return None
        if not self.active_project.exists():
            messagebox.showerror("Error", f"Active project path does not exist:\n{self.active_project}")
            return None
        return self.active_project

    def run_action(self, script_name: str):
        project_root = self._require_active_project()
        if project_root is None:
            return

        exec_dir = self._resolve_exec_dir()
        if exec_dir is None:
            messagebox.showerror("Error", "No valid tool selected, or tool executives folder is missing.")
            return

        script_path = exec_dir / script_name
        if not script_path.exists():
            messagebox.showerror("Error", f"Script not found:\n{script_path}")
            return

        port_override = self.get_selected_com()

        def worker():
            self.append_log(f"\n=== RUN: {script_name} ({self.selected_tool.get()}) ===\n")
            p = run_powershell_script(script_path, project_root, self.append_log, port_override=port_override)

            assert p.stdout is not None
            for line in p.stdout:
                self.append_log(line)

            rc = p.wait()
            self.append_log(f"\n=== EXIT CODE: {rc} ===\n")
            if rc != 0:
                messagebox.showerror("Error", f"{script_name} failed (exit code {rc}).")

        threading.Thread(target=worker, daemon=True).start()

    # ----------------- Monitor (with stdin input) -----------------
    def start_monitor(self):
        project_root = self._require_active_project()
        if project_root is None:
            return

        if self.monitor_proc is not None:
            self.append_log("\nMonitor is already running.\n")
            return

        exec_dir = self._resolve_exec_dir()
        if exec_dir is None:
            messagebox.showerror("Error", "No valid tool selected, or tool executives folder is missing.")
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
                stdin_pipe=True,                 # ✅ allow typing into monitor
                new_process_group=True,          # for CTRL+BREAK stop
            )
            self.monitor_proc = p

            try:
                assert p.stdout is not None
                for line in p.stdout:
                    self.append_log(line)
            finally:
                rc = p.wait()
                self.monitor_proc = None
                self.append_log(f"\n=== MONITOR EXIT CODE: {rc} ===\n")

        threading.Thread(target=worker, daemon=True).start()

    def send_to_monitor(self):
        txt = self.console_in.get()
        if not txt:
            return

        p = self.monitor_proc
        if p is None or p.stdin is None:
            self.append_log("\n[INFO] Monitor is not running.\n")
            return

        try:
            p.stdin.write(txt + "\n")
            p.stdin.flush()
            self.console_in.delete(0, "end")
        except Exception as e:
            self.append_log(f"\n[ERROR] Failed to write to monitor stdin: {e}\n")

    def stop_monitor(self):
        p = self.monitor_proc
        if p is None:
            self.append_log("\nMonitor is not running.\n")
            return

        self.append_log("\n=== STOP MONITOR (CTRL+BREAK) ===\n")
        try:
            p.send_signal(subprocess.CTRL_BREAK_EVENT)
        except Exception as e:
            self.append_log(f"CTRL+BREAK send failed: {e}\n")

        try:
            p.wait(timeout=2)
            self.append_log("Monitor stopped.\n")
            self.monitor_proc = None
            return
        except Exception:
            pass

        self.append_log("Monitor did not stop, using taskkill /T /F...\n")
        try:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, text=True)
            self.append_log("Monitor killed.\n")
        except Exception as e:
            self.append_log(f"Taskkill failed: {e}\n")

        self.monitor_proc = None