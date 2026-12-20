#!/usr/bin/env sh
set -eu

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

if command -v python3 >/dev/null 2>&1; then
  PY="python3"
elif command -v python >/dev/null 2>&1; then
  PY="python"
else
  echo "Error: Python 3.10+ not found. Please install Python first." >&2
  exit 1
fi

echo "Installing NodeLang from: $SCRIPT_DIR"
if ! "$PY" -m pip install -e "$SCRIPT_DIR" --no-build-isolation --no-deps; then
  if ! "$PY" -m pip install -e "$SCRIPT_DIR"; then
    echo "" >&2
    echo "pip install failed (common on externally-managed Debian/Ubuntu/Homebrew Python)." >&2
    echo "Try using a virtualenv or run:" >&2
    echo "  $PY -m pip install --break-system-packages -e \"$SCRIPT_DIR\"" >&2
    exit 1
  fi
fi

"$PY" -m nodelang install-shell
echo ""
echo "Done! Restart your terminal (or run the reload command above), then test:"
echo "  node examples/cube.node"
echo "  node -v"
