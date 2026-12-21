"""Interactive terminal UI (TUI) for NodeLang Server Resource Control (`node src-cli`).

Pure Python 3.10+ stdlib. Supports Arrow keys (Up/Down/Left/Right), Tab, Enter,
and single-key shortcuts on Windows (`msvcrt`), macOS, and Linux (`termios`/`tty`).
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from typing import Callable

from .config import load_user_config
from .server import open_browser_url
from .src_control import (
    DEFAULT_CONFIG_PATH,
    SERVER_PRESETS,
    SERVER_TYPES,
    LogEntry,
    ServerConfig,
    ServerManager,
)

GLOBAL_BUTTONS: tuple[str, ...] = ("+ Add Server", "Refresh", "Stop All", "Quit")


def _enable_windows_ansi() -> bool:
    if os.name != "nt":
        return True
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        if handle == 0 or handle == -1:
            return False
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        if not kernel32.SetConsoleMode(handle, mode.value | 0x0004):  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
            return False
        return True
    except Exception:
        return False


def read_key() -> str:
    """Read a single logical keypress cross-platform."""
    if os.name == "nt":
        import msvcrt

        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            code = msvcrt.getwch()
            return {
                "H": "UP",
                "P": "DOWN",
                "K": "LEFT",
                "M": "RIGHT",
            }.get(code, "")
        if ch in ("\r", "\n"):
            return "ENTER"
        if ch == "\x1b":
            return "ESC"
        if ch == "\x03":
            return "CTRL_C"
        if ch == "\t":
            return "TAB"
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
                arrow = sys.stdin.read(1)
                return {
                    "A": "UP",
                    "B": "DOWN",
                    "C": "RIGHT",
                    "D": "LEFT",
                }.get(arrow, "ESC")
            return "ESC"
        if ch in ("\r", "\n"):
            return "ENTER"
        if ch == "\x03":
            return "CTRL_C"
        if ch == "\t":
            return "TAB"
        return ch.lower()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def _ansi(code: str, text: str, use_color: bool) -> str:
    if not use_color:
        return text
    return f"\x1b[{code}m{text}\x1b[0m"


def _clip(text: str, width: int) -> str:
    if len(text) <= width:
        return text
    if width <= 1:
        return text[:width]
    return text[: width - 1] + "~"


class SrcCliApp:
    """Stateful arrow-key + Enter controller for Server Resource Control in the terminal."""

    def __init__(
        self,
        manager: ServerManager,
        *,
        open_url_fn: Callable[[str], object] = open_browser_url,
        prompt_fn: Callable[[str, ServerConfig | None], bool] | None = None,
    ) -> None:
        self.manager = manager
        self.open_url_fn = open_url_fn
        self.prompt_fn = prompt_fn
        self.selected_row: int = 0
        self.selected_col: int = 0
        self.running: bool = True
        self.notice: str = ""

    def _row_buttons(self, row: int) -> list[str]:
        servers = self.manager.servers
        if 0 <= row < len(servers):
            cfg = servers[row]
            st = self.manager.statuses.get(cfg.id)
            primary = "Stop" if (st and st.running) else "Start"
            return [primary, "Restart", "Admin", "Config", "Del"]
        return list(GLOBAL_BUTTONS)

    def _clamp_cursor(self) -> None:
        max_row = len(self.manager.servers)
        self.selected_row = max(0, min(self.selected_row, max_row))
        btns = self._row_buttons(self.selected_row)
        self.selected_col = max(0, min(self.selected_col, len(btns) - 1))

    def handle_key(self, key: str) -> str:
        """Process one key press and return an event tag ('NONE', 'ADD', 'CONFIG', 'QUIT', 'ACTION')."""
        self._clamp_cursor()
        max_row = len(self.manager.servers)

        if key in ("q", "ESC", "CTRL_C"):
            self.running = False
            return "QUIT"

        if key == "UP":
            self.selected_row = max_row if self.selected_row == 0 else self.selected_row - 1
            self._clamp_cursor()
            return "MOVE"

        if key == "DOWN":
            self.selected_row = 0 if self.selected_row == max_row else self.selected_row + 1
            self._clamp_cursor()
            return "MOVE"

        if key in ("LEFT",):
            btns = self._row_buttons(self.selected_row)
            self.selected_col = (self.selected_col - 1) % len(btns)
            return "MOVE"

        if key in ("RIGHT", "TAB"):
            btns = self._row_buttons(self.selected_row)
            self.selected_col = (self.selected_col + 1) % len(btns)
            return "MOVE"

        if key == "r":
            self.manager.refresh_status()
            self.notice = "Status refreshed."
            return "ACTION"

        if key == "a":
            if self.prompt_fn is not None:
                self.prompt_fn("add", None)
                self._clamp_cursor()
                return "ACTION"
            return "ADD"

        if key == "ENTER":
            return self._activate_current()

        return "NONE"

    def _activate_current(self) -> str:
        servers = self.manager.servers
        btns = self._row_buttons(self.selected_row)
        action = btns[self.selected_col]

        if self.selected_row < len(servers):
            cfg = servers[self.selected_row]
            if action == "Start":
                ok, msg = self.manager.start_server(cfg.id)
                self.notice = f"{cfg.name}: {msg}" if ok else f"ERR {cfg.name}: {msg}"
                return "ACTION"
            if action == "Stop":
                ok, msg = self.manager.stop_server(cfg.id)
                self.notice = f"{cfg.name}: {msg}" if ok else f"ERR {cfg.name}: {msg}"
                return "ACTION"
            if action == "Restart":
                ok, msg = self.manager.restart_server(cfg.id)
                self.notice = f"{cfg.name}: {msg}" if ok else f"ERR {cfg.name}: {msg}"
                return "ACTION"
            if action == "Admin":
                if cfg.port > 0:
                    try:
                        self.open_url_fn(cfg.url())
                        self.notice = f"Opened {cfg.url()}"
                    except Exception as exc:
                        self.notice = f"Failed to open browser: {exc}"
                else:
                    self.notice = f"{cfg.name} has no HTTP port configured."
                return "ACTION"
            if action == "Config":
                if self.prompt_fn is not None:
                    self.prompt_fn("config", cfg)
                    self._clamp_cursor()
                    return "ACTION"
                return "CONFIG"
            if action == "Del":
                if cfg.is_default:
                    self.notice = "Default server cannot be deleted."
                else:
                    self.manager.remove_server(cfg.id)
                    self.notice = f"Removed {cfg.name}."
                    self._clamp_cursor()
                return "ACTION"
            return "NONE"

        # Global toolbar row
        if action == "+ Add Server":
            if self.prompt_fn is not None:
                self.prompt_fn("add", None)
                self._clamp_cursor()
                return "ACTION"
            return "ADD"
        if action == "Refresh":
            self.manager.refresh_status()
            self.notice = "Status refreshed."
            return "ACTION"
        if action == "Stop All":
            stopped = 0
            for cfg in list(self.manager.servers):
                st = self.manager.statuses.get(cfg.id)
                if st and st.running:
                    self.manager.stop_server(cfg.id)
                    stopped += 1
            self.notice = f"Stopped {stopped} running server(s)."
            return "ACTION"
        if action == "Quit":
            self.running = False
            return "QUIT"
        return "NONE"

    def _render_compact(self, width: int, *, use_color: bool = True) -> str:
        """Render a compact stacked card layout for narrow terminals (e.g., Termux portrait)."""
        inner = max(32, width - 2)
        border = "+" + "-" * inner + "+"
        lines: list[str] = []

        def row_line(text: str, raw_len: int | None = None) -> str:
            visible = len(text) if raw_len is None else raw_len
            pad = max(0, inner - visible - 2)
            return "| " + text + " " * pad + " |"

        short_labels = {"Start": "Start", "Stop": "Stop", "Restart": "Rst", "Admin": "Web", "Config": "Cfg", "Del": "Del"}
        title = _clip("NodeLang SRC-CLI", inner - 2)
        lines.append(border)
        lines.append(row_line(_ansi("1;36", title, use_color), len(title)))
        lines.append(border)

        for r_idx, cfg in enumerate(self.manager.servers):
            st = self.manager.statuses.get(cfg.id)
            state_str = st.state.upper() if st else "STOPPED"
            port_str = cfg.display_port() or "-"
            badge_plain = f"[{state_str[:4]}]"
            badge_color = "1;32" if state_str == "RUNNING" else ("1;31" if state_str == "ERROR" else "90")
            head_left = _clip(cfg.name, max(8, inner - len(badge_plain) - len(port_str) - 6))
            head_plain = f"{head_left} {badge_plain} :{port_str}"
            head_styled = f"{head_left} {_ansi(badge_color, badge_plain, use_color)} :{port_str}"
            lines.append(row_line(head_styled, len(head_plain)))

            btns = self._row_buttons(r_idx)
            parts_plain: list[str] = []
            parts_styled: list[str] = []
            for c_idx, label in enumerate(btns):
                sl = short_labels.get(label, label)
                is_sel = (self.selected_row == r_idx and self.selected_col == c_idx)
                tok = f">{sl}<" if is_sel else f"[{sl}]"
                parts_plain.append(tok)
                if is_sel:
                    parts_styled.append(_ansi("1;30;47", tok, use_color))
                elif label == "Del" and cfg.is_default:
                    parts_styled.append(_ansi("90", tok, use_color))
                else:
                    parts_styled.append(tok)
            btn_line_plain = " ".join(parts_plain)
            if len(btn_line_plain) <= inner - 2:
                lines.append(row_line(" ".join(parts_styled), len(btn_line_plain)))
            else:
                # Wrap buttons onto 2 lines for ultra-narrow terminals
                mid = (len(parts_plain) + 1) // 2
                l1_p = " ".join(parts_plain[:mid])
                l2_p = " ".join(parts_plain[mid:])
                lines.append(row_line(" ".join(parts_styled[:mid]), len(l1_p)))
                lines.append(row_line(" ".join(parts_styled[mid:]), len(l2_p)))
            lines.append(border)

        g_row = len(self.manager.servers)
        g_short = {"+ Add Server": "Add", "Refresh": "Ref", "Stop All": "Stop", "Quit": "Quit"}
        gp: list[str] = []
        gs: list[str] = []
        for c_idx, label in enumerate(GLOBAL_BUTTONS):
            sl = g_short.get(label, label)
            is_sel = (self.selected_row == g_row and self.selected_col == c_idx)
            tok = f">{sl}<" if is_sel else f"[{sl}]"
            gp.append(tok)
            gs.append(_ansi("1;30;46", tok, use_color) if is_sel else tok)
        g_plain = " ".join(gp)
        if len(g_plain) <= inner - 2:
            lines.append(row_line(" ".join(gs), len(g_plain)))
        else:
            lines.append(row_line(" ".join(gs[:2]), len(" ".join(gp[:2]))))
            lines.append(row_line(" ".join(gs[2:]), len(" ".join(gp[2:]))))
        lines.append(border)

        if self.notice:
            msg = _clip(self.notice, inner - 2)
            lines.append(row_line(msg, len(msg)))
        recent = self.manager.logs[-3:]
        for entry in recent:
            raw = _clip(f"[{entry.source}] {entry.message}", inner - 2)
            lines.append(row_line(raw, len(raw)))
        legend = _clip("Arrows:Move Enter:Click Q:Quit", inner - 2)
        lines.append(row_line(_ansi("90", legend, use_color), len(legend)))
        lines.append(border)
        return "\n".join(lines)

    def render(self, width: int = 104, *, use_color: bool = True) -> str:
        """Render one bordered terminal frame with perfectly aligned right borders."""
        self._clamp_cursor()
        if width < 86:
            return self._render_compact(width, use_color=use_color)
        # Compute required inner width so action button rows never overflow the border
        min_inner = max(72, width - 2)
        for r_idx, cfg in enumerate(self.manager.servers):
            btns = self._row_buttons(r_idx)
            btn_w = len(" ".join(f"> {b} <" if (self.selected_row == r_idx and self.selected_col == c) else f"[ {b} ]" for c, b in enumerate(btns)))
            row_w = 18 + 1 + 9 + 2 + 1 + 8 + 1 + 7 + 1 + btn_w + 2
            if row_w > min_inner:
                min_inner = row_w
        inner = min_inner
        border = "+" + "-" * inner + "+"
        lines: list[str] = []

        def row_line(text: str, raw_len: int | None = None) -> str:
            visible = len(text) if raw_len is None else raw_len
            pad = max(0, inner - visible - 2)
            return "| " + text + " " * pad + " |"

        title = "NodeLang Server Resource Control (SRC-CLI)"
        cfg_note = str(self.manager.config_path)
        lines.append(border)
        lines.append(row_line(_ansi("1;36", title, use_color), len(title)))
        meta = _clip(f"Config: {cfg_note}", inner - 2)
        lines.append(row_line(_ansi("90", meta, use_color), len(meta)))
        lines.append(border)

        header = f"{'Module':<18} {'Status':<11} {'PID':<8} {'Port':<7} Actions"
        lines.append(row_line(_ansi("1", header, use_color), len(header)))
        lines.append(border)

        for r_idx, cfg in enumerate(self.manager.servers):
            st = self.manager.statuses.get(cfg.id)
            state_str = st.state.upper() if st else "STOPPED"
            pid_str = str(st.pid) if (st and st.pid) else "-"
            port_str = cfg.display_port() or "-"
            name_cell = f"{_clip(cfg.name, 17):<18}"
            badge_plain = f"[{state_str:<7}]"
            if state_str == "RUNNING":
                badge = _ansi("1;32", badge_plain, use_color)
            elif state_str in ("ERROR",):
                badge = _ansi("1;31", badge_plain, use_color)
            elif state_str in ("STARTING", "STOPPING", "RESTARTING"):
                badge = _ansi("1;33", badge_plain, use_color)
            else:
                badge = _ansi("90", badge_plain, use_color)

            btns = self._row_buttons(r_idx)
            btn_plain_parts: list[str] = []
            btn_render_parts: list[str] = []
            for c_idx, label in enumerate(btns):
                is_sel = (self.selected_row == r_idx and self.selected_col == c_idx)
                is_disabled = (label == "Del" and cfg.is_default)
                token = f"> {label} <" if is_sel else f"[ {label} ]"
                btn_plain_parts.append(token)
                if is_sel:
                    btn_render_parts.append(_ansi("1;30;47", token, use_color))
                elif is_disabled:
                    btn_render_parts.append(_ansi("90", token, use_color))
                else:
                    btn_render_parts.append(token)

            plain_len = 18 + 1 + len(badge_plain) + 2 + 1 + 8 + 1 + 7 + 1 + len(" ".join(btn_plain_parts))
            row_text = (
                f"{name_cell} {badge}  {pid_str:<8} {port_str:<7} " + " ".join(btn_render_parts)
            )
            if self.selected_row == r_idx:
                row_text = _ansi("36", "", use_color) + row_text
            lines.append(row_line(row_text, plain_len))

        lines.append(border)

        # Global toolbar row
        g_row = len(self.manager.servers)
        g_plain_parts: list[str] = []
        g_render_parts: list[str] = []
        for c_idx, label in enumerate(GLOBAL_BUTTONS):
            is_sel = (self.selected_row == g_row and self.selected_col == c_idx)
            token = f"> {label} <" if is_sel else f"[ {label} ]"
            g_plain_parts.append(token)
            if is_sel:
                g_render_parts.append(_ansi("1;30;46", token, use_color))
            else:
                g_render_parts.append(token)
        g_prefix = "Global:  "
        lines.append(
            row_line(
                g_prefix + "  ".join(g_render_parts),
                len(g_prefix) + len("  ".join(g_plain_parts)),
            )
        )
        lines.append(border)

        # Notice / Recent logs
        log_title = "Recent Logs" + (f"  --  {_clip(self.notice, inner - 18)}" if self.notice else "")
        lines.append(row_line(_ansi("1", log_title, use_color), len(log_title)))
        recent: list[LogEntry] = self.manager.logs[-6:]
        if not recent:
            lines.append(row_line(_ansi("90", "(no log entries yet)", use_color), len("(no log entries yet)")))
        else:
            for entry in recent:
                raw_log = _clip(f"{entry.timestamp} [{entry.source}] {entry.message}", inner - 2)
                if entry.level == "ERR":
                    styled = _ansi("31", raw_log, use_color)
                elif entry.level == "OK":
                    styled = _ansi("32", raw_log, use_color)
                elif entry.level == "WARN":
                    styled = _ansi("33", raw_log, use_color)
                else:
                    styled = raw_log
                lines.append(row_line(styled, len(raw_log)))

        lines.append(border)
        legend = "Arrows: Navigate | Enter: Click | R: Refresh | A: Add Server | Q/Esc: Quit"
        lines.append(row_line(_ansi("90", legend, use_color), len(legend)))
        lines.append(border)
        return "\n".join(lines)


def _interactive_server_prompt(manager: ServerManager, mode: str, target: ServerConfig | None) -> bool:
    print()
    if mode == "add":
        print("=== Add Server (Enter = default) ===")
        types_str = "/".join(SERVER_TYPES)
        s_type = (input(f"Type ({types_str}) [nodelang]: ").strip().lower()) or "nodelang"
        if s_type not in SERVER_TYPES:
            s_type = "custom"
        preset = SERVER_PRESETS[s_type]
        name = input(f"Name [{preset['name']}]: ").strip() or str(preset["name"])
        host = input(f"Host [{preset['host']}]: ").strip() or str(preset["host"])
        default_port = manager.next_available_port(int(preset["port"]))
        raw_port = input(f"Port [{default_port}]: ").strip()
        port = int(raw_port) if raw_port else default_port
        default_ws = str(Path.cwd())
        workspace = input(f"Workspace [{default_ws}]: ").strip() or default_ws
        cmd_default = str(preset["start_command"])
        prompt_cmd = f"Start command [{cmd_default or 'built-in'}]: "
        start_cmd = input(prompt_cmd).strip() or cmd_default
        try:
            manager.add_server(
                name,
                host,
                port,
                workspace,
                server_type=s_type,
                start_command=start_cmd,
            )
            return True
        except Exception as exc:
            print(f"Error: {exc}")
            input("Press Enter to continue...")
            return False

    if mode == "config" and target is not None:
        print(f"=== Configure '{target.name}' (Enter = keep current) ===")
        name = input(f"Name [{target.name}]: ").strip() or target.name
        host = input(f"Host [{target.host}]: ").strip() or target.host
        raw_port = input(f"Port [{target.port}]: ").strip()
        port = int(raw_port) if raw_port else target.port
        workspace = input(f"Workspace [{target.workspace}]: ").strip() or target.workspace
        start_cmd = input(f"Start command [{target.start_command or 'built-in'}]: ").strip()
        if not start_cmd:
            start_cmd = target.start_command
        try:
            manager.update_server(
                target.id,
                name=name,
                host=host,
                port=port,
                workspace=workspace,
                start_command=start_cmd,
            )
            return True
        except Exception as exc:
            print(f"Error: {exc}")
            input("Press Enter to continue...")
            return False

    return False


def launch_src_cli(
    config_path: Path | str | None = None,
    *,
    once: bool = False,
) -> int:
    """Launch the interactive arrow-key SRC terminal control panel."""
    if config_path is None:
        # Ensure defaults match saved user config on first launch
        _ = load_user_config()
        resolved_cfg: Path = DEFAULT_CONFIG_PATH
    else:
        resolved_cfg = Path(config_path)

    manager = ServerManager(config_path=resolved_cfg)
    interactive = (not once) and sys.stdin.isatty() and sys.stdout.isatty()
    use_color = _enable_windows_ansi() if sys.stdout.isatty() else False

    if not interactive:
        cols = shutil.get_terminal_size((104, 24)).columns
        app = SrcCliApp(manager)
        print(app.render(width=cols, use_color=use_color))
        return 0

    def _prompt(mode: str, target: ServerConfig | None) -> bool:
        sys.stdout.write("\x1b[?25h\n")
        sys.stdout.flush()
        ok = _interactive_server_prompt(manager, mode, target)
        sys.stdout.write("\x1b[?25l")
        sys.stdout.flush()
        return ok

    app = SrcCliApp(manager, prompt_fn=_prompt)
    sys.stdout.write("\x1b[?25l")
    sys.stdout.flush()
    try:
        while app.running:
            cols = shutil.get_terminal_size((104, 24)).columns
            sys.stdout.write("\x1b[2J\x1b[H")
            sys.stdout.write(app.render(width=cols, use_color=use_color) + "\n")
            sys.stdout.flush()
            key = read_key()
            app.handle_key(key)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write("\x1b[?25h\n")
        sys.stdout.flush()
    return 0
