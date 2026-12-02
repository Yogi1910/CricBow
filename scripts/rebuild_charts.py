#!/usr/bin/env python
"""Rebuild matplotlib chart PNGs with the current CricBow theme.

Usage:
  python scripts/rebuild_charts.py              # clear + rebuild defaults
  python scripts/rebuild_charts.py --clear-only
  python scripts/rebuild_charts.py --players "V Kohli" "MS Dhoni"
  python scripts/rebuild_charts.py --teams "Mumbai Indians"
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PLAYER_GENERATORS = [
    ("html_runs_balls_per_match", "runs_bar_plot_{}.png"),
    ("png_runs_scored_per_season", "runs_per_season_bar_plot_{}.png"),
    ("plot_runs_and_strike_rate_curve", "plot_runs_and_strike_rate_curve_{}.png"),
    ("plot_dismissals_and_balls_faced_dual_axis", "plot_balls_and_dismissals_{}.png"),
    ("plot_metrics_balls_per_bar_chart", "plot_metrics_balls_per_bar_chart_{}.png"),
    ("plot_dismissal_types_bar", "dismissal_types_bar_chart_{}.png"),
    ("plot_average_runs_by_stadium", "stadium_average_chart_{}.png"),
    ("plot_average_runs_against_teams", "opposition_average_chart_{}.png"),
    ("generate_player_bowler_plots", "bowler_bar_plots_{}.png"),
    ("plot_runs_warm", "runs_warm_{}.png"),
    ("plot_boundaries_for_player", "boundaries_for_player_{}.png"),
]

TEAM_GENERATORS = [
    "generate_average_total_runs_per_inning",
    "generate_average_scores_curves",
    "generate_dismissals_per_period",
    "generate_boxplot_per_season",
]

DEFAULT_PLAYERS = ["V Kohli"]
DEFAULT_TEAMS = ["Mumbai Indians", "Chennai Super Kings"]


def clear_charts() -> int:
    removed = 0
    for folder in (ROOT / "static" / "graph_images", ROOT / "static" / "graph_images_team"):
        folder.mkdir(parents=True, exist_ok=True)
        for path in folder.glob("*.png"):
            path.unlink()
            removed += 1
    return removed


def rebuild_players(names: list[str]) -> None:
    import data_preparation as dp

    for name in names:
        print(f"\n== Player: {name}")
        for fn_name, pattern in PLAYER_GENERATORS:
            filename = pattern.format(name)
            path = ROOT / "static" / "graph_images" / filename
            if path.exists():
                path.unlink()
            fn = getattr(dp, fn_name)
            try:
                print(f"  {fn_name}...", end=" ", flush=True)
                fn(name)
                print("ok" if path.exists() else "skipped")
            except Exception as exc:
                print(f"FAIL ({exc})")


def rebuild_teams(names: list[str]) -> None:
    import data_preparation as dp

    for name in names:
        print(f"\n== Team: {name}")
        for fn_name in TEAM_GENERATORS:
            fn = getattr(dp, fn_name)
            try:
                print(f"  {fn_name}...", end=" ", flush=True)
                fn(name)
                print("ok")
            except Exception as exc:
                print(f"FAIL ({exc})")


def rebuild_squad_churn() -> bool:
    from ipl import generate_squad_churn_chart

    try:
        print("\n== IPL squad churn")
        path = generate_squad_churn_chart(ROOT / "static" / "graph_images" / "total_unique_players_for_team_by_season.png")
        print(f"  saved {path.relative_to(ROOT)}")
        return True
    except Exception as exc:
        print(f"  FAIL ({exc})")
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clear-only", action="store_true", help="Delete cached PNGs and exit")
    parser.add_argument("--no-clear", action="store_true", help="Do not wipe all charts first")
    parser.add_argument("--players", nargs="*", default=None, help="Player names to rebuild")
    parser.add_argument("--teams", nargs="*", default=None, help="Team names to rebuild")
    args = parser.parse_args()

    if not args.no_clear:
        n = clear_charts()
        print(f"Cleared {n} cached chart PNGs")
    if args.clear_only:
        return

    players = DEFAULT_PLAYERS if args.players is None else args.players
    teams = DEFAULT_TEAMS if args.teams is None else args.teams

    if players:
        rebuild_players(players)
    if teams:
        rebuild_teams(teams)
    if not rebuild_squad_churn():
        raise SystemExit(1)
    print("\nDone.")


if __name__ == "__main__":
    main()
