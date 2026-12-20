"""Interactive REPL for NodeLang."""

from __future__ import annotations

try:
    import readline  # noqa: F401 - enables history & line editing on Linux/macOS
except ImportError:
    pass

from .errors import NodeLangError
from .interpreter import BuiltinFunction, Interpreter, _format_value
from .lexer import tokenize
from .parser import parse

_HELP_TEXT = """Commands:
  :help     Show this help message
  :vars     List user-defined variables and functions
  :clear    Reset interpreter state
  :exit     Exit the REPL (also: quit)

Tip:
  Pipelines work inline or across lines:
    cube(4) -> move(0, 2, 0) -> export("out/cube.obj")"""


def _ends_with_pipeline_colon(source: str) -> bool:
    """Return True if the last non-empty line ends with ':' outside strings/comments."""
    lines = source.splitlines()
    for line in reversed(lines):
        # Strip inline // or # comments outside strings
        in_string = False
        cleaned = []
        i = 0
        while i < len(line):
            ch = line[i]
            if in_string:
                cleaned.append(ch)
                if ch == "\\" and i + 1 < len(line):
                    cleaned.append(line[i + 1])
                    i += 2
                    continue
                if ch == '"':
                    in_string = False
                i += 1
                continue
            if ch == '"':
                in_string = True
                cleaned.append(ch)
            elif ch == "#" or (ch == "/" and i + 1 < len(line) and line[i + 1] == "/"):
                break
            else:
                cleaned.append(ch)
            i += 1
        trimmed = "".join(cleaned).strip()
        if not trimmed:
            continue
        return trimmed.endswith(":")
    return False


def _needs_more_input(source: str) -> bool:
    """Return True if brackets are open or an indented ':' pipeline block is active."""
    depth = 0
    in_string = False
    i = 0
    n = len(source)
    while i < n:
        ch = source[i]
        if in_string:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
        elif ch == "#" or (ch == "/" and i + 1 < n and source[i + 1] == "/"):
            while i < n and source[i] != "\n":
                i += 1
            continue
        elif ch == "/" and i + 1 < n and source[i + 1] == "*":
            i += 2
            while i + 1 < n and not (source[i] == "*" and source[i + 1] == "/"):
                i += 1
            i += 2
            continue
        elif ch in "({[":
            depth += 1
        elif ch in ")}]":
            depth -= 1
        i += 1
    if depth > 0:
        return True
    lines = source.splitlines()
    if lines and not lines[-1].strip():
        return False
    if _ends_with_pipeline_colon(source):
        return True
    if lines and lines[-1][:1] in (" ", "\t"):
        # Walk backwards over indented lines to see if they belong to a ':' header
        for idx in range(len(lines) - 2, -1, -1):
            candidate = lines[idx]
            if not candidate.strip():
                continue
            if candidate[:1] in (" ", "\t"):
                continue
            return _ends_with_pipeline_colon(candidate)
    return False


def start_repl() -> int:
    print("NodeLang v0.1.0 REPL (type :help for commands, :exit to quit)")
    interp = Interpreter()
    buffer: list[str] = []

    while True:
        prompt = "...  " if buffer else "node> "
        try:
            line = input(prompt)
        except EOFError:
            print()
            return 0
        except KeyboardInterrupt:
            print()
            if buffer:
                buffer.clear()
                continue
            return 0

        stripped = line.strip()
        if not buffer:
            if stripped in (":exit", ":quit", "quit", "exit"):
                return 0
            if stripped == ":help":
                print(_HELP_TEXT)
                continue
            if stripped == ":clear":
                interp = Interpreter()
                print("State cleared.")
                continue
            if stripped == ":vars":
                items = [
                    (k, v)
                    for k, v in sorted(interp.globals.values.items())
                    if not isinstance(v, BuiltinFunction) and k not in ("PI", "pi", "TAU")
                ]
                if not items:
                    print("(no user variables)")
                else:
                    for k, v in items:
                        print(f"  {k} = {_format_value(v)}")
                continue
            if not stripped:
                continue

        buffer.append(line)
        source = "\n".join(buffer)
        if _needs_more_input(source):
            continue

        buffer.clear()
        try:
            tokens = tokenize(source, filename="<repl>")
            program = parse(tokens, source=source)
            result = interp.execute(program, source=source, filename="<repl>")
            if result is not None:
                print(_format_value(result))
        except NodeLangError as err:
            print(err.format_diagnostic())
