"""Persistent user configuration and interactive setup wizard for NodeLang."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Callable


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


def run_setup_wizard(
    *,
    config_path: Path | str | None = None,
    servers_path: Path | str | None = None,
    install_shell: bool | None = None,
    input_fn: Callable[[str], str] = input,
    print_fn: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Run an interactive setup wizard; pressing Enter keeps the default value."""
    is_custom_path = config_path is not None
    current = load_user_config(config_path)

    print_fn("=== NodeLang Interactive Configuration ===")
    print_fn("Tekan Enter untuk menggunakan nilai default.\n")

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
        print_fn("  Port tidak valid. Masukkan angka 1 - 65535.")

    host_default = str(current["host"])
    host = input_fn(f"Bind Host [{host_default}]: ").strip() or host_default

    open_default = bool(current["open_browser"])
    open_hint = "Y/n" if open_default else "y/N"
    raw_open = input_fn(f"Auto-open browser saat server start? [{open_hint}]: ")
    open_browser = _parse_yes_no(raw_open, open_default)

    fmt_default = str(current["default_export_format"])
    default_fmt = (input_fn(f"Default export format [{fmt_default}]: ").strip().lstrip(".").lower()) or fmt_default

    ws_default = str(current["workspace"])
    ws_label = ws_default if ws_default else "folder aktif saat dijalankan"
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

    should_install_shell = (not is_custom_path) if install_shell is None else install_shell
    if should_install_shell:
        raw_hook = input_fn("Install smart `node` shell wrapper sekarang? [Y/n]: ")
        if _parse_yes_no(raw_hook, True):
            from .shell_setup import detect_shells, get_profile_path, install_to_file, reload_hint, render_hook

            for sh in detect_shells():
                profile = get_profile_path(sh)
                status = install_to_file(profile, render_hook(sh))
                print_fn(f"  [{sh}] {status}: {profile}")
                print_fn(f"         Reload: {reload_hint(sh, profile)}")

    print_fn(f"\nKonfigurasi tersimpan: {saved_cfg}")
    print_fn(f"Default server SRC   : {saved_srv} (http://{host}:{port})")
    return cfg
