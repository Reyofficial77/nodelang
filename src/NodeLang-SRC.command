#!/usr/bin/env sh
set -eu
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
if [ -x "$SCRIPT_DIR/nodelang-src" ]; then
    exec "$SCRIPT_DIR/nodelang-src" "$@"
fi
if [ -x "$SCRIPT_DIR/rust/target/release/nodelang-src" ]; then
    exec "$SCRIPT_DIR/rust/target/release/nodelang-src" "$@"
fi
cd "$REPO_ROOT"
exec python3 -m nodelang src "$@"
