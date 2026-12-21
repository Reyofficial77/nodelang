"""Cross-platform shell wrapper installer for NodeLang (`node <file>.node`, `node server start`)."""

from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path

MARKER_START = "# >>> nodelang smart wrapper >>>"
MARKER_END = "# <<< nodelang smart wrapper <<<"

SUPPORTED_SHELLS: tuple[str, ...] = ("bash", "zsh", "fish", "powershell", "pwsh")

_POSIX_HOOK = f"""{MARKER_START}
node() {{
  case "${{1:-}}" in
    *.node|*.NODE)
      command nodelang "$@"
      return $?
      ;;
    *.ns|*.NS)
      command node-rust run "$@"
      return $?
      ;;
    migrate)
      command nodelang "$@"
      return $?
      ;;
    import)
      command node-rust "$@"
      return $?
      ;;
    server)
      case "${{2:-}}" in
        start|stop|restart|status)
          command nodelang "$@"
          return $?
          ;;
      esac
      ;;
    src|src-cli|setup)
      command nodelang "$@"
      return $?
      ;;
    run|tokens|ast)
      case "${{2:-}}" in
        *.node|*.NODE)
          command nodelang "$@"
          return $?
          ;;
        *.ns|*.NS)
          command node-rust "$@"
          return $?
          ;;
      esac
      ;;
  esac
  command node "$@"
}}
{MARKER_END}"""

_FISH_HOOK = f"""{MARKER_START}
function node --wraps=node
    if test (count $argv) -ge 1; and string match -qi '*.node' -- $argv[1]
        command nodelang $argv
        return $status
    else if test (count $argv) -ge 1; and string match -qi '*.ns' -- $argv[1]
        command node-rust run $argv
        return $status
    else if test (count $argv) -ge 1; and test "$argv[1]" = "migrate"
        command nodelang $argv
        return $status
    else if test (count $argv) -ge 1; and test "$argv[1]" = "import"
        command node-rust $argv
        return $status
    else if test (count $argv) -ge 2; and test "$argv[1]" = "server"; and contains -- $argv[2] start stop restart status
        command nodelang $argv
        return $status
    else if test (count $argv) -ge 1; and contains -- $argv[1] src src-cli setup
        command nodelang $argv
        return $status
    else if test (count $argv) -ge 2; and contains -- $argv[1] run tokens ast; and string match -qi '*.node' -- $argv[2]
        command nodelang $argv
        return $status
    else if test (count $argv) -ge 2; and test "$argv[1]" = "run"; and string match -qi '*.ns' -- $argv[2]
        command node-rust $argv
        return $status
    end
    command node $argv
end
{MARKER_END}"""

_POWERSHELL_HOOK = f"""{MARKER_START}
function node {{
    if ($args.Count -ge 1 -and ($args[0] -is [string])) {{
        $first = $args[0].ToLower()
        if ($first.EndsWith('.node')) {{
            & nodelang @args
            return
        }}
        if ($first.EndsWith('.ns')) {{
            & node-rust run @args
            return
        }}
        if ($first -in @('migrate', 'src', 'src-cli', 'setup')) {{
            & nodelang @args
            return
        }}
        if ($first -eq 'import') {{
            & node-rust @args
            return
        }}
        if ($args.Count -ge 2 -and $first -eq 'server' -and ($args[1] -in @('start', 'stop', 'restart', 'status'))) {{
            & nodelang @args
            return
        }}
        if ($args.Count -ge 2 -and ($first -in @('run', 'tokens', 'ast')) -and ($args[1] -is [string]) -and $args[1].ToLower().EndsWith('.node')) {{
            & nodelang @args
            return
        }}
        if ($args.Count -ge 2 -and $first -eq 'run' -and ($args[1] -is [string]) -and $args[1].ToLower().EndsWith('.ns')) {{
            & node-rust @args
            return
        }}
    }}

    $realNode = Get-Command -Name node -CommandType Application -ErrorAction SilentlyContinue |
        Where-Object {{ $_.Source -notmatch '\\.(cmd|bat|ps1)$' }} |
        Select-Object -First 1 -ExpandProperty Source
    if ($realNode) {{
        & $realNode @args
    }} else {{
        Write-Error "Node.js executable not found in PATH."
    }}
}}
{MARKER_END}"""

_BLOCK_RE = re.compile(
    rf"{re.escape(MARKER_START)}.*?{re.escape(MARKER_END)}",
    re.DOTALL,
)


