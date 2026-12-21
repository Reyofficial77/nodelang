"""NodeLang Server Resource Control (SRC) — Classic Control Panel Edition.

Pure-Python (stdlib + tkinter) universal one-click local server manager.
Supports NodeLang 3D Studio as well as Node.js, Vite.js, Python, or any
custom server start command, with customizable names and logos.
Styled in the classic XAMPP Control Panel utility aesthetic matching
`src/src.figcraft`.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
import webbrowser
import zlib
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from . import __version__

DEFAULT_CONFIG_PATH = Path.home() / ".nodelang" / "servers.json"
REPO_ROOT = Path(__file__).resolve().parent.parent
REPO_LOGO = REPO_ROOT / "logo" / "node-lang.png"

SERVER_TYPES: tuple[str, ...] = ("nodelang", "noderust", "nodejs", "vite", "custom")

TYPE_LABELS: dict[str, str] = {
    "nodelang": "NodeLang",
    "noderust": "Node Rust",
    "nodejs": "Node.js",
    "vite": "Vite.js",
    "custom": "Custom",
}

SERVER_PRESETS: dict[str, dict[str, Any]] = {
    "nodelang": {
        "name": "NodeLang",
        "host": "127.0.0.1",
        "port": 6969,
        "start_command": "",
    },
    "noderust": {
        "name": "Node Rust",
        "host": "127.0.0.1",
        "port": 7070,
        "start_command": "node-rust studio --host 127.0.0.1 --port 7070",
    },
    "nodejs": {
        "name": "Node.js API",
        "host": "127.0.0.1",
        "port": 3000,
        "start_command": "node server.js",
    },
    "vite": {
        "name": "Vite Frontend",
        "host": "127.0.0.1",
        "port": 5173,
        "start_command": "npm run dev -- --port 5173",
    },
    "custom": {
        "name": "Custom HTTP",
        "host": "127.0.0.1",
        "port": 8000,
        "start_command": "python -m http.server 8000",
    },
}

# Classic XAMPP Control Panel v3.3.0 palette
WIN_BG = "#F0F0F0"
WIN_WHITE = "#FFFFFF"
WIN_GROUP_BORDER = "#DCDCDC"
WIN_BTN = "#FBFBFB"
WIN_BTN_HOVER = "#E5F1FB"
WIN_BTN_DISABLED = "#F5F5F5"
WIN_BTN_BORDER = "#ADADAD"
WIN_BTN_DISABLED_BORDER = "#D4D4D4"
WIN_TEXT = "#111111"
WIN_TEXT_MUTED = "#666666"
WIN_DISABLED_FG = "#8C8C8C"
WIN_RUNNING_BG = "#B8F5B8"
WIN_BUSY_BG = "#FFF4CC"
WIN_ERR_BG = "#FADBD8"
WIN_LOG_BG = "#FFFFFF"
WIN_LOG_BORDER = "#A0A0A0"
WIN_LOG_TIME = "#666666"
WIN_LOG_SRC = "#0033CC"
WIN_LOG_TEXT = "#111111"
WIN_LOG_ERR = "#B91C1C"
WIN_LOG_WARN = "#9A3412"


@dataclass
class ServerConfig:
    id: str
    name: str
    host: str = "127.0.0.1"
    port: int = 6969
    workspace: str = ""
    is_default: bool = False
    server_type: str = "nodelang"
    start_command: str = ""
    logo_path: str = ""

    def display_address(self) -> str:
        if self.port <= 0:
            return ""
        host_disp = "localhost" if self.host in ("127.0.0.1", "::1") else self.host
        return f"{host_disp}:{self.port}"

    def display_port(self) -> str:
        return str(self.port) if self.port > 0 else ""

    def url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def effective_command(self) -> str:
        cmd = self.start_command.strip()
        if cmd:
            return cmd
        return f"nodelang server start --host {self.host} --port {self.port}"

    def type_label(self) -> str:
        return TYPE_LABELS.get(self.server_type, self.server_type.capitalize() or "Custom")

    def monogram(self) -> str:
        if self.server_type == "nodelang":
            return "ND"
        if self.server_type == "noderust":
            return "NR"
        if self.server_type == "nodejs":
            return "JS"
        if self.server_type == "vite":
            return "VT"
        letters = "".join(ch for ch in self.name.upper() if ch.isalnum())
        return letters[:2] or "SV"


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
    source: str = "main"


def probe_health(host: str, port: int, timeout: float = 0.6) -> dict[str, Any] | None:
    """Query `GET /api/health` on a NodeLang Studio server, or return None."""
    if port <= 0:
        return None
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


def probe_tcp_port(host: str, port: int, timeout: float = 0.35) -> bool:
    """Return True if a TCP listener accepts connections on (host, port)."""
    if port <= 0:
        return False
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _default_workspace() -> str:
    if (REPO_ROOT / "examples").is_dir():
        return str(REPO_ROOT)
    return str(Path.cwd())


def _is_port_valid(port: int) -> bool:
    return isinstance(port, int) and 0 <= port <= 65535


def _close_proc_pipes(proc: subprocess.Popen[bytes]) -> None:
    for pipe in (proc.stdout, proc.stderr):
        if pipe is not None:
            try:
                pipe.close()
            except Exception:
                pass


def _kill_process_tree(proc: subprocess.Popen[bytes]) -> None:
    """Terminate a managed process and any spawned child processes (npm/vite/node)."""
    if proc.poll() is not None:
        _close_proc_pipes(proc)
        return
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=4.0,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
                check=False,
            )
        except Exception:
            try:
                proc.terminate()
            except Exception:
                pass
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except Exception:
            try:
                proc.terminate()
            except Exception:
                pass
        try:
            proc.wait(timeout=1.5)
        except Exception:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
    try:
        proc.wait(timeout=1.5)
    except Exception:
        pass
    _close_proc_pipes(proc)


class ServerManager:
    """Headless controller managing NodeLang and custom command-based servers."""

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
    def _emit_log(self, level: str, message: str, *, source: str = "main") -> LogEntry:
        ts = datetime.now().strftime("%I:%M:%S %p").lstrip("0") or datetime.now().strftime("%I:%M:%S %p")
        entry = LogEntry(timestamp=ts, level=level, message=message, source=source)
        with self._lock:
            self.logs.append(entry)
            if len(self.logs) > 300:
                self.logs = self.logs[-300:]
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
                        s_type = str(item.get("server_type") or "nodelang").strip().lower()
                        if s_type not in SERVER_TYPES:
                            s_type = "custom"
                        cfg = ServerConfig(
                            id=str(item.get("id") or uuid.uuid4().hex[:8]),
                            name=str(item.get("name") or "NodeLang"),
                            host=str(item.get("host") or "127.0.0.1"),
                            port=int(item.get("port") if item.get("port") is not None else 6969),
                            workspace=str(item.get("workspace") or _default_workspace()),
                            is_default=bool(item.get("is_default", False)),
                            server_type=s_type,
                            start_command=str(item.get("start_command") or ""),
                            logo_path=str(item.get("logo_path") or ""),
                        )
                        loaded.append(cfg)
                except Exception as exc:
                    self._emit_log("WARN", f"Failed to read {self.config_path.name}: {exc}")

            if not loaded:
                default_host = "127.0.0.1"
                default_port = 6969
                default_ws = _default_workspace()
                if self.config_path == DEFAULT_CONFIG_PATH:
                    try:
                        from .config import load_user_config

                        user_cfg = load_user_config()
                        default_host = str(user_cfg["host"])
                        default_port = int(user_cfg["port"])
                        ws_candidate = str(user_cfg.get("workspace") or "").strip()
                        if ws_candidate and Path(ws_candidate).expanduser().is_dir():
                            default_ws = str(Path(ws_candidate).expanduser().resolve())
                    except Exception:
                        pass
                loaded.append(
                    ServerConfig(
                        id="default",
                        name="NodeLang",
                        host=default_host,
                        port=default_port,
                        workspace=default_ws,
                        is_default=True,
                        server_type="nodelang",
                        start_command="",
                        logo_path="",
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
            payload = {"version": 2, "servers": [asdict(cfg) for cfg in self.servers]}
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
            used = {cfg.port for cfg in self.servers if cfg.port > 0}
        port = start
        while port in used and port < 65535:
            port += 1
        return port

    def _validate_logo(self, logo_path: str) -> str:
        clean = logo_path.strip()
        if not clean:
            return ""
        p = Path(clean).expanduser()
        if not p.is_file():
            raise ValueError(f"Logo file does not exist: {clean}")
        return str(p.resolve())

    def add_server(
        self,
        name: str,
        host: str,
        port: int,
        workspace: str,
        *,
        server_type: str = "nodelang",
        start_command: str = "",
        logo_path: str = "",
    ) -> ServerConfig:
        clean_name = name.strip()
        clean_host = host.strip() or "127.0.0.1"
        clean_ws = workspace.strip() or _default_workspace()
        clean_type = server_type.strip().lower() or "custom"
        if clean_type not in SERVER_TYPES:
            clean_type = "custom"
        clean_cmd = start_command.strip()
        if not clean_name:
            raise ValueError("Server name cannot be empty.")
        if not _is_port_valid(port):
            raise ValueError("Port must be an integer between 0 and 65535 (0 = no port).")
        if clean_type != "nodelang" and not clean_cmd:
            raise ValueError("Start command is required for Node.js, Vite.js, and custom servers.")
        ws_path = Path(clean_ws).expanduser()
        if not ws_path.is_dir():
            raise ValueError(f"Workspace directory does not exist: {clean_ws}")
        clean_logo = self._validate_logo(logo_path)

        with self._lock:
            if port > 0:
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
                server_type=clean_type,
                start_command=clean_cmd,
                logo_path=clean_logo,
            )
            self.servers.append(cfg)
            self.statuses[cfg.id] = ServerStatus()
            self.save_configs()

        self._emit_log("INFO", f"Registered module ({cfg.display_address() or 'no port'})", source=cfg.name)
        return cfg

    def update_server(
        self,
        server_id: str,
        *,
        name: str | None = None,
        host: str | None = None,
        port: int | None = None,
        workspace: str | None = None,
        server_type: str | None = None,
        start_command: str | None = None,
        logo_path: str | None = None,
    ) -> ServerConfig:
        with self._lock:
            cfg = self.get_server(server_id)
            if cfg is None:
                raise KeyError(f"Server not found: {server_id}")
            new_name = cfg.name if name is None else name.strip()
            new_host = cfg.host if host is None else (host.strip() or "127.0.0.1")
            new_port = cfg.port if port is None else int(port)
            new_ws = cfg.workspace if workspace is None else workspace.strip()
            new_type = cfg.server_type if server_type is None else (server_type.strip().lower() or "custom")
            if new_type not in SERVER_TYPES:
                new_type = "custom"
            new_cmd = cfg.start_command if start_command is None else start_command.strip()
            new_logo = cfg.logo_path if logo_path is None else self._validate_logo(logo_path)

            if not new_name:
                raise ValueError("Server name cannot be empty.")
            if not _is_port_valid(new_port):
                raise ValueError("Port must be an integer between 0 and 65535 (0 = no port).")
            if new_type != "nodelang" and not new_cmd:
                raise ValueError("Start command is required for Node.js, Vite.js, and custom servers.")
            ws_path = Path(new_ws).expanduser()
            if not ws_path.is_dir():
                raise ValueError(f"Workspace directory does not exist: {new_ws}")
            if new_port > 0:
                for other in self.servers:
                    if other.id != server_id and other.host == new_host and other.port == new_port:
                        raise ValueError(f"Another server is already using {new_host}:{new_port}.")

            cfg.name = new_name
            cfg.host = new_host
            cfg.port = new_port
            cfg.workspace = str(ws_path.resolve())
            cfg.server_type = new_type
            cfg.start_command = new_cmd
            cfg.logo_path = new_logo
            self.save_configs()

        self._emit_log("INFO", f"Configuration updated ({cfg.display_address() or 'no port'})", source=cfg.name)
        return cfg

    def remove_server(self, server_id: str) -> bool:
        cfg = self.get_server(server_id)
        if cfg is None:
            return False
        st = self.statuses.get(server_id)
        if (st and st.running) or server_id in self._procs:
            self.stop_server(server_id)
        with self._lock:
            self.servers = [s for s in self.servers if s.id != server_id]
            self.statuses.pop(server_id, None)
            self._procs.pop(server_id, None)
            self.save_configs()
        self._emit_log("INFO", "Module removed", source=cfg.name)
        return True

    # ------------------------------------------------------------ lifecycle
    def _cleanup_exited_proc(self, server_id: str) -> subprocess.Popen[bytes] | None:
        proc = self._procs.get(server_id)
        if proc is not None and proc.poll() is not None:
            _close_proc_pipes(proc)
            self._procs.pop(server_id, None)
            return None
        return proc

    def _is_builtin_nodelang(self, cfg: ServerConfig) -> bool:
        return cfg.server_type == "nodelang" and not cfg.start_command.strip()

    def _stream_output(self, cfg_name: str, proc: subprocess.Popen[bytes]) -> None:
        stream = proc.stdout
        if stream is None:
            return
        try:
            for raw in iter(stream.readline, b""):
                line = raw.decode("utf-8", errors="replace").strip()
                if line:
                    self._emit_log("INFO", line[:240], source=cfg_name)
        except Exception:
            pass
        finally:
            try:
                stream.close()
            except Exception:
                pass

    def refresh_status(self, server_id: str | None = None) -> dict[str, ServerStatus]:
        with self._lock:
            targets = [c for c in self.servers if server_id is None or c.id == server_id]
        for cfg in targets:
            if self._is_builtin_nodelang(cfg):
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
                    elif cur.state not in ("starting", "restarting"):
                        cur.running = False
                        cur.pid = None
                        cur.state = "stopped"
                        cur.managed = False
            else:
                port_open = cfg.port > 0 and probe_tcp_port(cfg.host, cfg.port, timeout=0.25)
                with self._lock:
                    proc = self._cleanup_exited_proc(cfg.id)
                    cur = self.statuses.setdefault(cfg.id, ServerStatus())
                    if proc is not None or port_open:
                        cur.running = True
                        cur.pid = proc.pid if proc is not None else cur.pid
                        if cur.state not in ("starting", "restarting", "stopping"):
                            cur.state = "running"
                        cur.managed = proc is not None
                        cur.last_error = ""
                    elif cur.state not in ("starting", "restarting"):
                        cur.running = False
                        cur.pid = None
                        cur.state = "stopped"
                        cur.managed = False
        with self._lock:
            return dict(self.statuses)

    def start_server(self, server_id: str, timeout: float = 8.0) -> tuple[bool, str]:
        cfg = self.get_server(server_id)
        if cfg is None:
            return False, f"Server not found: {server_id}"
        self._emit_log("INFO", f"Attempting to start {cfg.name} app...", source=cfg.name)
        if self._is_builtin_nodelang(cfg):
            return self._start_builtin_nodelang(cfg, timeout=timeout)
        return self._start_custom_command(cfg, timeout=timeout)

    def _start_builtin_nodelang(self, cfg: ServerConfig, timeout: float = 8.0) -> tuple[bool, str]:
        health = probe_health(cfg.host, cfg.port, timeout=0.4)
        if health is not None:
            with self._lock:
                st = self.statuses.setdefault(cfg.id, ServerStatus())
                st.running = True
                st.pid = int(health["pid"]) if health.get("pid") else st.pid
                st.state = "running"
            msg = f"Status change detected: running (port {cfg.port})"
            self._emit_log("OK", msg, source=cfg.name)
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
            msg = f"Error: failed to start ({exc})"
            self._emit_log("ERR", msg, source=cfg.name)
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
                _close_proc_pipes(proc)
                with self._lock:
                    self._procs.pop(cfg.id, None)
                    st = self.statuses.setdefault(cfg.id, ServerStatus())
                    st.running = False
                    st.pid = None
                    st.state = "error"
                    st.last_error = err_text or f"Exited with code {proc.returncode}"
                msg = f"Error: {st.last_error}"
                self._emit_log("ERR", msg, source=cfg.name)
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
                msg = f"Status change detected: running (PID {pid}, port {cfg.port})"
                self._emit_log("OK", msg, source=cfg.name)
                return True, msg
            time.sleep(0.15)

        with self._lock:
            st = self.statuses.setdefault(cfg.id, ServerStatus())
            st.running = False
            st.state = "error"
            st.last_error = f"Timed out after {timeout:.1f}s waiting for {cfg.url()}"
        self.stop_server(cfg.id, timeout=1.5)
        msg = f"Error: start timed out on {cfg.url()}"
        self._emit_log("ERR", msg, source=cfg.name)
        return False, msg

    def _start_custom_command(self, cfg: ServerConfig, timeout: float = 8.0) -> tuple[bool, str]:
        with self._lock:
            existing = self._cleanup_exited_proc(cfg.id)
            if existing is not None:
                msg = f"Status change detected: running (PID {existing.pid})"
                self._emit_log("OK", msg, source=cfg.name)
                return True, msg
            st = self.statuses.setdefault(cfg.id, ServerStatus())
            st.state = "starting"
            st.last_error = ""

        kwargs: dict[str, Any] = {
            "shell": True,
            "cwd": cfg.workspace,
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
        }
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        else:
            kwargs["start_new_session"] = True

        try:
            proc = subprocess.Popen(cfg.start_command, **kwargs)
        except Exception as exc:
            with self._lock:
                st = self.statuses.setdefault(cfg.id, ServerStatus())
                st.running = False
                st.state = "error"
                st.last_error = str(exc)
            msg = f"Error: failed to start ({exc})"
            self._emit_log("ERR", msg, source=cfg.name)
            return False, msg

        with self._lock:
            self._procs[cfg.id] = proc

        threading.Thread(target=self._stream_output, args=(cfg.name, proc), daemon=True).start()

        started_at = time.monotonic()
        deadline = started_at + timeout
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                _close_proc_pipes(proc)
                with self._lock:
                    self._procs.pop(cfg.id, None)
                    st = self.statuses.setdefault(cfg.id, ServerStatus())
                    st.running = False
                    st.pid = None
                    st.state = "error"
                    st.last_error = f"Command exited with code {proc.returncode}"
                msg = f"Error: command exited immediately (code {proc.returncode})"
                self._emit_log("ERR", msg, source=cfg.name)
                return False, msg

            if cfg.port > 0 and probe_tcp_port(cfg.host, cfg.port, timeout=0.25):
                with self._lock:
                    st = self.statuses.setdefault(cfg.id, ServerStatus())
                    st.running = True
                    st.pid = proc.pid
                    st.state = "running"
                    st.managed = True
                    st.last_error = ""
                msg = f"Status change detected: running (PID {proc.pid}, port {cfg.port})"
                self._emit_log("OK", msg, source=cfg.name)
                return True, msg

            if time.monotonic() - started_at >= 1.2 and cfg.port <= 0:
                break
            time.sleep(0.15)

        if proc.poll() is None:
            with self._lock:
                st = self.statuses.setdefault(cfg.id, ServerStatus())
                st.running = True
                st.pid = proc.pid
                st.state = "running"
                st.managed = True
                st.last_error = ""
            msg = f"Status change detected: running (PID {proc.pid})"
            self._emit_log("OK", msg, source=cfg.name)
            return True, msg

        return False, f"{cfg.name} failed to start"

    def stop_server(self, server_id: str, timeout: float = 4.0) -> tuple[bool, str]:
        cfg = self.get_server(server_id)
        if cfg is None:
            return False, f"Server not found: {server_id}"

        with self._lock:
            st = self.statuses.setdefault(cfg.id, ServerStatus())
            was_running = st.running or (self._cleanup_exited_proc(cfg.id) is not None)
            if was_running:
                st.state = "stopping"

        if self._is_builtin_nodelang(cfg):
            try:
                req = urllib.request.Request(f"{cfg.url()}/api/shutdown", method="POST", data=b"{}")
                with urllib.request.urlopen(req, timeout=1.5):
                    pass
            except Exception:
                pass
            deadline = time.monotonic() + min(timeout, 2.5)
            while time.monotonic() < deadline:
                with self._lock:
                    proc = self._cleanup_exited_proc(cfg.id)
                if proc is None and probe_health(cfg.host, cfg.port, timeout=0.25) is None:
                    break
                time.sleep(0.12)

        with self._lock:
            proc = self._cleanup_exited_proc(cfg.id)
            if proc is not None:
                _kill_process_tree(proc)
                self._procs.pop(cfg.id, None)
            st = self.statuses.setdefault(cfg.id, ServerStatus())
            st.running = False
            st.pid = None
            st.state = "stopped"
            st.managed = False

        msg = "Status change detected: stopped"
        self._emit_log("INFO", msg, source=cfg.name)
        return True, msg

    def restart_server(self, server_id: str, timeout: float = 8.0) -> tuple[bool, str]:
        cfg = self.get_server(server_id)
        if cfg is None:
            return False, f"Server not found: {server_id}"
        with self._lock:
            st = self.statuses.setdefault(cfg.id, ServerStatus())
            st.state = "restarting"
        self._emit_log("INFO", f"Restarting {cfg.name}...", source=cfg.name)
        self.stop_server(server_id, timeout=4.0)
        time.sleep(0.2)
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
        if cfg.port <= 0:
            raise ValueError(f"{cfg.name} has no port configured.")
        url = cfg.url()
        webbrowser.open(url)
        self._emit_log("INFO", f"Opened {url}", source=cfg.name)
        return url

    def open_explorer(self, workspace: str | Path | None = None) -> Path:
        target = Path(workspace) if workspace else Path(_default_workspace())
        if not target.exists():
            target = Path.cwd()
        if os.name == "nt":
            os.startfile(str(target))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(target)])
        else:
            subprocess.Popen(["xdg-open", str(target)])
        self._emit_log("INFO", f"Opened Explorer: {target}", source="main")
        return target

    def open_shell(self, workspace: str | Path | None = None) -> Path:
        target = Path(workspace) if workspace else Path(_default_workspace())
        if not target.exists():
            target = Path.cwd()
        if os.name == "nt":
            subprocess.Popen(["cmd", "/K", f'cd /d "{target}"'], creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-a", "Terminal", str(target)])
        else:
            subprocess.Popen(["x-terminal-emulator", "--working-directory", str(target)])
        self._emit_log("INFO", f"Opened Shell: {target}", source="main")
        return target


# ------------------------------------------------------------------ Tkinter GUI
def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


_ICON_CACHE_DIR = Path.home() / ".nodelang" / "icon_cache"
_PNG_DECODE_CACHE: dict[
    tuple[str, int, int],
    tuple[int, int, int, list[bytearray], list[tuple[int, int, int, int]]],
] = {}


def _resize_png_to_b64(path: Path, target_size: int) -> str | None:
    """High-quality pure-stdlib PNG downscaler (alpha-premultiplied box filter).

    Prevents `tk.PhotoImage.subsample()` from dropping thin lines on large logos.
    Caches decoded PNG scanlines in memory and resized icons on disk.
    Returns base64-encoded RGBA PNG bytes, or None if the PNG format is unsupported.
    """
    try:
        resolved = path.resolve()
        st = resolved.stat()
    except OSError:
        return None

    size_i = max(1, int(target_size))
    cache_hash = hashlib.sha256(
        f"{resolved}|{st.st_mtime_ns}|{st.st_size}|{size_i}".encode("utf-8")
    ).hexdigest()[:24]
    disk_cache_file = _ICON_CACHE_DIR / f"{cache_hash}.b64"
    try:
        if disk_cache_file.is_file():
            cached = disk_cache_file.read_text(encoding="ascii").strip()
            if cached:
                return cached
    except OSError:
        pass

    decode_key = (str(resolved), st.st_mtime_ns, st.st_size)
    decoded = _PNG_DECODE_CACHE.get(decode_key)
    if decoded is None:
        try:
            data = resolved.read_bytes()
        except OSError:
            return None
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            return None

        pos = 8
        width = height = bit_depth = color_type = interlace = 0
        plte = b""
        trns = b""
        idat = bytearray()
        n = len(data)
        while pos + 8 <= n:
            length, ctype = struct.unpack(">I4s", data[pos : pos + 8])
            chunk = data[pos + 8 : pos + 8 + length]
            pos += 12 + length
            if ctype == b"IHDR" and len(chunk) >= 13:
                width, height, bit_depth, color_type, _comp, _filt, interlace = struct.unpack(">IIBBBBB", chunk[:13])
            elif ctype == b"PLTE":
                plte = chunk
            elif ctype == b"tRNS":
                trns = chunk
            elif ctype == b"IDAT":
                idat.extend(chunk)
            elif ctype == b"IEND":
                break

        if width <= 0 or height <= 0 or bit_depth != 8 or interlace != 0:
            return None
        bpp_map = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
        bpp = bpp_map.get(color_type)
        if bpp is None:
            return None

        try:
            raw = zlib.decompress(bytes(idat))
        except zlib.error:
            return None

        stride = width * bpp
        expected = (stride + 1) * height
        if len(raw) < expected:
            return None

        # Unfilter all scanlines
        rows: list[bytearray] = []
        prev = bytearray(stride)
        offset = 0
        for _y in range(height):
            ftype = raw[offset]
            offset += 1
            row = bytearray(raw[offset : offset + stride])
            offset += stride
            if ftype == 1:  # Sub
                for i in range(bpp, stride):
                    row[i] = (row[i] + row[i - bpp]) & 0xFF
            elif ftype == 2:  # Up
                for i in range(stride):
                    row[i] = (row[i] + prev[i]) & 0xFF
            elif ftype == 3:  # Average
                for i in range(stride):
                    left = row[i - bpp] if i >= bpp else 0
                    row[i] = (row[i] + ((left + prev[i]) >> 1)) & 0xFF
            elif ftype == 4:  # Paeth
                for i in range(stride):
                    left = row[i - bpp] if i >= bpp else 0
                    up = prev[i]
                    ul = prev[i - bpp] if i >= bpp else 0
                    row[i] = (row[i] + _paeth(left, up, ul)) & 0xFF
            elif ftype != 0:
                return None
            rows.append(row)
            prev = row

        if color_type == 3:
            palette: list[tuple[int, int, int, int]] = []
            p_count = len(plte) // 3
            for i in range(p_count):
                a = trns[i] if i < len(trns) else 255
                palette.append((plte[3 * i], plte[3 * i + 1], plte[3 * i + 2], a))
        else:
            palette = []

        decoded = (width, height, color_type, rows, palette)
        if len(_PNG_DECODE_CACHE) >= 16:
            _PNG_DECODE_CACHE.clear()
        _PNG_DECODE_CACHE[decode_key] = decoded

    width, height, color_type, rows, palette = decoded

    scale = min(1.0, float(size_i) / float(max(width, height)))
    new_w = max(1, int(round(width * scale)))
    new_h = max(1, int(round(height * scale)))

    out_raw = bytearray()
    for dy in range(new_h):
        out_raw.append(0)  # filter None
        y0 = int(dy * height / new_h)
        y1 = max(y0 + 1, int((dy + 1) * height / new_h))
        y1 = min(height, y1)
        step_y = max(1, (y1 - y0) // 4)
        for dx in range(new_w):
            x0 = int(dx * width / new_w)
            x1 = max(x0 + 1, int((dx + 1) * width / new_w))
            x1 = min(width, x1)
            step_x = max(1, (x1 - x0) // 4)
            sum_r = sum_g = sum_b = sum_a = 0
            count = 0
            for sy in range(y0, y1, step_y):
                srow = rows[sy]
                if color_type == 6:  # RGBA
                    for sx in range(x0, x1, step_x):
                        idx = sx * 4
                        a = srow[idx + 3]
                        sum_r += srow[idx] * a
                        sum_g += srow[idx + 1] * a
                        sum_b += srow[idx + 2] * a
                        sum_a += a
                        count += 1
                elif color_type == 2:  # RGB
                    for sx in range(x0, x1, step_x):
                        idx = sx * 3
                        sum_r += srow[idx] * 255
                        sum_g += srow[idx + 1] * 255
                        sum_b += srow[idx + 2] * 255
                        sum_a += 255
                        count += 1
                elif color_type == 4:  # Gray + Alpha
                    for sx in range(x0, x1, step_x):
                        idx = sx * 2
                        g = srow[idx]
                        a = srow[idx + 1]
                        ga = g * a
                        sum_r += ga
                        sum_g += ga
                        sum_b += ga
                        sum_a += a
                        count += 1
                elif color_type == 0:  # Gray
                    for sx in range(x0, x1, step_x):
                        ga = srow[sx] * 255
                        sum_r += ga
                        sum_g += ga
                        sum_b += ga
                        sum_a += 255
                        count += 1
                elif color_type == 3:  # Indexed
                    for sx in range(x0, x1, step_x):
                        pidx = srow[sx]
                        if pidx < len(palette):
                            pr, pg, pb, pa = palette[pidx]
                            sum_r += pr * pa
                            sum_g += pg * pa
                            sum_b += pb * pa
                            sum_a += pa
                        count += 1

            if count == 0 or sum_a == 0:
                out_raw.extend((0, 0, 0, 0))
            else:
                out_r = min(255, int(round(sum_r / sum_a)))
                out_g = min(255, int(round(sum_g / sum_a)))
                out_b = min(255, int(round(sum_b / sum_a)))
                out_a = min(255, int(round(sum_a / count)))
                out_raw.extend((out_r, out_g, out_b, out_a))

    def _chunk(ctype: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", new_w, new_h, 8, 6, 0, 0, 0)
    png_bytes = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(out_raw), 6)) + _chunk(b"IEND", b"")
    b64 = base64.b64encode(png_bytes).decode("ascii")
    try:
        _ICON_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        disk_cache_file.write_text(b64, encoding="ascii")
    except OSError:
        pass
    return b64


def _load_logo_photo(tk_mod: Any, path: Path | str | None, size_hint: int = 24) -> Any:
    """Load an image via pure-stdlib Tk PhotoImage with anti-aliased PNG downscaling."""
    if not path:
        return None
    p = Path(path)
    if not p.is_file():
        return None
    if p.suffix.lower() == ".png":
        b64_png = _resize_png_to_b64(p, size_hint)
        if b64_png is not None:
            try:
                return tk_mod.PhotoImage(data=b64_png)
            except Exception:
                pass
    try:
        full = tk_mod.PhotoImage(file=str(p))
        factor = max(1, round(max(full.width(), full.height()) / max(1, size_hint)))
        return full.subsample(factor, factor) if factor > 1 else full
    except Exception:
        return None


def _style_panel_button(btn: Any, *, enabled: bool) -> None:
    btn.configure(
        state="normal" if enabled else "disabled",
        bg=WIN_BTN if enabled else WIN_BTN_DISABLED,
        fg=WIN_TEXT if enabled else WIN_DISABLED_FG,
        highlightbackground=WIN_BTN_BORDER if enabled else WIN_BTN_DISABLED_BORDER,
    )


def _panel_button(
    tk_mod: Any,
    parent: Any,
    text: str,
    command: Callable[[], None],
    *,
    width: int | None = None,
    state: str = "normal",
    pady: int = 3,
    padx: int = 8,
    font: tuple[Any, ...] = ("Segoe UI", 9),
) -> Any:
    """Uniform classic XAMPP-style crisp white-gray bordered button."""
    is_enabled = state == "normal"
    btn = tk_mod.Button(
        parent,
        text=text,
        command=command,
        bg=WIN_BTN if is_enabled else WIN_BTN_DISABLED,
        fg=WIN_TEXT if is_enabled else WIN_DISABLED_FG,
        activebackground=WIN_BTN_HOVER,
        activeforeground=WIN_TEXT,
        disabledforeground=WIN_DISABLED_FG,
        relief="solid",
        bd=0,
        highlightthickness=1,
        highlightbackground=WIN_BTN_BORDER if is_enabled else WIN_BTN_DISABLED_BORDER,
        highlightcolor=WIN_BTN_BORDER,
        font=font,
        padx=padx,
        pady=pady,
        state=state,
        cursor="arrow",
    )
    if width is not None:
        btn.configure(width=width)
    btn.bind("<Enter>", lambda _e: btn.configure(bg=WIN_BTN_HOVER) if str(btn["state"]) == "normal" else None)
    btn.bind("<Leave>", lambda _e: btn.configure(bg=WIN_BTN if str(btn["state"]) == "normal" else WIN_BTN_DISABLED))
    return btn


class SRCApp:
    """Classic XAMPP Control Panel style UI for universal Server Resource Control."""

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
        self._logo_cache: dict[tuple[str, int], Any] = {}
        self._last_structure_sig: tuple[Any, ...] | None = None
        self._last_render_snapshot: tuple[Any, ...] | None = None
        self._row_widgets: dict[str, dict[str, Any]] = {}

        self.manager = manager or ServerManager(on_log=self._schedule_log_append)
        if manager is not None:
            self.manager._on_log = self._schedule_log_append

        self._logo_header = self._get_logo(str(REPO_LOGO), 30)
        self._logo_icon = self._get_logo(str(REPO_LOGO), 40)

        self._configure_window()
        self._build_layout()
        self._seed_initial_logs()
        self._render_rows()
        self._schedule_poll(400)

    def _get_logo(self, path_str: str, size_hint: int) -> Any:
        key = (path_str, size_hint)
        if key not in self._logo_cache:
            self._logo_cache[key] = _load_logo_photo(self.tk, path_str, size_hint)
        return self._logo_cache[key]

    def _resolve_server_logo(self, cfg: ServerConfig, size_hint: int = 22) -> Any:
        if cfg.logo_path:
            img = self._get_logo(cfg.logo_path, size_hint)
            if img is not None:
                return img
        if cfg.server_type == "nodelang":
            return self._get_logo(str(REPO_LOGO), size_hint)
        return None

    def _configure_window(self) -> None:
        self.root.title(f"Server Resource Control v{__version__}")
        self.root.geometry("792x496")
        self.root.minsize(720, 420)
        self.root.configure(bg=WIN_BG)
        if self._logo_icon is not None:
            try:
                self.root.iconphoto(True, self._logo_icon)
            except Exception:
                pass
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_layout(self) -> None:
        tk = self.tk

        # ── Top Header (logo + title on classic #F0F0F0) ────────────────
        header = tk.Frame(self.root, bg=WIN_BG, padx=14, pady=8)
        header.pack(fill="x", side="top")

        icon_box = tk.Frame(
            header,
            bg=WIN_WHITE,
            width=38,
            height=38,
            highlightbackground=WIN_GROUP_BORDER,
            highlightthickness=1,
        )
        icon_box.pack(side="left", padx=(0, 12))
        icon_box.pack_propagate(False)
        if self._logo_header is not None:
            tk.Label(icon_box, image=self._logo_header, bg=WIN_WHITE).place(relx=0.5, rely=0.5, anchor="center")
        else:
            tk.Label(icon_box, text="N", font=("Segoe UI", 14, "bold"), bg=WIN_WHITE, fg=WIN_TEXT).place(
                relx=0.5, rely=0.5, anchor="center"
            )

        tk.Label(
            header,
            text=f"Server Resource Control v{__version__}",
            font=("Segoe UI", 14),
            bg=WIN_BG,
            fg=WIN_TEXT,
        ).pack(side="left")

        # ── Bottom White Sunken Log Panel ───────────────────────────────
        log_wrap = tk.Frame(self.root, bg=WIN_BG, padx=12, pady=10)
        log_wrap.pack(fill="x", side="bottom")

        log_box = tk.Frame(
            log_wrap,
            bg=WIN_LOG_BG,
            highlightbackground=WIN_LOG_BORDER,
            highlightthickness=1,
            relief="sunken",
            bd=1,
        )
        log_box.pack(fill="x")

        self.log_text = tk.Text(
            log_box,
            bg=WIN_LOG_BG,
            fg=WIN_LOG_TEXT,
            font=("Segoe UI", 9),
            bd=0,
            highlightthickness=0,
            wrap="word",
            state="disabled",
            height=7,
            padx=6,
            pady=4,
        )
        log_scroll = tk.Scrollbar(log_box, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")

        self.log_text.tag_configure("TIME", foreground=WIN_LOG_TIME)
        self.log_text.tag_configure("SRC", foreground=WIN_LOG_SRC)
        self.log_text.tag_configure("INFO", foreground=WIN_LOG_TEXT)
        self.log_text.tag_configure("OK", foreground=WIN_LOG_TEXT)
        self.log_text.tag_configure("ERR", foreground=WIN_LOG_ERR)
        self.log_text.tag_configure("WARN", foreground=WIN_LOG_WARN)

        # ── Center Split: Modules GroupBox (left) + Utility Sidebar (right) ─
        center = tk.Frame(self.root, bg=WIN_BG, padx=12, pady=0)
        center.pack(fill="both", expand=True, side="top")

        # Right vertical utility sidebar
        sidebar = tk.Frame(center, bg=WIN_BG, width=120)
        sidebar.pack(side="right", fill="y", padx=(10, 0), pady=(14, 0))
        sidebar.pack_propagate(False)

        sidebar_buttons = [
            ("+ Add Server", self._open_add_dialog),
            ("Start All", lambda: self._run_async(None, self.manager.start_all)),
            ("Stop All", lambda: self._run_async(None, self.manager.stop_all)),
            ("Refresh", self._manual_refresh),
            ("Explorer", lambda: self.manager.open_explorer(self._active_workspace())),
            ("Shell", lambda: self.manager.open_shell(self._active_workspace())),
            ("Clear Logs", self._clear_logs),
            ("Quit", self._on_close),
        ]
        for label, cb in sidebar_buttons:
            _panel_button(tk, sidebar, label, cb, pady=4).pack(fill="x", pady=(0, 5))

        # Left Modules GroupBox
        group = tk.LabelFrame(
            center,
            text="Modules",
            font=("Segoe UI", 9),
            bg=WIN_BG,
            fg=WIN_TEXT,
            bd=1,
            relief="groove",
        )
        group.pack(side="left", fill="both", expand=True)

        # Column headers
        hdr = tk.Frame(group, bg=WIN_BG, height=26)
        hdr.pack(fill="x", side="top", padx=6, pady=(2, 0))
        hdr.pack_propagate(False)
        tk.Label(hdr, text="Logo", font=("Segoe UI", 9, "bold"), bg=WIN_BG, fg=WIN_TEXT, width=5, anchor="center").pack(
            side="left", padx=(2, 4)
        )
        tk.Label(hdr, text="Module", font=("Segoe UI", 9, "bold"), bg=WIN_BG, fg=WIN_TEXT, width=15, anchor="center").pack(
            side="left", padx=(0, 4)
        )
        tk.Label(hdr, text="PID(s)", font=("Segoe UI", 9, "bold"), bg=WIN_BG, fg=WIN_TEXT, width=8, anchor="center").pack(
            side="left", padx=(0, 4)
        )
        tk.Label(hdr, text="Port(s)", font=("Segoe UI", 9, "bold"), bg=WIN_BG, fg=WIN_TEXT, width=7, anchor="center").pack(
            side="left", padx=(0, 6)
        )
        tk.Label(hdr, text="Actions", font=("Segoe UI", 9, "bold"), bg=WIN_BG, fg=WIN_TEXT, anchor="w").pack(
            side="left", padx=(4, 0)
        )

        # Scrollable white table surface
        table_wrap = tk.Frame(
            group,
            bg=WIN_WHITE,
            highlightbackground=WIN_GROUP_BORDER,
            highlightthickness=1,
        )
        table_wrap.pack(fill="both", expand=True, padx=4, pady=(0, 4))

        self.canvas = tk.Canvas(table_wrap, bg=WIN_WHITE, bd=0, highlightthickness=0)
        self.scrollbar = tk.Scrollbar(table_wrap, orient="vertical", command=self.canvas.yview)
        self.cards_frame = tk.Frame(self.canvas, bg=WIN_WHITE)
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

    def _active_workspace(self) -> str:
        if self.manager.servers:
            return self.manager.servers[0].workspace
        return _default_workspace()

    def _seed_initial_logs(self) -> None:
        if not self.manager.logs:
            self.manager._emit_log("INFO", "Control Panel Ready", source="main")
            self.manager._emit_log(
                "INFO",
                f"Loaded {len(self.manager.servers)} module(s) from {self.manager.config_path}",
                source="main",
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
        self.log_text.insert("end", f"{entry.timestamp}  ", "TIME")
        self.log_text.insert("end", f"[{entry.source}]  ", "SRC")
        tag = entry.level if entry.level in ("ERR", "WARN") else "INFO"
        self.log_text.insert("end", f"{entry.message}\n", tag)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _clear_logs(self) -> None:
        self.manager.clear_logs()
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def _render_cards(self) -> None:
        self._render_rows()

    def _structure_signature(self) -> tuple[Any, ...]:
        return tuple(
            (cfg.id, cfg.name, cfg.server_type, cfg.logo_path, cfg.port, cfg.is_default)
            for cfg in self.manager.servers
        )

    def _ui_snapshot(self) -> tuple[Any, ...]:
        items: list[Any] = []
        for cfg in self.manager.servers:
            st = self.manager.statuses.get(cfg.id, ServerStatus())
            is_busy = cfg.id in self._busy_ids or st.state in ("starting", "stopping", "restarting")
            items.append((
                cfg.id,
                cfg.name,
                cfg.server_type,
                cfg.logo_path,
                cfg.port,
                cfg.is_default,
                st.running,
                st.pid,
                st.state,
                is_busy,
            ))
        return tuple(items)

    def _row_visuals(self, cfg: ServerConfig, st: ServerStatus, is_busy: bool) -> dict[str, Any]:
        if st.state in ("starting", "stopping", "restarting"):
            mod_bg = WIN_BUSY_BG
        elif st.state == "error":
            mod_bg = WIN_ERR_BG
        elif st.running:
            mod_bg = WIN_RUNNING_BG
        else:
            mod_bg = WIN_WHITE
        return {
            "mod_bg": mod_bg,
            "pid_txt": str(st.pid) if (st.running and st.pid) else "",
            "toggle_text": "Stop" if st.running else "Start",
            "toggle_enabled": not is_busy,
            "restart_enabled": st.running and not is_busy,
            "admin_enabled": st.running and not is_busy and cfg.port > 0,
            "running": st.running,
        }

    def _render_rows(self, force: bool = False) -> None:
        if self._closing:
            return
        snap = self._ui_snapshot()
        if not force and snap == self._last_render_snapshot:
            return

        struct_sig = self._structure_signature()
        if not force and struct_sig == self._last_structure_sig and len(self._row_widgets) == len(self.manager.servers):
            # Update existing widgets in-place -> zero flicker!
            for cfg in self.manager.servers:
                st = self.manager.statuses.get(cfg.id, ServerStatus())
                is_busy = cfg.id in self._busy_ids or st.state in ("starting", "stopping", "restarting")
                w = self._row_widgets.get(cfg.id)
                if w is not None:
                    self._update_server_row(w, cfg, st, is_busy)
            self._last_render_snapshot = snap
            return

        # Full rebuild only when server list structure changes
        for child in self.cards_frame.winfo_children():
            child.destroy()
        self._row_widgets = {}

        for cfg in self.manager.servers:
            st = self.manager.statuses.get(cfg.id, ServerStatus())
            self._build_server_row(cfg, st)

        self._last_structure_sig = struct_sig
        self._last_render_snapshot = snap

    def _update_server_row(self, w: dict[str, Any], cfg: ServerConfig, st: ServerStatus, is_busy: bool) -> None:
        vis = self._row_visuals(cfg, st, is_busy)
        w["module_lbl"].configure(bg=vis["mod_bg"])
        w["pid_lbl"].configure(text=vis["pid_txt"])
        btn_toggle = w["btn_toggle"]
        btn_toggle.configure(text=vis["toggle_text"])
        _style_panel_button(btn_toggle, enabled=vis["toggle_enabled"])
        _style_panel_button(w["btn_restart"], enabled=vis["restart_enabled"])
        _style_panel_button(w["btn_admin"], enabled=vis["admin_enabled"])

    def _on_toggle_server(self, sid: str) -> None:
        st = self.manager.statuses.get(sid, ServerStatus())
        if st.running:
            self._run_async(sid, lambda: self.manager.stop_server(sid))
        else:
            self._run_async(sid, lambda: self.manager.start_server(sid))

    def _build_server_row(self, cfg: ServerConfig, st: ServerStatus) -> None:
        tk = self.tk
        is_busy = cfg.id in self._busy_ids or st.state in ("starting", "stopping", "restarting")
        vis = self._row_visuals(cfg, st, is_busy)

        row = tk.Frame(self.cards_frame, bg=WIN_WHITE, padx=4, pady=6)
        row.pack(fill="x")

        # 1. Logo column (28x28)
        logo_cell = tk.Frame(row, bg=WIN_WHITE, width=38, height=28)
        logo_cell.pack(side="left", padx=(2, 4))
        logo_cell.pack_propagate(False)
        box_bg = WIN_WHITE if cfg.server_type == "nodelang" and not cfg.logo_path else WIN_BG
        logo_box = tk.Frame(
            logo_cell,
            bg=box_bg,
            width=26,
            height=26,
            highlightbackground=WIN_GROUP_BORDER,
            highlightthickness=1,
        )
        logo_box.place(relx=0.5, rely=0.5, anchor="center")
        logo_box.pack_propagate(False)
        photo = self._resolve_server_logo(cfg, 22)
        if photo is not None:
            tk.Label(logo_box, image=photo, bg=box_bg).place(relx=0.5, rely=0.5, anchor="center")
        else:
            tk.Label(
                logo_box,
                text=cfg.monogram(),
                font=("Consolas", 8, "bold"),
                bg=box_bg,
                fg=WIN_TEXT,
            ).place(relx=0.5, rely=0.5, anchor="center")

        # 2. Module column (mint-green highlight when running, exact XAMPP signature!)
        module_lbl = tk.Label(
            row,
            text=cfg.name,
            font=("Segoe UI", 9),
            bg=vis["mod_bg"],
            fg=WIN_TEXT,
            width=15,
            anchor="center",
            pady=4,
        )
        module_lbl.pack(side="left", padx=(0, 4))

        # 3. PID(s) column
        pid_lbl = tk.Label(
            row,
            text=vis["pid_txt"],
            font=("Segoe UI", 9),
            bg=WIN_WHITE,
            fg=WIN_TEXT,
            width=8,
            anchor="center",
        )
        pid_lbl.pack(side="left", padx=(0, 4))

        # 4. Port(s) column
        tk.Label(
            row,
            text=cfg.display_port(),
            font=("Segoe UI", 9),
            bg=WIN_WHITE,
            fg=WIN_TEXT,
            width=7,
            anchor="center",
        ).pack(side="left", padx=(0, 6))

        # 5. Actions column (uniform crisp white-gray XAMPP buttons)
        actions = tk.Frame(row, bg=WIN_WHITE)
        actions.pack(side="left", fill="x", expand=True)

        btn_toggle = _panel_button(
            tk,
            actions,
            vis["toggle_text"],
            lambda sid=cfg.id: self._on_toggle_server(sid),
            width=8,
            state="normal" if vis["toggle_enabled"] else "disabled",
            pady=2,
            padx=2,
        )
        btn_toggle.pack(side="left", padx=(0, 5))

        btn_restart = _panel_button(
            tk,
            actions,
            "Restart",
            lambda sid=cfg.id: self._run_async(sid, lambda: self.manager.restart_server(sid)),
            width=8,
            state="normal" if vis["restart_enabled"] else "disabled",
            pady=2,
            padx=2,
        )
        btn_restart.pack(side="left", padx=(0, 5))

        btn_admin = _panel_button(
            tk,
            actions,
            "Admin",
            lambda sid=cfg.id: self.manager.open_admin(sid),
            width=8,
            state="normal" if vis["admin_enabled"] else "disabled",
            pady=2,
            padx=2,
        )
        btn_admin.pack(side="left", padx=(0, 5))

        _panel_button(
            tk,
            actions,
            "Config",
            lambda c=cfg: self._open_edit_dialog(c),
            width=8,
            pady=2,
            padx=2,
        ).pack(side="left")

        self._row_widgets[cfg.id] = {
            "row": row,
            "module_lbl": module_lbl,
            "pid_lbl": pid_lbl,
            "btn_toggle": btn_toggle,
            "btn_restart": btn_restart,
            "btn_admin": btn_admin,
        }

    # ------------------------------------------------------------- async ops
    def _run_async(self, server_id: str | None, fn: Callable[[], Any]) -> None:
        if server_id is not None:
            self._busy_ids.add(server_id)
        else:
            self._busy_ids.update(c.id for c in self.manager.servers)
        self._render_rows()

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
        self._render_rows()

    def _manual_refresh(self) -> None:
        def worker() -> None:
            self.manager.refresh_status()
            if not self._closing:
                try:
                    self.root.after(0, self._render_rows)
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
                    self.root.after(0, self._render_rows)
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
        dlg.title("Module Config" if editing else "Add Server Module")
        dlg.configure(bg=WIN_BG)
        dlg.resizable(False, False)
        dlg.transient(self.root)
        dlg.grab_set()

        form = tk.Frame(dlg, bg=WIN_BG, padx=16, pady=12)
        form.pack(fill="both", expand=True)

        name_var = tk.StringVar(value=editing.name if editing else SERVER_PRESETS["vite"]["name"])
        type_var = tk.StringVar(value=editing.server_type if editing else "vite")
        host_var = tk.StringVar(value=editing.host if editing else "127.0.0.1")
        port_var = tk.StringVar(
            value=str(editing.port) if editing else str(self.manager.next_available_port(5173))
        )
        ws_var = tk.StringVar(value=editing.workspace if editing else _default_workspace())
        cmd_var = tk.StringVar(
            value=editing.start_command if editing else SERVER_PRESETS["vite"]["start_command"]
        )
        logo_var = tk.StringVar(value=editing.logo_path if editing else "")

        preset_frame = tk.LabelFrame(form, text="Preset", bg=WIN_BG, fg=WIN_TEXT, font=("Segoe UI", 9), padx=8, pady=6)
        preset_frame.grid(row=0, column=0, columnspan=4, sticky="ew", pady=(0, 10))

        def apply_preset(key: str) -> None:
            p = SERVER_PRESETS[key]
            type_var.set(key)
            if editing is None:
                name_var.set(p["name"])
                port_var.set(str(self.manager.next_available_port(p["port"])))
            cmd_var.set(p["start_command"])

        for pkey in SERVER_TYPES:
            _panel_button(
                tk,
                preset_frame,
                TYPE_LABELS[pkey],
                lambda k=pkey: apply_preset(k),
                width=9,
                pady=2,
            ).pack(side="left", padx=(0, 5))

        def add_entry_row(r: int, label: str, var: Any, width: int = 38, mono: bool = False) -> Any:
            tk.Label(form, text=label, font=("Segoe UI", 9), bg=WIN_BG, fg=WIN_TEXT).grid(
                row=r, column=0, sticky="w", pady=4, padx=(0, 8)
            )
            entry = tk.Entry(
                form,
                textvariable=var,
                font=("Consolas", 9) if mono else ("Segoe UI", 9),
                width=width,
                bg=WIN_WHITE,
                fg=WIN_TEXT,
                relief="solid",
                bd=1,
            )
            entry.grid(row=r, column=1, columnspan=2, sticky="ew", pady=4)
            return entry

        add_entry_row(1, "Name:", name_var, mono=False)

        tk.Label(form, text="Type:", font=("Segoe UI", 9), bg=WIN_BG, fg=WIN_TEXT).grid(
            row=2, column=0, sticky="w", pady=4, padx=(0, 8)
        )
        type_menu = tk.OptionMenu(form, type_var, *SERVER_TYPES)
        type_menu.configure(bg=WIN_BTN, fg=WIN_TEXT, relief="solid", bd=1, font=("Segoe UI", 9), highlightthickness=0)
        type_menu.grid(row=2, column=1, sticky="w", pady=4)

        add_entry_row(3, "Host:", host_var, width=18, mono=True)
        add_entry_row(4, "Port (0=none):", port_var, width=10, mono=True)
        add_entry_row(5, "Workspace:", ws_var, mono=True)

        def browse_ws() -> None:
            chosen = self.filedialog.askdirectory(initialdir=ws_var.get() or str(Path.cwd()), parent=dlg)
            if chosen:
                ws_var.set(chosen)

        _panel_button(tk, form, "Browse...", browse_ws, width=8, pady=1).grid(row=5, column=3, padx=(6, 0), pady=4)

        add_entry_row(6, "Start Command:", cmd_var, mono=True)
        tk.Label(
            form,
            text="e.g. node server.js  |  npm run dev -- --port 5173  |  blank = built-in NodeLang",
            font=("Segoe UI", 8),
            bg=WIN_BG,
            fg=WIN_TEXT_MUTED,
        ).grid(row=7, column=1, columnspan=3, sticky="w", pady=(0, 4))

        add_entry_row(8, "Custom Logo:", logo_var, mono=True)

        logo_btn_box = tk.Frame(form, bg=WIN_BG)
        logo_btn_box.grid(row=8, column=3, padx=(6, 0), pady=4)

        def browse_logo() -> None:
            chosen = self.filedialog.askopenfilename(
                parent=dlg,
                title="Select Custom Logo Image",
                filetypes=[("Image files", "*.png *.gif *.ppm *.pgm"), ("All files", "*.*")],
            )
            if chosen:
                logo_var.set(chosen)

        _panel_button(tk, logo_btn_box, "Browse...", browse_logo, width=8, pady=1).pack(side="left", padx=(0, 3))
        _panel_button(tk, logo_btn_box, "Clear", lambda: logo_var.set(""), width=5, pady=1).pack(side="left")

        btn_row = tk.Frame(form, bg=WIN_BG)
        btn_row.grid(row=9, column=0, columnspan=4, sticky="ew", pady=(14, 0))

        if editing is not None and not editing.is_default:
            def on_delete() -> None:
                if self.messagebox.askyesno(
                    "Delete Server",
                    f"Remove '{editing.name}' ({editing.display_address() or 'no port'})?",
                    parent=dlg,
                ):
                    dlg.destroy()
                    self._run_async(editing.id, lambda: self.manager.remove_server(editing.id))

            _panel_button(tk, btn_row, "Delete Server", on_delete, width=12, pady=3).pack(side="left")

        right_btns = tk.Frame(btn_row, bg=WIN_BG)
        right_btns.pack(side="right")

        def on_save() -> None:
            try:
                port_int = int(port_var.get().strip() or "0")
                if editing is None:
                    self.manager.add_server(
                        name_var.get(),
                        host_var.get(),
                        port_int,
                        ws_var.get(),
                        server_type=type_var.get(),
                        start_command=cmd_var.get(),
                        logo_path=logo_var.get(),
                    )
                else:
                    self.manager.update_server(
                        editing.id,
                        name=name_var.get(),
                        host=host_var.get(),
                        port=port_int,
                        workspace=ws_var.get(),
                        server_type=type_var.get(),
                        start_command=cmd_var.get(),
                        logo_path=logo_var.get(),
                    )
            except Exception as exc:
                self.messagebox.showerror("Invalid Configuration", str(exc), parent=dlg)
                return
            dlg.destroy()
            self._render_rows()

        _panel_button(tk, right_btns, "Save" if editing else "Add Server", on_save, width=11, pady=3).pack(
            side="left", padx=(0, 6)
        )
        _panel_button(tk, right_btns, "Cancel", dlg.destroy, width=9, pady=3).pack(side="left")

        dlg.bind("<Return>", lambda _e: on_save())
        dlg.bind("<Escape>", lambda _e: dlg.destroy())

    def _on_close(self) -> None:
        running = self.manager.managed_running_count()
        if running > 0:
            choice = self.messagebox.askyesnocancel(
                "Modules Still Running",
                f"{running} managed server(s) are still running.\n\n"
                "Yes: Stop all managed servers and quit\n"
                "No: Keep servers running in background and quit\n"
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
