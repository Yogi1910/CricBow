"""In-memory loaders for hot datasets. Avoids re-reading large CSVs/JSON per request."""
from __future__ import annotations

import json
import os
import sys
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
PROCESSED = ROOT / "data" / "processed"

# Files the Flask app needs for core analytics routes (under data/processed/)
REQUIRED_FILES = (
    "all_matches.csv",
    "all_match_info.json",
    "all_match_info_from_yaml.csv",
    "all_players.csv",
    "bowler_and_batsmen.csv",
    "purple_orange_players.csv",
)

_GRAPH_DIR = ROOT / "static" / "graph_images"

_MATCH_CAT_COLS = (
    "venue",
    "batting_team",
    "bowling_team",
    "striker",
    "non_striker",
    "bowler",
    "wicket_type",
    "player_dismissed",
    "other_wicket_type",
    "other_player_dismissed",
)


def data_path(*parts: str) -> Path:
    """Absolute path under the project root (cwd-independent)."""
    return ROOT.joinpath(*parts)


def processed_path(*parts: str) -> Path:
    """Absolute path under data/processed/."""
    return PROCESSED.joinpath(*parts)


def missing_required_files() -> list[str]:
    return [rel for rel in REQUIRED_FILES if not processed_path(rel).is_file()]


def require_file(rel: str) -> Path:
    path = processed_path(rel)
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing required data file: data/processed/{rel}\n"
            f"Expected at: {path}\n"
            "Place Cricsheet JSON under data/raw/ipl_json/ then run:\n"
            "  python scripts/rebuild_data.py\n"
            "See README.md (Monthly data update)."
        )
    return path


def print_data_status(*, stream=None) -> bool:
    """Print a checklist of required files. Returns True if all present."""
    stream = stream or sys.stdout
    missing = missing_required_files()
    stream.write("CricBow data check (data/processed/)\n")
    for rel in REQUIRED_FILES:
        mark = "OK" if processed_path(rel).is_file() else "MISSING"
        stream.write(f"  [{mark}] data/processed/{rel}\n")
    if missing:
        stream.write(
            "\nFix: extract Cricsheet ipl_json into data/raw/ipl_json/ "
            "then run: python scripts/rebuild_data.py\n"
        )
        return False
    stream.write("\nAll required data files are present.\n")
    return True


def _optimize_matches(df: pd.DataFrame) -> pd.DataFrame:
    """Downcast numerics / categoricals — cuts RAM ~3x for multi-worker deploys."""
    for col in _MATCH_CAT_COLS:
        if col in df.columns:
            df[col] = df[col].astype("category")
    if "match_id" in df.columns:
        df["match_id"] = pd.to_numeric(df["match_id"], downcast="integer")
    if "innings" in df.columns:
        df["innings"] = pd.to_numeric(df["innings"], downcast="integer")
    for col in ("runs_off_bat", "extras"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], downcast="integer")
    for col in ("wides", "noballs", "byes", "legbyes", "penalty"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], downcast="float")
    return df


@lru_cache(maxsize=1)
def _load_all_matches() -> pd.DataFrame:
    path = require_file("all_matches.csv")
    df = pd.read_csv(path, dtype={"season": str, "ball": str, "start_date": str})
    return _optimize_matches(df)


def get_all_matches(*, copy: bool = False) -> pd.DataFrame:
    """Cached ball-by-ball frame. Treat as read-only unless copy=True."""
    df = _load_all_matches()
    return df.copy() if copy else df


@lru_cache(maxsize=1)
def _load_all_match_info() -> dict:
    path = require_file("all_match_info.json")
    with open(path, "r", encoding="utf-8") as json_file:
        return json.load(json_file)


def get_all_match_info() -> dict:
    # Read-only shared map (do not mutate values in request handlers).
    return _load_all_match_info()


@lru_cache(maxsize=1)
def _load_all_players() -> pd.DataFrame:
    return pd.read_csv(require_file("all_players.csv"))


def get_all_players(*, copy: bool = False) -> pd.DataFrame:
    df = _load_all_players()
    return df.copy() if copy else df


@lru_cache(maxsize=1)
def _load_bowler_and_batsmen() -> pd.DataFrame:
    return pd.read_csv(require_file("bowler_and_batsmen.csv"))


def get_bowler_and_batsmen(*, copy: bool = False) -> pd.DataFrame:
    df = _load_bowler_and_batsmen()
    return df.copy() if copy else df


@lru_cache(maxsize=1)
def _load_match_info_from_yaml() -> pd.DataFrame:
    # Filename kept for compatibility; content is built from JSON outcomes.
    return pd.read_csv(require_file("all_match_info_from_yaml.csv"))


def get_match_info_from_yaml(*, copy: bool = False) -> pd.DataFrame:
    df = _load_match_info_from_yaml()
    return df.copy() if copy else df


@lru_cache(maxsize=1)
def _load_purple_orange_players() -> pd.DataFrame:
    return pd.read_csv(require_file("purple_orange_players.csv"))


def get_purple_orange_players(*, copy: bool = False) -> pd.DataFrame:
    df = _load_purple_orange_players()
    return df.copy() if copy else df


def warm_caches() -> None:
    """Load hot datasets into memory (safe to call more than once)."""
    get_all_matches()
    get_all_match_info()
    get_all_players()
    get_bowler_and_batsmen()


def plot_path(filename: str) -> str:
    return str(_GRAPH_DIR / filename)


def plot_exists(filename: str) -> bool:
    """True if a cached player graph image is already on disk."""
    return (_GRAPH_DIR / filename).is_file()


def artifact_exists(path: str) -> bool:
    """True if any project-relative artifact path already exists."""
    return data_path(path).is_file() if not os.path.isabs(path) else os.path.isfile(path)


def ensure_graph_dir() -> None:
    _GRAPH_DIR.mkdir(parents=True, exist_ok=True)
    (ROOT / "static" / "graph_images_team").mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    ok = print_data_status()
    raise SystemExit(0 if ok else 1)
