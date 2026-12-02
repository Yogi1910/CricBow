#!/usr/bin/env python
"""CLI entry: python scripts/rebuild_data.py [--league ipl]."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from etl.rebuild import main

if __name__ == "__main__":
    main()