def render_hook(shell: str) -> str:
    """Return the fenced smart `node` wrapper snippet for the given shell."""
    key = shell.lower()
    if key in ("bash", "zsh"):
        return _POSIX_HOOK
    if key == "fish":
        return _FISH_HOOK
    if key in ("powershell", "pwsh"):
        return _POWERSHELL_HOOK
    raise ValueError(
        f"Unsupported shell '{shell}'. Choose one of: {', '.join(SUPPORTED_SHELLS)}"
    )


def get_profile_path(
    shell: str,
    *,
    home: Path | None = None,
    platform: str | None = None,
) -> Path:
    """Resolve the standard profile file path for a shell on the target OS."""
    key = shell.lower()
    home_dir = Path.home() if home is None else home
    plat = sys.platform if platform is None else platform

    if key == "bash":
        if plat == "darwin":
            bash_profile = home_dir / ".bash_profile"
            bashrc = home_dir / ".bashrc"
            if bash_profile.exists() and not bashrc.exists():
                return bash_profile
        return home_dir / ".bashrc"

    if key == "zsh":
        return home_dir / ".zshrc"

    if key == "fish":
        return home_dir / ".config" / "fish" / "conf.d" / "nodelang.fish"

    if key == "powershell":
        return home_dir / "Documents" / "WindowsPowerShell" / "Microsoft.PowerShell_profile.ps1"

    if key == "pwsh":
        if plat == "win32":
            return home_dir / "Documents" / "PowerShell" / "Microsoft.PowerShell_profile.ps1"
        return home_dir / ".config" / "powershell" / "Microsoft.PowerShell_profile.ps1"

    raise ValueError(
        f"Unsupported shell '{shell}'. Choose one of: {', '.join(SUPPORTED_SHELLS)}"
    )


def detect_shells(
    *,
    home: Path | None = None,
    platform: str | None = None,
    env_shell: str | None = None,
) -> list[str]:
    """Detect the shell profile(s) to configure for the current environment."""
    home_dir = Path.home() if home is None else home
    plat = sys.platform if platform is None else platform

    if plat == "win32":
        shells = ["powershell"]
        if shutil.which("pwsh") or (home_dir / "Documents" / "PowerShell").exists():
            shells.append("pwsh")
        return shells

    shell_var = os.environ.get("SHELL", "") if env_shell is None else env_shell
    shell_name = Path(shell_var).name.lower() if shell_var else ""

    if shell_name in ("zsh", "bash", "fish"):
        return [shell_name]

    if plat == "darwin":
        return ["zsh"]
    return ["bash"]


def reload_hint(shell: str, path: Path) -> str:
    """Return a concise command users can run to activate the updated profile."""
    key = shell.lower()
    if key in ("powershell", "pwsh"):
        return ". $PROFILE"
    if key == "fish":
        return f"source {path}"
    return f"source ~/{path.name}" if path.parent == Path.home() else f"source {path}"


def install_to_file(path: Path, block: str) -> str:
    """Idempotently write or update a fenced wrapper block in a shell profile.

    Returns one of: "created", "updated", or "unchanged".
    """
    clean_block = block.replace("\r\n", "\n").strip()

    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(clean_block + "\n", encoding="utf-8", newline="\n")
        return "created"

    existing = path.read_text(encoding="utf-8").replace("\r\n", "\n")

    if _BLOCK_RE.search(existing):
        updated = _BLOCK_RE.sub(clean_block, existing)
        if updated == existing:
            return "unchanged"
        if not updated.endswith("\n"):
            updated += "\n"
        path.write_text(updated, encoding="utf-8", newline="\n")
        return "updated"

    prefix = existing
    if prefix and not prefix.endswith("\n"):
        prefix += "\n"
    if prefix and not prefix.endswith("\n\n"):
        prefix += "\n"

    path.write_text(prefix + clean_block + "\n", encoding="utf-8", newline="\n")
    return "updated"


def uninstall_from_file(path: Path) -> bool:
    """Remove only the fenced NodeLang wrapper block from a shell profile."""
    if not path.exists():
        return False

    existing = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    if not _BLOCK_RE.search(existing):
        return False

    cleaned = _BLOCK_RE.sub("", existing)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip("\n")
    if cleaned:
        cleaned += "\n"
    path.write_text(cleaned, encoding="utf-8", newline="\n")
    return True
