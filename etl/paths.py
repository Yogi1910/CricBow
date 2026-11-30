"""League-aware raw / processed paths (file-based, no DB)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Known Cricsheet league folder names under data/raw/<league>_json/
SUPPORTED_LEAGUES = ("ipl",)


def raw_json_dir(league: str = "ipl") -> Path:
    return ROOT / "data" / "raw" / f"{league}_json"


def processed_dir(league: str = "ipl") -> Path:
    # IPL stays the app default under data/processed/ (no league subfolder).
    # Other leagues can use data/processed/<league>/ later without breaking IPL.
    if league == "ipl":
        return ROOT / "data" / "processed"
    return ROOT / "data" / "processed" / league


def records_dir() -> Path:
    return ROOT / "static" / "records_data"
