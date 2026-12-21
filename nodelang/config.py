"""Persistent user configuration and orange hacker-style arrow-key setup TUI for NodeLang."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Callable

EXPORT_FORMAT_CHOICES: tuple[str, ...] = ("glb", "obj", "stl", "gltf", "ply", "3mf", "usda", "dae")
HOST_CHOICES: tuple[str, ...] = ("127.0.0.1", "0.0.0.0")

ORANGE_BANNER: tuple[str, ...] = (
    "███╗   ██╗ ██████╗ ██████╗ ███████╗██╗      █████╗ ███╗   ██╗ ██████╗ ",
    "████╗  ██║██╔═══██╗██╔══██╗██╔════╝██║     ██╔══██╗████╗  ██║██╔════╝ ",
    "██╔██╗ ██║██║   ██║██║  ██║█████╗  ██║     ███████║██╔██╗ ██║██║  ███╗",
    "██║╚██╗██║██║   ██║██║  ██║██╔══╝  ██║     ██╔══██║██║╚██╗██║██║   ██║",
    "██║ ╚████║╚██████╔╝██████╔╝███████╗███████╗██║  ██║██║ ╚████║╚██████╔╝",
    "╚═╝  ╚═══╝ ╚═════╝ ╚═════╝ ╚══════╝╚══════╝╚═╝  ╚═╝╚═╝  ╚═══╝ ╚═════╝ ",
    "                    [ // SETUP // v0.1.1 // ]                         ",
)


def _orange(text: str, use_color: bool) -> str:
    return f"\x1b[1;38;5;208m{text}\x1b[0m" if use_color else text


def _amber(text: str, use_color: bool) -> str:
    return f"\x1b[38;5;214m{text}\x1b[0m" if use_color else text


def _deep_orange(text: str, use_color: bool) -> str:
    return f"\x1b[38;5;202m{text}\x1b[0m" if use_color else text


def _dim(text: str, use_color: bool) -> str:
    return f"\x1b[38;5;245m{text}\x1b[0m" if use_color else text


def _selected(text: str, use_color: bool) -> str:
    # Black text on bright orange background (zero green!)
    return f"\x1b[1;38;5;16;48;5;208m{text}\x1b[0m" if use_color else text


def _enable_windows_ansi() -> bool:
    if os.name != "nt":
        return True
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        if handle in (0, -1):
            return False
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        return bool(kernel32.SetConsoleMode(handle, mode.value | 0x0004))
    except Exception:
        return False


def _read_key() -> str:
    if os.name == "nt":
        import msvcrt

        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            return {"H": "UP", "P": "DOWN", "K": "LEFT", "M": "RIGHT"}.get(msvcrt.getwch(), "")
        if ch in ("\r", "\n"):
            return "ENTER"
        if ch == "\x1b":
            return "ESC"
        if ch == "\x03":
            return "CTRL_C"
        if ch == "\t":
            return "DOWN"
        return ch.lower()

    import termios
    import tty

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = sys.stdin.read(1)
        if ch == "\x1b":
            seq = sys.stdin.read(1)
            if seq == "[":
                return {"A": "UP", "B": "DOWN", "C": "RIGHT", "D": "LEFT"}.get(sys.stdin.read(1), "ESC")
            return "ESC"
        if ch in ("\r", "\n"):
            return "ENTER"
        if ch == "\x03":
            return "CTRL_C"
        if ch == "\t":
            return "DOWN"
        return ch.lower()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def _config_home() -> Path:
    override = os.environ.get("NODELANG_HOME", "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / ".nodelang"


DEFAULT_USER_CONFIG_PATH = _config_home() / "config.json"

DEFAULT_USER_CONFIG: dict[str, Any] = {
    "host": "127.0.0.1",
    "port": 6969,
    "open_browser": True,
    "default_export_format": "glb",
    "workspace": "",
}


def get_user_config_path(path: Path | str | None = None) -> Path:
    if path is not None:
        return Path(path)
    return _config_home() / "config.json"


def get_default_servers_path(path: Path | str | None = None) -> Path:
    if path is not None:
        return Path(path)
    return _config_home() / "servers.json"


def _normalize_port(raw: Any, fallback: int = 6969) -> int:
    try:
        val = int(raw)
    except (TypeError, ValueError):
        return fallback
    if 1 <= val <= 65535:
        return val
    return fallback


def load_user_config(path: Path | str | None = None) -> dict[str, Any]:
    """Load user config merged over defaults."""
    cfg_path = get_user_config_path(path)
    result = dict(DEFAULT_USER_CONFIG)
    if cfg_path.is_file():
        try:
            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                if isinstance(raw.get("host"), str) and raw["host"].strip():
                    result["host"] = raw["host"].strip()
                result["port"] = _normalize_port(raw.get("port"), int(DEFAULT_USER_CONFIG["port"]))
                if isinstance(raw.get("open_browser"), bool):
                    result["open_browser"] = raw["open_browser"]
                if isinstance(raw.get("default_export_format"), str) and raw["default_export_format"].strip():
                    result["default_export_format"] = raw["default_export_format"].strip().lstrip(".").lower()
                if isinstance(raw.get("workspace"), str):
                    result["workspace"] = raw["workspace"].strip()
        except (OSError, ValueError):
            pass
    return result


def save_user_config(cfg: dict[str, Any], path: Path | str | None = None) -> Path:
    """Persist user config as UTF-8 LF JSON."""
    cfg_path = get_user_config_path(path)
    normalized = {
        "host": str(cfg.get("host") or "127.0.0.1").strip() or "127.0.0.1",
        "port": _normalize_port(cfg.get("port"), 6969),
        "open_browser": bool(cfg.get("open_browser", True)),
        "default_export_format": str(cfg.get("default_export_format") or "glb").strip().lstrip(".").lower() or "glb",
        "workspace": str(cfg.get("workspace") or "").strip(),
    }
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        json.dumps(normalized, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return cfg_path


def sync_default_server_entry(
    cfg: dict[str, Any],
    servers_path: Path | str | None = None,
) -> Path:
    """Update (or create) the default NodeLang entry in servers.json."""
    target = get_default_servers_path(servers_path)
    host = str(cfg.get("host") or "127.0.0.1").strip() or "127.0.0.1"
    port = _normalize_port(cfg.get("port"), 6969)
    ws_raw = str(cfg.get("workspace") or "").strip()
    ws_valid = str(Path(ws_raw).expanduser().resolve()) if (ws_raw and Path(ws_raw).expanduser().is_dir()) else ""

    payload: dict[str, Any] = {"version": 2, "servers": []}
    if target.is_file():
        try:
            loaded = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("servers"), list):
                payload = loaded
        except (OSError, ValueError):
            pass

    servers: list[dict[str, Any]] = payload.setdefault("servers", [])
    updated = False
    for entry in servers:
        if not isinstance(entry, dict):
            continue
        if entry.get("is_default") or (
            entry.get("server_type") == "nodelang" and not str(entry.get("start_command") or "").strip()
        ):
            entry["host"] = host
            entry["port"] = port
            if ws_valid:
                entry["workspace"] = ws_valid
            entry["is_default"] = True
            updated = True
            break

    if not updated:
        servers.insert(
            0,
            {
                "id": "default",
                "name": "NodeLang",
                "host": host,
                "port": port,
                "workspace": ws_valid or str(Path.cwd()),
                "is_default": True,
                "server_type": "nodelang",
                "start_command": "",
                "logo_path": "",
            },
        )

    payload["version"] = 2
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return target


def _parse_yes_no(raw: str, default: bool) -> bool:
    clean = raw.strip().lower()
    if not clean:
        return default
    if clean in ("y", "yes", "ya", "1", "true"):
        return True
    if clean in ("n", "no", "tidak", "0", "false"):
        return False
    return default


class SetupMenuApp:
    """Stateful arrow-key + Enter interactive setup menu with an orange hacker banner."""

    ROW_COUNT = 9

    def __init__(self, initial: dict[str, Any], *, install_shell_default: bool = True) -> None:
        self.cfg: dict[str, Any] = dict(initial)
        self.install_shell: bool = install_shell_default
        self.cursor: int = 0
        self.done: bool = False
        self.saved: bool = False
        self.notice: str = ""

    def _rows(self) -> list[tuple[str, str]]:
        ws = str(self.cfg.get("workspace") or "").strip() or "(active directory)"
        return [
            ("Studio Port", str(self.cfg["port"])),
            ("Bind Host", str(self.cfg["host"])),
            ("Auto-open Browser", "ON" if self.cfg["open_browser"] else "OFF"),
            ("Default Export Format", str(self.cfg["default_export_format"]).upper()),
            ("Default Workspace", ws),
            ("Install 'node' Wrapper", "YES" if self.install_shell else "NO"),
            ("[ Save & Apply ]", ""),
            ("[ Reset Defaults ]", ""),
            ("[ Cancel / Exit ]", ""),
        ]

    def _cycle_host(self, step: int) -> None:
        cur = str(self.cfg["host"])
        if cur in HOST_CHOICES:
            idx = (HOST_CHOICES.index(cur) + step) % len(HOST_CHOICES)
            self.cfg["host"] = HOST_CHOICES[idx]
        else:
            self.cfg["host"] = HOST_CHOICES[0]

    def _cycle_format(self, step: int) -> None:
        cur = str(self.cfg["default_export_format"]).lower()
        if cur in EXPORT_FORMAT_CHOICES:
            idx = (EXPORT_FORMAT_CHOICES.index(cur) + step) % len(EXPORT_FORMAT_CHOICES)
            self.cfg["default_export_format"] = EXPORT_FORMAT_CHOICES[idx]
        else:
            self.cfg["default_export_format"] = EXPORT_FORMAT_CHOICES[0]

    def handle_key(
        self,
        key: str,
        *,
        edit_fn: Callable[[str, str], str] | None = None,
    ) -> str:
        if key in ("q", "ESC", "CTRL_C"):
            self.done = True
            self.saved = False
            return "CANCEL"
        if key == "UP":
            self.cursor = (self.cursor - 1) % self.ROW_COUNT
            return "MOVE"
        if key == "DOWN":
            self.cursor = (self.cursor + 1) % self.ROW_COUNT
            return "MOVE"
        if key in ("LEFT", "RIGHT"):
            step = -1 if key == "LEFT" else 1
            if self.cursor == 0:
                self.cfg["port"] = max(1, min(65535, int(self.cfg["port"]) + step))
                return "UPDATE"
            if self.cursor == 1:
                self._cycle_host(step)
                return "UPDATE"
            if self.cursor == 2:
                self.cfg["open_browser"] = not bool(self.cfg["open_browser"])
                return "UPDATE"
            if self.cursor == 3:
                self._cycle_format(step)
                return "UPDATE"
            if self.cursor == 5:
                self.install_shell = not self.install_shell
                return "UPDATE"
            return "NONE"
        if key == "ENTER":
            if self.cursor == 0 and edit_fn is not None:
                raw = edit_fn(f"Studio Port [{self.cfg['port']}]: ", str(self.cfg["port"])).strip()
                if raw:
                    try:
                        p = int(raw)
                        if 1 <= p <= 65535:
                            self.cfg["port"] = p
                            self.notice = f"Port updated to {p}"
                        else:
                            self.notice = "Invalid port (must be 1-65535)"
                    except ValueError:
                        self.notice = "Invalid port number"
                return "UPDATE"
            if self.cursor == 1:
                if edit_fn is not None:
                    raw = edit_fn(f"Bind Host [{self.cfg['host']}]: ", str(self.cfg["host"])).strip()
                    if raw:
                        self.cfg["host"] = raw
                else:
                    self._cycle_host(1)
                return "UPDATE"
            if self.cursor == 2:
                self.cfg["open_browser"] = not bool(self.cfg["open_browser"])
                return "UPDATE"
            if self.cursor == 3:
                self._cycle_format(1)
                return "UPDATE"
            if self.cursor == 4 and edit_fn is not None:
                cur_ws = str(self.cfg.get("workspace") or "")
                raw = edit_fn(f"Default Workspace [{cur_ws or 'active dir'}]: ", cur_ws).strip()
                self.cfg["workspace"] = raw
                return "UPDATE"
            if self.cursor == 5:
                self.install_shell = not self.install_shell
                return "UPDATE"
            if self.cursor == 6:
                self.done = True
                self.saved = True
                return "SAVE"
            if self.cursor == 7:
                self.cfg = dict(DEFAULT_USER_CONFIG)
                self.install_shell = True
                self.notice = "Reset to defaults (port 6969)."
                return "RESET"
            if self.cursor == 8:
                self.done = True
                self.saved = False
                return "CANCEL"
        return "NONE"

    def render(self, *, use_color: bool = True) -> str:
        lines: list[str] = []
        for idx, art in enumerate(ORANGE_BANNER):
            if idx < 3:
                lines.append(_orange(art, use_color))
            elif idx < 6:
                lines.append(_deep_orange(art, use_color))
            else:
                lines.append(_amber(art, use_color))

        border = _deep_orange("+" + "-" * 70 + "+", use_color)
        lines.append(border)
        for idx, (label, val) in enumerate(self._rows()):
            is_sel = idx == self.cursor
            pointer = ">> " if is_sel else "   "
            if val:
                body = f"{pointer}{label:<28} : {val}"
            else:
                body = f"{pointer}{label}"
            padded = f"{body:<68}"
            styled = _selected(padded, use_color) if is_sel else (
                _amber(padded, use_color) if idx == 6 else padded
            )
            lines.append(_deep_orange("| ", use_color) + styled + _deep_orange(" |", use_color))
            if idx == 5:
                lines.append(border)
        lines.append(border)
        if self.notice:
            lines.append(_amber(f"  > {self.notice}", use_color))
        lines.append(_dim("  Up/Down: Move  |  Left/Right: Change  |  Enter: Select/Edit  |  Q: Exit", use_color))
        return "\n".join(lines)


def _apply_shell_wrapper(print_fn: Callable[[str], None]) -> None:
    from .shell_setup import detect_shells, get_profile_path, install_to_file, reload_hint, render_hook

    for sh in detect_shells():
        profile = get_profile_path(sh)
        status = install_to_file(profile, render_hook(sh))
        print_fn(f"  [{sh}] {status}: {profile}")
        print_fn(f"         Reload: {reload_hint(sh, profile)}")


def run_setup_wizard(
    *,
    config_path: Path | str | None = None,
    servers_path: Path | str | None = None,
    install_shell: bool | None = None,
    input_fn: Callable[[str], str] = input,
    print_fn: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Run the orange interactive arrow-key setup TUI (falls back to line prompts when non-TTY)."""
    is_custom_path = config_path is not None
    current = load_user_config(config_path)
    default_install_shell = (not is_custom_path) if install_shell is None else install_shell

    # Interactive orange banner + arrow-key menu when running in a real terminal
    if input_fn is input and sys.stdin.isatty() and sys.stdout.isatty():
        use_color = _enable_windows_ansi()
        app = SetupMenuApp(current, install_shell_default=default_install_shell)

        def _edit(prompt: str, _current: str) -> str:
            sys.stdout.write("\x1b[?25h\n")
            sys.stdout.flush()
            try:
                return input(prompt)
            finally:
                sys.stdout.write("\x1b[?25l")
                sys.stdout.flush()

        sys.stdout.write("\x1b[?25l")
        sys.stdout.flush()
        try:
            while not app.done:
                sys.stdout.write("\x1b[2J\x1b[H")
                sys.stdout.write(app.render(use_color=use_color) + "\n")
                sys.stdout.flush()
                app.handle_key(_read_key(), edit_fn=_edit)
        except KeyboardInterrupt:
            app.saved = False
        finally:
            sys.stdout.write("\x1b[?25h\n")
            sys.stdout.flush()

        if not app.saved:
            print_fn("Setup cancelled. No changes were saved.")
            return current

        saved_cfg = save_user_config(app.cfg, config_path)
        saved_srv = sync_default_server_entry(app.cfg, servers_path)
        if app.install_shell and not is_custom_path:
            _apply_shell_wrapper(print_fn)
        print_fn(_amber(f"Saved config : {saved_cfg}", use_color))
        print_fn(_amber(f"SRC default  : {saved_srv} (http://{app.cfg['host']}:{app.cfg['port']})", use_color))
        return app.cfg

    # Non-TTY / automated test line-prompt fallback
    for art in ORANGE_BANNER:
        print_fn(art)
    print_fn("Press Enter to keep default values.\n")

    port_default = int(current["port"])
    while True:
        raw_port = input_fn(f"Studio Port [{port_default}]: ").strip()
        if not raw_port:
            port = port_default
            break
        try:
            parsed = int(raw_port)
            if 1 <= parsed <= 65535:
                port = parsed
                break
        except ValueError:
            pass
        print_fn("  Invalid port. Enter a number between 1 and 65535.")

    host_default = str(current["host"])
    host = input_fn(f"Bind Host [{host_default}]: ").strip() or host_default

    open_default = bool(current["open_browser"])
    open_hint = "Y/n" if open_default else "y/N"
    open_browser = _parse_yes_no(input_fn(f"Auto-open browser on server start? [{open_hint}]: "), open_default)

    fmt_default = str(current["default_export_format"])
    default_fmt = (input_fn(f"Default export format [{fmt_default}]: ").strip().lstrip(".").lower()) or fmt_default

    ws_default = str(current["workspace"])
    ws_label = ws_default if ws_default else "active directory"
    raw_ws = input_fn(f"Default workspace directory [{ws_label}]: ").strip()
    workspace = raw_ws if raw_ws else ws_default

    cfg = {
        "host": host,
        "port": port,
        "open_browser": open_browser,
        "default_export_format": default_fmt,
        "workspace": workspace,
    }

    saved_cfg = save_user_config(cfg, config_path)
    saved_srv = sync_default_server_entry(cfg, servers_path)

    if default_install_shell:
        if _parse_yes_no(input_fn("Install smart `node` shell wrapper now? [Y/n]: "), True):
            _apply_shell_wrapper(print_fn)

    print_fn(f"\nConfiguration saved: {saved_cfg}")
    print_fn(f"Default SRC server : {saved_srv} (http://{host}:{port})")
    return cfg
