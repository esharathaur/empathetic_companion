"""Entry point to launch the Solace empathetic AI companion web application."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from companion.server import run_server  # noqa: E402


if __name__ == "__main__":
    run_server()
