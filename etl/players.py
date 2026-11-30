"""Derive player helper CSVs from ball-by-ball data."""
from __future__ import annotations

from pathlib import Path

import pandas as pd


def build_bowler_and_batsmen(matches: pd.DataFrame) -> pd.DataFrame:
    """Unique team↔player associations in the 4-column fantasy schema."""
    bowling = (
        matches[["bowling_team", "bowler"]]
        .dropna()
        .drop_duplicates()
        .reset_index(drop=True)
    )
    batting = (
        matches[["batting_team", "striker"]]
        .dropna()
        .drop_duplicates()
        .reset_index(drop=True)
    )
    n = max(len(bowling), len(batting), 1)
    out = pd.DataFrame(index=range(n), columns=[
        "bowling_team", "bowler", "batting_team", "striker"
    ])
    if len(bowling):
        out.iloc[: len(bowling), 0] = bowling["bowling_team"].values
        out.iloc[: len(bowling), 1] = bowling["bowler"].values
    if len(batting):
        out.iloc[: len(batting), 2] = batting["batting_team"].values
        out.iloc[: len(batting), 3] = batting["striker"].values
    return out

def build_purple_orange_players(matches: pd.DataFrame) -> pd.DataFrame:
    """Per-team, per-season Orange Cap (runs) and Purple Cap (wickets) leaders."""
    unwanted = {"retired out", "retired hurt", "run out", "obstructing the field"}
    rows: list[dict] = []
    for team, team_df in matches.groupby("batting_team"):
        # Orange: top scorer while batting for this team each season
        bat = (
            team_df.groupby(["season", "striker"], as_index=False)["runs_off_bat"]
            .sum()
        )
        if bat.empty:
            continue
        orange = bat.loc[bat.groupby("season")["runs_off_bat"].idxmax()]

        bowl_src = matches[matches["bowling_team"] == team]
        wickets = bowl_src[
            bowl_src["wicket_type"].notna()
            & ~bowl_src["wicket_type"].isin(unwanted)
        ]
        bowl = (
            wickets.groupby(["season", "bowler"], as_index=False)
            .size()
            .rename(columns={"size": "wickets"})
        )
        purple_by_season: dict[str, tuple[str, int]] = {}
        if not bowl.empty:
            top = bowl.loc[bowl.groupby("season")["wickets"].idxmax()]
            for _, r in top.iterrows():
                purple_by_season[str(r["season"])] = (r["bowler"], int(r["wickets"]))

        for _, r in orange.iterrows():
            season = str(r["season"])
            bowler, wickets_n = purple_by_season.get(season, ("", 0))
            rows.append(
                {
                    "Team": team,
                    "Season": season,
                    "Batsmen": r["striker"],
                    "Runs": int(r["runs_off_bat"]),
                    "Bowler": bowler,
                    "Wickets": wickets_n,
                }
            )
    return pd.DataFrame(
        rows, columns=["Team", "Season", "Batsmen", "Runs", "Bowler", "Wickets"]
    )


def build_all_players(
    matches: pd.DataFrame, existing_path: Path | None = None
) -> pd.DataFrame:
    """Unique player names; preserve metadata columns from an older file if present."""
    names = pd.unique(
        pd.concat(
            [
                matches["striker"],
                matches["non_striker"],
                matches["bowler"],
                matches["player_dismissed"],
            ],
            ignore_index=True,
        ).dropna()
    )
    base = pd.DataFrame({"player": sorted(str(n) for n in names)})
    meta_cols = ["country", "ipl_team", "batting_style", "age", "debut"]
    for col in meta_cols:
        base[col] = ""

    if existing_path and existing_path.is_file():
        try:
            old = pd.read_csv(existing_path)
        except Exception:
            old = None
        if old is not None and "player" in old.columns:
            old = old.drop_duplicates(subset=["player"], keep="last")
            keep = ["player"] + [c for c in meta_cols if c in old.columns]
            base = base.drop(columns=meta_cols).merge(
                old[keep], on="player", how="left"
            )
            for col in meta_cols:
                if col not in base.columns:
                    base[col] = ""
                else:
                    base[col] = base[col].fillna("")
    return base[["player", *meta_cols]]
