"""Double-click launcher for NodeLang Server Resource Control (SRC) with no console window."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from nodelang.src_control import launch_src_gui  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(launch_src_gui())
