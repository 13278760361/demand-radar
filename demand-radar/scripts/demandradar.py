#!/usr/bin/env python3
"""Entry point for the Demand Radar CLI.

Run from the skill directory:
    python scripts/demandradar.py --help
"""
from __future__ import annotations

import sys
from pathlib import Path

# When invoked as ``python scripts/demandradar.py``, Python puts ``scripts``
# on sys.path, so the package next to this file is importable.
from demandradar.cli import main


def _force_utf8() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


if __name__ == "__main__":
    _force_utf8()
    raise SystemExit(main())
