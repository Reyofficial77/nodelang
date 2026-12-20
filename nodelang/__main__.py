"""Command-line interface for NodeLang (`python -m nodelang`)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, run_file
from .ast_nodes import format_ast
from .errors import NodeLangError
from .exporters import EXPORT_FORMATS, EXTENSION_TO_FORMAT
from .importers import IMPORT_EXTENSIONS
from .lexer import tokenize
from .lsp_server import run_lsp_stdio
from .parser import parse
from .repl import start_repl
from .shell_setup import (
    SUPPORTED_SHELLS,
    detect_shells,
    get_profile_path,
    install_to_file,
    reload_hint,
    render_hook,
    uninstall_from_file,
)


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass


def _read_source(path_str: str) -> tuple[str, Path]:
    path = Path(path_str)
    if not path.is_file():
        print(f"Error: file not found: {path}", file=sys.stderr)
        sys.exit(1)
    return path.read_text(encoding="utf-8"), path


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args_list = list(sys.argv[1:] if argv is None else argv)

    # Allow shorthand: `python -m nodelang examples/cube.node`
    commands = {
        "run",
        "repl",
        "tokens",
        "ast",
        "formats",
        "lsp",
        "server",
        "src",
        "install-shell",
        "uninstall-shell",
        "shell-hook",
        "-h",
        "--help",
        "-V",
        "--version",
    }
    if args_list and args_list[0] not in commands:
        args_list = ["run", *args_list]

    parser = argparse.ArgumentParser(
        prog="nodelang",
        description="NodeLang v0.1 - 3D-modeling programming language",
    )
    parser.add_argument("-V", "--version", action="version", version=f"NodeLang {__version__}")

    sub = parser.add_subparsers(dest="command")

    p_run = sub.add_parser("run", help="Execute a .node source file")
    p_run.add_argument("file", help="Path to .node file")

    sub.add_parser("repl", help="Start the interactive REPL")

    p_tokens = sub.add_parser("tokens", help="Print token stream for a .node file")
    p_tokens.add_argument("file", help="Path to .node file")

    p_ast = sub.add_parser("ast", help="Print parsed AST for a .node file")
    p_ast.add_argument("file", help="Path to .node file")

    p_formats = sub.add_parser("formats", help="List supported native 3D export/import formats")
    p_formats.add_argument("--check", default=None, help="Check if a specific extension is natively supported")

    sub.add_parser("lsp", help="Start the NodeLang Language Server (LSP over stdio)")

    p_server = sub.add_parser("server", help="Manage NodeLang 3D Studio server (localhost:6969)")
    p_server.add_argument(
        "action",
        choices=("start", "status", "stop", "restart"),
        default="start",
        nargs="?",
        help="Server action",
    )
    p_server.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    p_server.add_argument("--port", type=int, default=6969, help="Bind port (default: 6969)")
    p_server.add_argument("--dir", default=None, help="Initial workspace folder")
    p_server.add_argument("--no-open", action="store_true", help="Do not auto-open browser")

    p_src = sub.add_parser("src", help="Launch NodeLang Server Resource Control (SRC) desktop UI")
    p_src.add_argument("--config", default=None, help="Optional path to custom servers.json config")

    p_install = sub.add_parser(
        "install-shell",
        help="Install smart `node <file>.node` wrapper into shell profile",
    )
    p_install.add_argument(
        "--shell",
        choices=("auto", *SUPPORTED_SHELLS),
        default="auto",
        help="Target shell (default: auto-detect)",
    )

    p_uninstall = sub.add_parser(
        "uninstall-shell",
        help="Remove smart `node <file>.node` wrapper from shell profile",
    )
    p_uninstall.add_argument(
        "--shell",
        choices=("auto", *SUPPORTED_SHELLS),
        default="auto",
        help="Target shell (default: auto-detect)",
    )

    p_hook = sub.add_parser(
        "shell-hook",
        help="Print the smart `node` wrapper snippet for a shell",
    )
    p_hook.add_argument("shell", choices=SUPPORTED_SHELLS, help="Target shell name")

    ns = parser.parse_args(args_list)

    if ns.command is None or ns.command == "repl":
        return start_repl()

    if ns.command == "lsp":
        return run_lsp_stdio()

    if ns.command == "src":
        from .src_control import launch_src_gui

        return launch_src_gui(config_path=Path(ns.config) if ns.config else None)

    if ns.command == "server":
        from .server import restart_studio_server, server_status, start_studio_server, stop_studio_server

        if ns.action == "status":
            return server_status(ns.host, ns.port)
        if ns.action == "stop":
            return stop_studio_server(ns.host, ns.port)
        if ns.action == "restart":
            return restart_studio_server(
                workspace_dir=Path(ns.dir) if ns.dir else Path.cwd(),
                host=ns.host,
                port=ns.port,
                open_browser=not ns.no_open,
            )
        return start_studio_server(
            workspace_dir=Path(ns.dir) if ns.dir else Path.cwd(),
            host=ns.host,
            port=ns.port,
            open_browser=not ns.no_open,
        )

    try:
        if ns.command == "run":
            _, path = _read_source(ns.file)
            run_file(path)
            return 0

        if ns.command == "tokens":
            source, path = _read_source(ns.file)
            for tok in tokenize(source, filename=str(path)):
                lit = f" literal={tok.literal!r}" if tok.literal is not None else ""
                print(f"{tok.span.line}:{tok.span.col}\t{tok.type.name:<14}\t{tok.lexeme!r}{lit}")
            return 0

        if ns.command == "ast":
            source, path = _read_source(ns.file)
            tokens = tokenize(source, filename=str(path))
            program = parse(tokens, source=source)
            print(format_ast(program))
            return 0

        if ns.command == "formats":
            if ns.check is not None:
                ext = ns.check.strip().lower()
                if not ext.startswith("."):
                    ext = "." + ext
                exp = EXTENSION_TO_FORMAT.get(ext)
                imp = ext in IMPORT_EXTENSIONS
                if exp is not None:
                    kind = "export & import" if imp else "export only"
                    print(f"{ext}: supported natively ({kind}) [{exp.key}] - {exp.description}")
                    return 0
                if imp:
                    print(f"{ext}: supported natively (import only)")
                    return 0
                print(f"{ext}: not supported natively yet")
                return 1

            print("Native 3D Export Formats (pure Python stdlib):")
            for fmt in EXPORT_FORMATS:
                exts = ", ".join(fmt.extensions) if fmt.extensions else "(format flag)"
                mode = "binary" if fmt.is_binary else "text"
                print(f"  {fmt.key:<10} {exts:<16} {mode:<6}  {fmt.description}")
            print()
            print("Native 3D Import Formats:")
            print("  " + ", ".join(IMPORT_EXTENSIONS))
            return 0

        if ns.command == "shell-hook":
            print(render_hook(ns.shell))
            return 0

        if ns.command == "install-shell":
            targets = detect_shells() if ns.shell == "auto" else [ns.shell]
            for sh in targets:
                profile = get_profile_path(sh)
                status = install_to_file(profile, render_hook(sh))
                print(f"[{sh}] {status}: {profile}")
                print(f"       Reload with: {reload_hint(sh, profile)}")
            return 0

        if ns.command == "uninstall-shell":
            targets = detect_shells() if ns.shell == "auto" else [ns.shell]
            for sh in targets:
                profile = get_profile_path(sh)
                if uninstall_from_file(profile):
                    print(f"[{sh}] removed wrapper from: {profile}")
                else:
                    print(f"[{sh}] wrapper not found in: {profile}")
            return 0
    except NodeLangError as err:
        print(err.format_diagnostic(), file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
