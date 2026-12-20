"""NodeLang Server Resource Control (SRC).

Pure-Python (stdlib + tkinter) one-click desktop control panel for starting,
stopping, restarting, monitoring, and opening local NodeLang 3D Studio servers
without typing terminal commands. Mirrors the design in `src/src.figcraft`.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
import webbrowser
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from . import __version__

DEFAULT_CONFIG_PATH = Path.home() / ".nodelang" / "servers.json"
REPO_ROOT = Path(__file__).resolve().parent.parent
REPO_LOGO = REPO_ROOT / "logo" / "node-lang.png"

# Palette matching polished `src/src.figcraft` (100/100 design audit)
COLOR_BG = "#F5F6F8"
COLOR_SURFACE = "#FFFFFF"
COLOR_BORDER = "#E2E8F0"
COLOR_BORDER_STRONG = "#CBD5E1"
COLOR_TEXT = "#0F172A"
COLOR_TEXT_SUB = "#64748B"
COLOR_TEXT_MUTED = "#475569"
COLOR_AMBER = "#F59E0B"
COLOR_AMBER_HOVER = "#D97706"
COLOR_ORANGE = "#C2410C"
COLOR_ORANGE_HOVER = "#9A3412"
COLOR_ORANGE_TINT = "#FFF7ED"
COLOR_ORANGE_BORDER = "#FDBA74"
COLOR_RED = "#DC2626"
COLOR_RED_HOVER = "#B91C1C"
COLOR_GREEN_BG = "#DCFCE7"
COLOR_GREEN_TEXT = "#166534"
COLOR_GREEN_DOT = "#16A34A"
COLOR_STOPPED_BG = "#F1F5F9"
COLOR_STOPPED_TEXT = "#334155"
COLOR_STOPPED_DOT = "#64748B"
COLOR_BUSY_BG = "#FEF3C7"
COLOR_BUSY_TEXT = "#92400E"
COLOR_BUSY_DOT = "#D97706"
COLOR_DISABLED_BG = "#F8FAFC"
COLOR_DISABLED_FG = "#64748B"
COLOR_LOG_BG = "#0F172A"
COLOR_LOG_OK = "#4ADE80"
COLOR_LOG_ERR = "#F87171"
COLOR_LOG_INFO = "#CBD5E1"
COLOR_LOG_MUTED = "#94A3B8"


@dataclass
class ServerConfig:
    id: str
    name: str
    host: str = "127.0.0.1"
    port: int = 6969
    workspace: str = ""
    is_default: bool = False

    def display_address(self) -> str:
        host_disp = "localhost" if self.host in ("127.0.0.1", "::1") else self.host
        return f"{host_disp}:{self.port}"

    def url(self) -> str:
        return f"http://{self.host}:{self.port}"


@dataclass
class ServerStatus:
    running: bool = False
    pid: int | None = None
    state: str = "stopped"  # stopped | starting | running | stopping | restarting | error
    managed: bool = False
    last_error: str = ""
    version: str = ""


@dataclass
class LogEntry:
    timestamp: str
    level: str  # OK | INFO | ERR | WARN
    message: str


def probe_health(host: str, port: int, timeout: float = 0.6) -> dict[str, Any] | None:
    """Query `GET /api/health` on a NodeLang Studio server, or return None."""
    url = f"http://{host}:{port}/api/health"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, dict) and data.get("ok"):
                return data
    except Exception:
        return None
    return None


def _default_workspace() -> str:
    if (REPO_ROOT / "examples").is_dir():
        return str(REPO_ROOT)
    return str(Path.cwd())


def _is_port_valid(port: int) -> bool:
    return isinstance(port, int) and 1 <= port <= 65535


def _short_workspace(path_str: str) -> str:
    p = Path(path_str)
    name = p.name or path_str
    return name


class ServerManager:
    """Headless controller managing NodeLang Studio servers and persisted configs."""

    def __init__(
        self,
        config_path: Path | str | None = None,
        on_log: Callable[[LogEntry], None] | None = None,
    ) -> None:
        self.config_path = Path(config_path) if config_path is not None else DEFAULT_CONFIG_PATH
        self._on_log = on_log
        self._lock = threading.RLock()
        self.servers: list[ServerConfig] = []
        self.statuses: dict[str, ServerStatus] = {}
        self._procs: dict[str, subprocess.Popen[bytes]] = {}
        self.logs: list[LogEntry] = []
        self.load_configs()
        self.refresh_status()

    # ------------------------------------------------------------------ logs
    def _emit_log(self, level: str, message: str) -> LogEntry:
        entry = LogEntry(
            timestamp=datetime.now().strftime("%H:%M:%S"),
            level=level,
            message=message,
        )
        with self._lock:
            self.logs.append(entry)
            if len(self.logs) > 250:
                self.logs = self.logs[-250:]
        if self._on_log is not None:
            self._on_log(entry)
        return entry

    def clear_logs(self) -> None:
        with self._lock:
            self.logs.clear()

    # ---------------------------------------------------------------- config
    def load_configs(self) -> None:
        with self._lock:
            loaded: list[ServerConfig] = []
            if self.config_path.is_file():
                try:
                    raw = json.loads(self.config_path.read_text(encoding="utf-8"))
                    items = raw.get("servers", []) if isinstance(raw, dict) else []
                    for item in items:
                        if not isinstance(item, dict):
                            continue
                        cfg = ServerConfig(
                            id=str(item.get("id") or uuid.uuid4().hex[:8]),
                            name=str(item.get("name") or "NodeLang"),
                            host=str(item.get("host") or "127.0.0.1"),
                            port=int(item.get("port") or 6969),
                            workspace=str(item.get("workspace") or _default_workspace()),
                            is_default=bool(item.get("is_default", False)),
                        )
                        loaded.append(cfg)
                except Exception as exc:
                    self._emit_log("WARN", f"Failed to read {self.config_path.name}: {exc}")

            if not loaded:
                loaded.append(
                    ServerConfig(
                        id="default",
                        name="NodeLang",
                        host="127.0.0.1",
                        port=6969,
                        workspace=_default_workspace(),
                        is_default=True,
                    )
                )
                self.servers = loaded
                self.save_configs()
            else:
                self.servers = loaded

            for cfg in self.servers:
                self.statuses.setdefault(cfg.id, ServerStatus())

    def save_configs(self) -> None:
        with self._lock:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {"version": 1, "servers": [asdict(cfg) for cfg in self.servers]}
            self.config_path.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
                newline="\n",
            )

    def get_server(self, server_id: str) -> ServerConfig | None:
        with self._lock:
            for cfg in self.servers:
                if cfg.id == server_id:
                    return cfg
        return None

    def next_available_port(self, start: int = 6969) -> int:
        with self._lock:
            used = {cfg.port for cfg in self.servers}
        port = start
        while port in used and port < 65535:
            port += 1
        return port

    def add_server(self, name: str, host: str, port: int, workspace: str) -> ServerConfig:
        clean_name = name.strip()
        clean_host = host.strip() or "127.0.0.1"
        clean_ws = workspace.strip() or _default_workspace()
        if not clean_name:
            raise ValueError("Server name cannot be empty.")
        if not _is_port_valid(port):
            raise ValueError("Port must be an integer between 1 and 65535.")
        ws_path = Path(clean_ws).expanduser()
        if not ws_path.is_dir():
            raise ValueError(f"Workspace directory does not exist: {clean_ws}")

        with self._lock:
            for existing in self.servers:
                if existing.host == clean_host and existing.port == port:
                    raise ValueError(f"A server is already configured on {clean_host}:{port}.")
            cfg = ServerConfig(
                id=uuid.uuid4().hex[:8],
                name=clean_name,
                host=clean_host,
                port=port,
                workspace=str(ws_path.resolve()),
                is_default=False,
            )
            self.servers.append(cfg)
            self.statuses[cfg.id] = ServerStatus()
            self.save_configs()

        self._emit_log("INFO", f"{cfg.name} ({cfg.display_address()}) registered (Stopped)")
        return cfg

    def update_server(
        self,
        server_id: str,
        *,
        name: str | None = None,
        host: str | None = None,
        port: int | None = None,
        workspace: str | None = None,
    ) -> ServerConfig:
        with self._lock:
            cfg = self.get_server(server_id)
            if cfg is None:
                raise KeyError(f"Server not found: {server_id}")
            new_name = cfg.name if name is None else name.strip()
            new_host = cfg.host if host is None else (host.strip() or "127.0.0.1")
            new_port = cfg.port if port is None else int(port)
            new_ws = cfg.workspace if workspace is None else workspace.strip()
            if not new_name:
                raise ValueError("Server name cannot be empty.")
            if not _is_port_valid(new_port):
                raise ValueError("Port must be an integer between 1 and 65535.")
            ws_path = Path(new_ws).expanduser()
            if not ws_path.is_dir():
                raise ValueError(f"Workspace directory does not exist: {new_ws}")
            for other in self.servers:
                if other.id != server_id and other.host == new_host and other.port == new_port:
                    raise ValueError(f"Another server is already using {new_host}:{new_port}.")

            cfg.name = new_name
            cfg.host = new_host
            cfg.port = new_port
            cfg.workspace = str(ws_path.resolve())
            self.save_configs()

        self._emit_log("INFO", f"Updated {cfg.name} ({cfg.display_address()})")
        return cfg

    def remove_server(self, server_id: str) -> bool:
        cfg = self.get_server(server_id)
        if cfg is None:
            return False
        st = self.statuses.get(server_id)
        if st and st.running:
            self.stop_server(server_id)
        with self._lock:
            self.servers = [s for s in self.servers if s.id != server_id]
            self.statuses.pop(server_id, None)
            self._procs.pop(server_id, None)
            self.save_configs()
        self._emit_log("INFO", f"Removed {cfg.name} ({cfg.display_address()})")
        return True

    # ------------------------------------------------------------ lifecycle
    def _cleanup_exited_proc(self, server_id: str) -> subprocess.Popen[bytes] | None:
        proc = self._procs.get(server_id)
        if proc is not None and proc.poll() is not None:
            if proc.stderr is not None:
                try:
                    proc.stderr.close()
                except Exception:
                    pass
            self._procs.pop(server_id, None)
            return None
        return proc

    def refresh_status(self, server_id: str | None = None) -> dict[str, ServerStatus]:
        with self._lock:
            targets = [c for c in self.servers if server_id is None or c.id == server_id]
        for cfg in targets:
            health = probe_health(cfg.host, cfg.port, timeout=0.5)
            with self._lock:
                proc = self._cleanup_exited_proc(cfg.id)
                cur = self.statuses.setdefault(cfg.id, ServerStatus())
                if health is not None:
                    cur.running = True
                    cur.pid = int(health["pid"]) if health.get("pid") else (proc.pid if proc else None)
                    cur.state = "running"
                    cur.managed = proc is not None
                    cur.version = str(health.get("version") or "")
                    cur.last_error = ""
                else:
                    if cur.state not in ("starting", "restarting"):
                        cur.running = False
                        cur.pid = None
                        cur.state = "stopped"
                        cur.managed = False
        with self._lock:
            return dict(self.statuses)

    def start_server(self, server_id: str, timeout: float = 6.0) -> tuple[bool, str]:
        cfg = self.get_server(server_id)
        if cfg is None:
            return False, f"Server not found: {server_id}"

        health = probe_health(cfg.host, cfg.port, timeout=0.4)
        if health is not None:
            with self._lock:
                st = self.statuses.setdefault(cfg.id, ServerStatus())
                st.running = True
                st.pid = int(health["pid"]) if health.get("pid") else st.pid
                st.state = "running"
            msg = f"{cfg.name} is already running on {cfg.url()}"
            self._emit_log("INFO", msg)
            return True, msg

        with self._lock:
            st = self.statuses.setdefault(cfg.id, ServerStatus())
            st.state = "starting"
            st.last_error = ""

        cmd = [
            sys.executable,
            "-m",
            "nodelang",
            "server",
            "start",
            "--host",
            cfg.host,
            "--port",
            str(cfg.port),
            "--dir",
            cfg.workspace,
            "--no-open",
        ]
        kwargs: dict[str, Any] = {
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.PIPE,
            "cwd": str(REPO_ROOT) if (REPO_ROOT / "nodelang").is_dir() else cfg.workspace,
        }
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

        try:
            proc = subprocess.Popen(cmd, **kwargs)
        except Exception as exc:
            with self._lock:
                st = self.statuses.setdefault(cfg.id, ServerStatus())
                st.running = False
                st.state = "error"
                st.last_error = str(exc)
            msg = f"Failed to spawn {cfg.name}: {exc}"
            self._emit_log("ERR", msg)
            return False, msg

        with self._lock:
            self._procs[cfg.id] = proc

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                err_text = ""
                if proc.stderr is not None:
                    try:
                        err_text = proc.stderr.read().decode("utf-8", errors="replace").strip()
                    except Exception:
                        pass
                with self._lock:
                    self._procs.pop(cfg.id, None)
                    st = self.statuses.setdefault(cfg.id, ServerStatus())
                    st.running = False
                    st.pid = None
                    st.state = "error"
                    st.last_error = err_text or f"Exited with code {proc.returncode}"
                msg = f"{cfg.name} failed to start: {st.last_error}"
                self._emit_log("ERR", msg)
                return False, msg

            health = probe_health(cfg.host, cfg.port, timeout=0.35)
            if health is not None:
                pid = int(health["pid"]) if health.get("pid") else proc.pid
                with self._lock:
                    st = self.statuses.setdefault(cfg.id, ServerStatus())
                    st.running = True
                    st.pid = pid
                    st.state = "running"
                    st.managed = True
                    st.version = str(health.get("version") or "")
                    st.last_error = ""
                msg = f"{cfg.name} started on {cfg.url()} (PID {pid})"
                self._emit_log("OK", msg)
                return True, msg
            time.sleep(0.15)

        # Timed out waiting for /api/health
        with self._lock:
            st = self.statuses.setdefault(cfg.id, ServerStatus())
            st.running = False
            st.state = "error"
            st.last_error = f"Timed out after {timeout:.1f}s waiting for {cfg.url()}"
        self.stop_server(server_id, timeout=1.5)
        msg = f"{cfg.name} start timed out on {cfg.url()}"
        self._emit_log("ERR", msg)
        return False, msg

    def stop_server(self, server_id: str, timeout: float = 4.0) -> tuple[bool, str]:
        cfg = self.get_server(server_id)
        if cfg is None:
            return False, f"Server not found: {server_id}"

        with self._lock:
            st = self.statuses.setdefault(cfg.id, ServerStatus())
            was_running = st.running or (self._cleanup_exited_proc(cfg.id) is not None)
            if was_running:
                st.state = "stopping"

        try:
            req = urllib.request.Request(f"{cfg.url()}/api/shutdown", method="POST", data=b"{}")
            with urllib.request.urlopen(req, timeout=1.5):
                pass
        except Exception:
            pass

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                proc = self._cleanup_exited_proc(cfg.id)
            if proc is None and probe_health(cfg.host, cfg.port, timeout=0.25) is None:
                break
            time.sleep(0.12)

        with self._lock:
            proc = self._cleanup_exited_proc(cfg.id)
            if proc is not None:
                try:
                    proc.terminate()
                    proc.wait(timeout=1.5)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
                self._procs.pop(cfg.id, None)
            st = self.statuses.setdefault(cfg.id, ServerStatus())
            st.running = False
            st.pid = None
            st.state = "stopped"
            st.managed = False

        msg = f"{cfg.name} stopped ({cfg.display_address()})"
        self._emit_log("INFO", msg)
        return True, msg

    def restart_server(self, server_id: str, timeout: float = 6.0) -> tuple[bool, str]:
        cfg = self.get_server(server_id)
        if cfg is None:
            return False, f"Server not found: {server_id}"
        with self._lock:
            st = self.statuses.setdefault(cfg.id, ServerStatus())
            st.state = "restarting"
        self._emit_log("INFO", f"Restarting {cfg.name} ({cfg.display_address()})...")
        self.stop_server(server_id, timeout=4.0)
        time.sleep(0.15)
        return self.start_server(server_id, timeout=timeout)

    def start_all(self) -> None:
        with self._lock:
            ids = [c.id for c in self.servers]
        for sid in ids:
            st = self.statuses.get(sid)
            if not (st and st.running):
                self.start_server(sid)

    def stop_all(self) -> None:
        with self._lock:
            ids = [c.id for c in self.servers]
        for sid in ids:
            st = self.statuses.get(sid)
            if (st and st.running) or sid in self._procs:
                self.stop_server(sid)

    def managed_running_count(self) -> int:
        with self._lock:
            count = 0
            for sid in list(self._procs.keys()):
                if self._cleanup_exited_proc(sid) is not None:
                    count += 1
            return count

    def open_admin(self, server_id: str) -> str:
        cfg = self.get_server(server_id)
        if cfg is None:
            raise KeyError(f"Server not found: {server_id}")
        url = cfg.url()
        webbrowser.open(url)
        self._emit_log("INFO", f"Opened {cfg.name} Studio in browser: {url}")
        return url


# ------------------------------------------------------------------ Tkinter GUI
def _load_logo_photo(tk_mod: Any, size_hint: int = 32) -> Any:
    """Load `logo/node-lang.png` via pure-stdlib Tk PhotoImage with subsampling."""
    if not REPO_LOGO.is_file():
        return None
    try:
        full = tk_mod.PhotoImage(file=str(REPO_LOGO))
        factor = max(1, round(max(full.width(), full.height()) / max(1, size_hint)))
        return full.subsample(factor, factor) if factor > 1 else full
    except Exception:
        return None


def _make_flat_button(
    tk_mod: Any,
    parent: Any,
    text: str,
    command: Callable[[], None],
    *,
    bg: str,
    fg: str,
    hover_bg: str | None = None,
    border_color: str | None = None,
    font: tuple[Any, ...] = ("Segoe UI", 9, "bold"),
    padx: int = 12,
    pady: int = 6,
    state: str = "normal",
    cursor: str = "hand2",
) -> Any:
    btn = tk_mod.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=hover_bg or bg,
        activeforeground=fg,
        disabledforeground=COLOR_DISABLED_FG,
        relief="solid" if border_color else "flat",
        bd=1 if border_color else 0,
        highlightthickness=0,
        font=font,
        padx=padx,
        pady=pady,
        cursor=cursor if state == "normal" else "arrow",
        state=state,
    )
    if border_color:
        btn.configure(highlightbackground=border_color, highlightcolor=border_color, highlightthickness=1, bd=0)
    if hover_bg and state == "normal":
        btn.bind("<Enter>", lambda _e: btn.configure(bg=hover_bg) if str(btn["state"]) == "normal" else None)
        btn.bind("<Leave>", lambda _e: btn.configure(bg=bg) if str(btn["state"]) == "normal" else None)
    return btn


class SRCApp:
    """Tkinter desktop UI matching the polished `src/src.figcraft` layout."""

    def __init__(self, root: Any, manager: ServerManager | None = None) -> None:
        import tkinter as tk
        from tkinter import filedialog, messagebox

        self.tk = tk
        self.filedialog = filedialog
        self.messagebox = messagebox
        self.root = root
        self._closing = False
        self._poll_job: str | None = None
        self._busy_ids: set[str] = set()

        self.manager = manager or ServerManager(on_log=self._schedule_log_append)
        if manager is not None:
            self.manager._on_log = self._schedule_log_append

        self._logo_header = _load_logo_photo(tk, 28)
        self._logo_card = _load_logo_photo(tk, 32)
        self._logo_icon = _load_logo_photo(tk, 48)

        self._configure_window()
        self._build_layout()
        self._seed_initial_logs()
        self._render_cards()
        self._schedule_poll(300)

    def _configure_window(self) -> None:
        self.root.title("NodeLang — Server Resource Control")
        self.root.geometry("780x540")
        self.root.minsize(680, 440)
        self.root.configure(bg=COLOR_BG)
        if self._logo_icon is not None:
            try:
                self.root.iconphoto(True, self._logo_icon)
            except Exception:
                pass
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_layout(self) -> None:
        tk = self.tk

        # ── Header Bar ──────────────────────────────────────────────────
        header = tk.Frame(self.root, bg=COLOR_SURFACE, height=68, padx=24, pady=14)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        brand = tk.Frame(header, bg=COLOR_SURFACE)
        brand.pack(side="left", fill="y")

        logo_box = tk.Frame(
            brand,
            bg=COLOR_ORANGE_TINT,
            width=38,
            height=38,
            highlightbackground="#FED7AA",
            highlightthickness=1,
        )
        logo_box.pack(side="left", padx=(0, 12))
        logo_box.pack_propagate(False)
        if self._logo_header is not None:
            tk.Label(logo_box, image=self._logo_header, bg=COLOR_ORANGE_TINT).place(relx=0.5, rely=0.5, anchor="center")
        else:
            tk.Label(logo_box, text="N", font=("Segoe UI", 14, "bold"), bg=COLOR_ORANGE_TINT, fg=COLOR_ORANGE).place(
                relx=0.5, rely=0.5, anchor="center"
            )

        title_col = tk.Frame(brand, bg=COLOR_SURFACE)
        title_col.pack(side="left")
        tk.Label(
            title_col,
            text="Server Resource Control",
            font=("Segoe UI", 14, "bold"),
            bg=COLOR_SURFACE,
            fg=COLOR_TEXT,
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            title_col,
            text=f"NodeLang v{__version__} • One-Click Local Server Manager",
            font=("Segoe UI", 9),
            bg=COLOR_SURFACE,
            fg=COLOR_TEXT_SUB,
            anchor="w",
        ).pack(anchor="w")

        _make_flat_button(
            tk,
            header,
            "+  Add Server",
            self._open_add_dialog,
            bg=COLOR_AMBER,
            fg=COLOR_TEXT,
            hover_bg=COLOR_AMBER_HOVER,
            font=("Segoe UI", 9, "bold"),
            padx=14,
            pady=7,
        ).pack(side="right", pady=2)

        tk.Frame(self.root, bg=COLOR_BORDER, height=1).pack(fill="x", side="top")

        # ── Status & Bulk Controls Strip ────────────────────────────────
        strip = tk.Frame(self.root, bg=COLOR_BG, padx=24, pady=12)
        strip.pack(fill="x", side="top")

        pills = tk.Frame(strip, bg=COLOR_BG)
        pills.pack(side="left")
        self.lbl_running_pill = tk.Label(
            pills,
            text="● 0 Running",
            font=("Segoe UI", 9, "bold"),
            bg=COLOR_GREEN_BG,
            fg=COLOR_GREEN_TEXT,
            padx=10,
            pady=4,
        )
        self.lbl_running_pill.pack(side="left", padx=(0, 8))

        self.lbl_stopped_pill = tk.Label(
            pills,
            text="● 0 Stopped",
            font=("Segoe UI", 9, "bold"),
            bg=COLOR_BORDER,
            fg=COLOR_STOPPED_TEXT,
            padx=10,
            pady=4,
        )
        self.lbl_stopped_pill.pack(side="left")

        bulk = tk.Frame(strip, bg=COLOR_BG)
        bulk.pack(side="right")
        _make_flat_button(
            tk,
            bulk,
            "Start All",
            lambda: self._run_async(None, self.manager.start_all),
            bg=COLOR_SURFACE,
            fg=COLOR_TEXT,
            hover_bg="#F8FAFC",
            border_color=COLOR_BORDER_STRONG,
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=4,
        ).pack(side="left", padx=(0, 6))
        _make_flat_button(
            tk,
            bulk,
            "Stop All",
            lambda: self._run_async(None, self.manager.stop_all),
            bg=COLOR_SURFACE,
            fg=COLOR_TEXT,
            hover_bg="#F8FAFC",
            border_color=COLOR_BORDER_STRONG,
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=4,
        ).pack(side="left", padx=(0, 6))
        _make_flat_button(
            tk,
            bulk,
            "↻ Refresh",
            self._manual_refresh,
            bg=COLOR_SURFACE,
            fg=COLOR_STOPPED_TEXT,
            hover_bg="#F8FAFC",
            border_color=COLOR_BORDER_STRONG,
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=4,
        ).pack(side="left")

        # ── Activity Log Footer (packed before list so it stays docked) ─
        footer = tk.Frame(self.root, bg=COLOR_BG, padx=24, pady=16)
        footer.pack(fill="x", side="bottom")

        log_box = tk.Frame(footer, bg=COLOR_LOG_BG, padx=14, pady=10, height=130)
        log_box.pack(fill="x")
        log_box.pack_propagate(False)

        log_top = tk.Frame(log_box, bg=COLOR_LOG_BG)
        log_top.pack(fill="x", pady=(0, 6))
        tk.Label(
            log_top,
            text="ACTIVITY LOG",
            font=("Segoe UI", 8, "bold"),
            bg=COLOR_LOG_BG,
            fg=COLOR_LOG_MUTED,
        ).pack(side="left")
        clear_btn = tk.Label(
            log_top,
            text="Clear",
            font=("Segoe UI", 8),
            bg=COLOR_LOG_BG,
            fg=COLOR_LOG_MUTED,
            cursor="hand2",
        )
        clear_btn.pack(side="right")
        clear_btn.bind("<Button-1>", lambda _e: self._clear_logs())

        self.log_text = tk.Text(
            log_box,
            bg=COLOR_LOG_BG,
            fg=COLOR_LOG_INFO,
            font=("Consolas", 9),
            bd=0,
            highlightthickness=0,
            wrap="word",
            state="disabled",
            height=5,
        )
        self.log_text.pack(fill="both", expand=True)
        self.log_text.tag_configure("OK", foreground=COLOR_LOG_OK)
        self.log_text.tag_configure("ERR", foreground=COLOR_LOG_ERR)
        self.log_text.tag_configure("WARN", foreground=COLOR_AMBER)
        self.log_text.tag_configure("INFO", foreground=COLOR_LOG_INFO)
        self.log_text.tag_configure("TIME", foreground=COLOR_LOG_MUTED)

        # ── Scrollable Server Cards Container ───────────────────────────
        list_outer = tk.Frame(self.root, bg=COLOR_BG, padx=24)
        list_outer.pack(fill="both", expand=True, side="top")

        self.canvas = tk.Canvas(list_outer, bg=COLOR_BG, bd=0, highlightthickness=0)
        self.scrollbar = tk.Scrollbar(list_outer, orient="vertical", command=self.canvas.yview)
        self.cards_frame = tk.Frame(self.canvas, bg=COLOR_BG)
        self.cards_frame.bind(
            "<Configure>",
            lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self._canvas_window = self.canvas.create_window((0, 0), window=self.cards_frame, anchor="nw")
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfigure(self._canvas_window, width=e.width),
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

    def _seed_initial_logs(self) -> None:
        if not self.manager.logs:
            self.manager._emit_log(
                "INFO",
                f"SRC ready — {len(self.manager.servers)} server(s) configured ({self.manager.config_path})",
            )
        else:
            for entry in self.manager.logs:
                self._append_log_widget(entry)

    def _schedule_log_append(self, entry: LogEntry) -> None:
        if self._closing:
            return
        try:
            self.root.after(0, lambda e=entry: self._append_log_widget(e))
        except Exception:
            pass

    def _append_log_widget(self, entry: LogEntry) -> None:
        if self._closing:
            return
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"[{entry.timestamp}] ", "TIME")
        self.log_text.insert("end", f"[{entry.level:<4}] ", entry.level)
        self.log_text.insert("end", f"{entry.message}\n", entry.level if entry.level in ("OK", "ERR") else "INFO")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _clear_logs(self) -> None:
        self.manager.clear_logs()
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def _render_cards(self) -> None:
        if self._closing:
            return
        tk = self.tk
        for child in self.cards_frame.winfo_children():
            child.destroy()

        running_count = 0
        stopped_count = 0
        for cfg in self.manager.servers:
            st = self.manager.statuses.get(cfg.id, ServerStatus())
            if st.running:
                running_count += 1
            else:
                stopped_count += 1
            self._build_server_card(cfg, st)

        self.lbl_running_pill.configure(text=f"● {running_count} Running")
        self.lbl_stopped_pill.configure(text=f"● {stopped_count} Stopped")

    def _build_server_card(self, cfg: ServerConfig, st: ServerStatus) -> None:
        tk = self.tk
        is_busy = cfg.id in self._busy_ids or st.state in ("starting", "stopping", "restarting")

        card = tk.Frame(
            self.cards_frame,
            bg=COLOR_SURFACE,
            padx=16,
            pady=14,
            highlightbackground=COLOR_BORDER,
            highlightthickness=1,
        )
        card.pack(fill="x", pady=(0, 10))

        # Left logo badge
        logo_bg = COLOR_ORANGE_TINT if st.running else COLOR_STOPPED_BG
        logo_bd = "#FED7AA" if st.running else COLOR_BORDER
        logo_box = tk.Frame(
            card,
            bg=logo_bg,
            width=46,
            height=46,
            highlightbackground=logo_bd,
            highlightthickness=1,
        )
        logo_box.pack(side="left", padx=(0, 14))
        logo_box.pack_propagate(False)
        if self._logo_card is not None:
            tk.Label(logo_box, image=self._logo_card, bg=logo_bg).place(relx=0.5, rely=0.5, anchor="center")
        else:
            tk.Label(logo_box, text="N", font=("Segoe UI", 16, "bold"), bg=logo_bg, fg=COLOR_ORANGE).place(
                relx=0.5, rely=0.5, anchor="center"
            )

        # Right action buttons (pack first so middle info gets remaining width)
        actions = tk.Frame(card, bg=COLOR_SURFACE)
        actions.pack(side="right")

        if st.running:
            _make_flat_button(
                tk,
                actions,
                "■ Stop",
                lambda sid=cfg.id: self._run_async(sid, lambda: self.manager.stop_server(sid)),
                bg=COLOR_RED if not is_busy else COLOR_DISABLED_BG,
                fg="#FFFFFF" if not is_busy else COLOR_DISABLED_FG,
                hover_bg=COLOR_RED_HOVER,
                state="disabled" if is_busy else "normal",
                padx=12,
                pady=6,
            ).pack(side="left", padx=(0, 6))
        else:
            _make_flat_button(
                tk,
                actions,
                "▶ Start",
                lambda sid=cfg.id: self._run_async(sid, lambda: self.manager.start_server(sid)),
                bg=COLOR_ORANGE if not is_busy else COLOR_DISABLED_BG,
                fg="#FFFFFF" if not is_busy else COLOR_DISABLED_FG,
                hover_bg=COLOR_ORANGE_HOVER,
                state="disabled" if is_busy else "normal",
                padx=13,
                pady=6,
            ).pack(side="left", padx=(0, 6))

        restart_enabled = st.running and not is_busy
        _make_flat_button(
            tk,
            actions,
            "↻ Restart",
            lambda sid=cfg.id: self._run_async(sid, lambda: self.manager.restart_server(sid)),
            bg=COLOR_SURFACE if restart_enabled else COLOR_DISABLED_BG,
            fg=COLOR_TEXT if restart_enabled else COLOR_DISABLED_FG,
            hover_bg="#F8FAFC",
            border_color=COLOR_BORDER_STRONG if restart_enabled else COLOR_BORDER,
            state="normal" if restart_enabled else "disabled",
            padx=10,
            pady=6,
        ).pack(side="left", padx=(0, 6))

        admin_enabled = st.running and not is_busy
        _make_flat_button(
            tk,
            actions,
            "Admin ↗",
            lambda sid=cfg.id: self.manager.open_admin(sid),
            bg=COLOR_ORANGE_TINT if admin_enabled else COLOR_DISABLED_BG,
            fg=COLOR_ORANGE if admin_enabled else COLOR_DISABLED_FG,
            hover_bg="#FFEDD5",
            border_color=COLOR_ORANGE_BORDER if admin_enabled else COLOR_BORDER,
            state="normal" if admin_enabled else "disabled",
            padx=10,
            pady=6,
        ).pack(side="left", padx=(0, 6))

        # Subtle edit & delete controls
        _make_flat_button(
            tk,
            actions,
            "⚙",
            lambda c=cfg: self._open_edit_dialog(c),
            bg=COLOR_SURFACE,
            fg=COLOR_TEXT_SUB,
            hover_bg="#F1F5F9",
            font=("Segoe UI", 10),
            padx=5,
            pady=5,
        ).pack(side="left", padx=(0, 2))
        if not cfg.is_default:
            _make_flat_button(
                tk,
                actions,
                "×",
                lambda c=cfg: self._confirm_remove(c),
                bg=COLOR_SURFACE,
                fg=COLOR_TEXT_SUB,
                hover_bg="#FEE2E2",
                font=("Segoe UI", 11, "bold"),
                padx=6,
                pady=3,
            ).pack(side="left")

        # Middle info column
        info = tk.Frame(card, bg=COLOR_SURFACE)
        info.pack(side="left", fill="x", expand=True)

        row_top = tk.Frame(info, bg=COLOR_SURFACE)
        row_top.pack(anchor="w")
        tk.Label(
            row_top,
            text=cfg.name,
            font=("Segoe UI", 11, "bold"),
            bg=COLOR_SURFACE,
            fg=COLOR_TEXT,
        ).pack(side="left", padx=(0, 8))

        if st.state in ("starting", "stopping", "restarting"):
            p_bg, p_fg, p_txt = COLOR_BUSY_BG, COLOR_BUSY_TEXT, f"● {st.state.capitalize()}..."
        elif st.state == "error":
            p_bg, p_fg, p_txt = "#FEE2E2", "#991B1B", "● Error"
        elif st.running:
            p_bg, p_fg, p_txt = COLOR_GREEN_BG, COLOR_GREEN_TEXT, "● Running"
        else:
            p_bg, p_fg, p_txt = COLOR_STOPPED_BG, COLOR_STOPPED_TEXT, "● Stopped"

        tk.Label(
            row_top,
            text=p_txt,
            font=("Segoe UI", 8, "bold"),
            bg=p_bg,
            fg=p_fg,
            padx=8,
            pady=2,
        ).pack(side="left", padx=(0, 8))

        if st.running and st.pid:
            tk.Label(
                row_top,
                text=f"PID {st.pid}",
                font=("Consolas", 8),
                bg=COLOR_SURFACE,
                fg=COLOR_TEXT_SUB,
            ).pack(side="left")

        row_meta = tk.Frame(info, bg=COLOR_SURFACE)
        row_meta.pack(anchor="w", pady=(4, 0))
        tk.Label(
            row_meta,
            text="Server Port:",
            font=("Segoe UI", 9),
            bg=COLOR_SURFACE,
            fg=COLOR_TEXT_SUB,
        ).pack(side="left", padx=(0, 5))
        tk.Label(
            row_meta,
            text=cfg.display_address(),
            font=("Consolas", 9, "bold"),
            bg=COLOR_SURFACE,
            fg=COLOR_TEXT,
        ).pack(side="left", padx=(0, 6))
        tk.Label(
            row_meta,
            text=f"• {_short_workspace(cfg.workspace)}",
            font=("Segoe UI", 9),
            bg=COLOR_SURFACE,
            fg=COLOR_TEXT_SUB,
        ).pack(side="left")

    # ------------------------------------------------------------- async ops
    def _run_async(self, server_id: str | None, fn: Callable[[], Any]) -> None:
        if server_id is not None:
            self._busy_ids.add(server_id)
        else:
            self._busy_ids.update(c.id for c in self.manager.servers)
        self._render_cards()

        def worker() -> None:
            try:
                fn()
            finally:
                self.manager.refresh_status()
                if not self._closing:
                    try:
                        self.root.after(0, lambda sid=server_id: self._finish_async(sid))
                    except Exception:
                        pass

        threading.Thread(target=worker, daemon=True).start()

    def _finish_async(self, server_id: str | None) -> None:
        if server_id is not None:
            self._busy_ids.discard(server_id)
        else:
            self._busy_ids.clear()
        self._render_cards()

    def _manual_refresh(self) -> None:
        def worker() -> None:
            self.manager.refresh_status()
            if not self._closing:
                try:
                    self.root.after(0, self._render_cards)
                except Exception:
                    pass

        threading.Thread(target=worker, daemon=True).start()

    def _schedule_poll(self, delay_ms: int = 2000) -> None:
        if self._closing:
            return
        self._poll_job = self.root.after(delay_ms, self._poll_tick)

    def _poll_tick(self) -> None:
        if self._closing:
            return

        def worker() -> None:
            self.manager.refresh_status()
            if not self._closing:
                try:
                    self.root.after(0, self._render_cards)
                except Exception:
                    pass

        if not self._busy_ids:
            threading.Thread(target=worker, daemon=True).start()
        self._schedule_poll(2000)

    # --------------------------------------------------------------- dialogs
    def _open_add_dialog(self) -> None:
        self._open_server_dialog(editing=None)

    def _open_edit_dialog(self, cfg: ServerConfig) -> None:
        self._open_server_dialog(editing=cfg)

    def _open_server_dialog(self, editing: ServerConfig | None) -> None:
        tk = self.tk
        dlg = tk.Toplevel(self.root)
        dlg.title("Edit Server" if editing else "Add Server")
        dlg.configure(bg=COLOR_SURFACE)
        dlg.resizable(False, False)
        dlg.transient(self.root)
        dlg.grab_set()

        form = tk.Frame(dlg, bg=COLOR_SURFACE, padx=20, pady=16)
        form.pack(fill="both", expand=True)

        tk.Label(
            form,
            text="Edit Server Configuration" if editing else "Add NodeLang Server",
            font=("Segoe UI", 11, "bold"),
            bg=COLOR_SURFACE,
            fg=COLOR_TEXT,
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 12))

        name_var = tk.StringVar(value=editing.name if editing else "NodeLang Preview")
        host_var = tk.StringVar(value=editing.host if editing else "127.0.0.1")
        port_var = tk.StringVar(
            value=str(editing.port) if editing else str(self.manager.next_available_port(6969))
        )
        ws_var = tk.StringVar(value=editing.workspace if editing else _default_workspace())

        def add_row(r: int, label: str, var: Any, width: int = 34) -> Any:
            tk.Label(form, text=label, font=("Segoe UI", 9), bg=COLOR_SURFACE, fg=COLOR_TEXT_MUTED).grid(
                row=r, column=0, sticky="w", pady=5, padx=(0, 10)
            )
            entry = tk.Entry(
                form,
                textvariable=var,
                font=("Consolas", 9),
                width=width,
                relief="solid",
                bd=1,
            )
            entry.grid(row=r, column=1, sticky="ew", pady=5)
            return entry

        add_row(1, "Name", name_var)
        add_row(2, "Host", host_var)
        add_row(3, "Port", port_var, width=12)
        add_row(4, "Workspace", ws_var)

        def browse() -> None:
            chosen = self.filedialog.askdirectory(initialdir=ws_var.get() or str(Path.cwd()), parent=dlg)
            if chosen:
                ws_var.set(chosen)

        _make_flat_button(
            tk,
            form,
            "Browse...",
            browse,
            bg=COLOR_STOPPED_BG,
            fg=COLOR_TEXT,
            hover_bg=COLOR_BORDER,
            font=("Segoe UI", 8, "bold"),
            padx=8,
            pady=3,
        ).grid(row=4, column=2, padx=(6, 0), pady=5)

        btn_row = tk.Frame(form, bg=COLOR_SURFACE)
        btn_row.grid(row=5, column=0, columnspan=3, sticky="e", pady=(14, 0))

        def on_save() -> None:
            try:
                port_int = int(port_var.get().strip())
                if editing is None:
                    self.manager.add_server(name_var.get(), host_var.get(), port_int, ws_var.get())
                else:
                    self.manager.update_server(
                        editing.id,
                        name=name_var.get(),
                        host=host_var.get(),
                        port=port_int,
                        workspace=ws_var.get(),
                    )
            except Exception as exc:
                self.messagebox.showerror("Invalid Configuration", str(exc), parent=dlg)
                return
            dlg.destroy()
            self._render_cards()

        _make_flat_button(
            tk,
            btn_row,
            "Cancel",
            dlg.destroy,
            bg=COLOR_SURFACE,
            fg=COLOR_TEXT_MUTED,
            hover_bg=COLOR_STOPPED_BG,
            border_color=COLOR_BORDER_STRONG,
            padx=12,
            pady=5,
        ).pack(side="left", padx=(0, 8))
        _make_flat_button(
            tk,
            btn_row,
            "Save" if editing else "Add Server",
            on_save,
            bg=COLOR_ORANGE,
            fg="#FFFFFF",
            hover_bg=COLOR_ORANGE_HOVER,
            padx=14,
            pady=5,
        ).pack(side="left")

        dlg.bind("<Return>", lambda _e: on_save())
        dlg.bind("<Escape>", lambda _e: dlg.destroy())

    def _confirm_remove(self, cfg: ServerConfig) -> None:
        if self.messagebox.askyesno(
            "Remove Server",
            f"Remove '{cfg.name}' ({cfg.display_address()}) from Server Resource Control?",
            parent=self.root,
        ):
            self._run_async(cfg.id, lambda: self.manager.remove_server(cfg.id))

    def _on_close(self) -> None:
        running = self.manager.managed_running_count()
        if running > 0:
            choice = self.messagebox.askyesnocancel(
                "Servers Still Running",
                f"{running} managed server(s) are still running.\n\n"
                "Yes: Stop all managed servers and exit\n"
                "No: Keep servers running in background and exit\n"
                "Cancel: Stay open",
                parent=self.root,
            )
            if choice is None:
                return
            if choice is True:
                self.manager.stop_all()

        self._closing = True
        if self._poll_job is not None:
            try:
                self.root.after_cancel(self._poll_job)
            except Exception:
                pass
        self.root.destroy()


def launch_src_gui(config_path: Path | str | None = None) -> int:
    """Launch the NodeLang Server Resource Control desktop window."""
    try:
        import tkinter as tk
    except ImportError as exc:
        print(f"Error: tkinter is required for NodeLang SRC GUI: {exc}", file=sys.stderr)
        return 1

    root = tk.Tk()
    manager = ServerManager(config_path=config_path)
    SRCApp(root, manager=manager)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(launch_src_gui())
