"""One-command rebuild: raw Cricsheet JSON → data/processed + records."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from etl.convert_json import convert_raw_json
from etl.paths import ROOT, SUPPORTED_LEAGUES, processed_dir, raw_json_dir, records_dir
from etl.players import (
    build_all_players,
    build_bowler_and_batsmen,
    build_purple_orange_players,
)


def _fail(msg: str, code: int = 1) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    raise SystemExit(code)


def rebuild(league: str = "ipl", *, refresh_records: bool = True) -> None:
    if league not in SUPPORTED_LEAGUES:
        _fail(
            f"Unsupported league '{league}'. "
            f"Choose from: {', '.join(SUPPORTED_LEAGUES)}"
        )

    raw_dir = raw_json_dir(league)
    if not raw_dir.is_dir():
        _fail(
            f"Missing raw folder: {raw_dir}\n"
            f"Download Cricsheet {league}_json.zip, extract *.json into that path, "
            "then re-run."
        )

    out_dir = processed_dir(league)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"Reading {raw_dir} ...")
    deliveries, match_info, outcomes, summary = convert_raw_json(raw_dir)
    print(
        f"Parsed {summary['matches']} matches, "
        f"{summary['deliveries']} deliveries, "
        f"seasons {summary['season_min']}-{summary['season_max']}"
    )

    matches_path = out_dir / "all_matches.csv"
    info_path = out_dir / "all_match_info.json"
    outcomes_path = out_dir / "all_match_info_from_yaml.csv"
    players_path = out_dir / "all_players.csv"
    pairs_path = out_dir / "bowler_and_batsmen.csv"
    caps_path = out_dir / "purple_orange_players.csv"

    # Prefer merging metadata from previous processed file, else legacy root path.
    legacy_players = ROOT / "data" / "all_players.csv"
    seed_players = players_path if players_path.is_file() else (
        legacy_players if legacy_players.is_file() else None
    )

    print(f"Writing {matches_path} ...")
    deliveries.to_csv(matches_path, index=False)

    print(f"Writing {info_path} ...")
    with open(info_path, "w", encoding="utf-8") as fh:
        json.dump(match_info, fh)

    print(f"Writing {outcomes_path} ...")
    outcomes.to_csv(outcomes_path, index=False)

    print("Building player helper CSVs ...")
    build_all_players(deliveries, seed_players).to_csv(players_path, index=False)
    build_bowler_and_batsmen(deliveries).to_csv(pairs_path, index=False)
    build_purple_orange_players(deliveries).to_csv(caps_path, index=False)

    print(
        f"Wrote processed files to {out_dir}\n"
        f"  matches={summary['matches']}  "
        f"seasons={summary['season_min']}..{summary['season_max']}"
    )

    if refresh_records and league == "ipl":
        _refresh_records()


def _refresh_records() -> None:
    """Regenerate static/records_data CSVs that records.py knows how to build."""
    # Import after files exist so data_cache loaders resolve processed paths.
    import data_cache

    for name in (
        "_load_all_matches",
        "_load_all_match_info",
        "_load_all_players",
        "_load_bowler_and_batsmen",
        "_load_match_info_from_yaml",
        "_load_purple_orange_players",
    ):
        loader = getattr(data_cache, name, None)
        if loader is not None and hasattr(loader, "cache_clear"):
            loader.cache_clear()

    records_dir().mkdir(parents=True, exist_ok=True)
    print(f"Refreshing records under {records_dir()} ...")

    import records

    data = data_cache.get_all_matches()
    records.get_top_run_scorers(data)
    records.get_highest_run_scorers(data)
    records.get_players_with_more_than_100_sixes(data)
    records.get_players_with_more_than_100_fours(data)
    records.most_hundreds(data)
    records.generate_fastest_50_table(data)
    records.most_wickets(data)
    records.best_figures(data)
    records.calculate_bowling_stats(data)
    records.players_with_four_wickets(data)
    records.highest_innings_totals(data)
    print("Records refresh complete.")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Rebuild CricBow processed datasets from Cricsheet JSON."
    )
    parser.add_argument(
        "--league",
        default="ipl",
        choices=SUPPORTED_LEAGUES,
        help="Cricsheet league folder under data/raw/ (default: ipl)",
    )
    parser.add_argument(
        "--skip-records",
        action="store_true",
        help="Do not regenerate static/records_data/*.csv",
    )
    args = parser.parse_args(argv)
    rebuild(league=args.league, refresh_records=not args.skip_records)


if __name__ == "__main__":
    main()
