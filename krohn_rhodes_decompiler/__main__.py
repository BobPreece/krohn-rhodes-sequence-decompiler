"""CLI entrypoint supporting both `python3 -m krohn_rhodes_decompiler` and `python3 -I krohn_rhodes_decompiler`."""

from __future__ import annotations

from pathlib import Path
import sys

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from krohn_rhodes_decompiler.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
