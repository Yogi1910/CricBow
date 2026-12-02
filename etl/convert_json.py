"""Convert Cricsheet match JSON files into app-facing tables."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator

import pandas as pd

from etl.aliases import normalize_season, normalize_team, normalize_venue

DELIVERY_COLUMNS = [
    "match_id",
    "season",
    "start_date",
    "venue",
    "innings",
    "ball",
    "batting_team",
    "bowling_team",
    "striker",
    "non_striker",
    "bowler",
    "runs_off_bat",
    "extras",
    "wides",
    "noballs",
    "byes",
    "legbyes",
    "penalty",
    "wicket_type",
    "player_dismissed",
    "other_wicket_type",
    "other_player_dismissed",
]

OUTCOME_COLUMNS = [
    "match_id",
    "date",
    "winner",
    "by",
    "teams",
    "venue",
    "toss_winner",
    "toss_decision",
    "1st innings team",
    "1st innings score",
    "2nd innings team",
    "2nd innings score",
    "Fours_1",
    "Fours_2",
    "Sixes_1",
    "Sixes_2",
]


def iter_match_json_files(raw_dir: Path) -> list[Path]:
    files = sorted(
        p for p in raw_dir.glob("*.json") if p.name.lower() != "readme.json"
    )
    return files


def _iso_date(value: str) -> str:
    """Normalise to YYYY-MM-DD for delivery start_date."""
    text = str(value).strip().replace("/", "-")
    parts = text.split("-")
    if len(parts) == 3 and len(parts[0]) == 4:
        return f"{parts[0]}-{parts[1].zfill(2)}-{parts[2].zfill(2)}"
    return text


def _slash_date(value: str) -> str:
    """Match-info style YYYY/MM/DD."""
    iso = _iso_date(value)
    return iso.replace("-", "/")


def _event_name(info: dict[str, Any]) -> str | None:
    event = info.get("event")
    if isinstance(event, dict):
        return event.get("name")
    if isinstance(event, str):
        return event
    return None


def _event_match_number(info: dict[str, Any]) -> str | None:
    event = info.get("event")
    if isinstance(event, dict) and event.get("match_number") is not None:
        return str(event["match_number"])
    return None


def _player_of_match(info: dict[str, Any]) -> str | None:
    pom = info.get("player_of_match")
    if isinstance(pom, list):
        return pom[0] if pom else None
    if isinstance(pom, str):
        return pom
    return None


def _officials(info: dict[str, Any]) -> dict[str, Any]:
    officials = info.get("officials") or {}
    out: dict[str, Any] = {}
    umpires = officials.get("umpires")
    if umpires:
        out["umpire"] = list(umpires)
    for key, dest in (
        ("reserve_umpires", "reserve_umpire"),
        ("tv_umpires", "tv_umpire"),
        ("match_referees", "match_referee"),
    ):
        vals = officials.get(key)
        if not vals:
            continue
        out[dest] = vals[0] if len(vals) == 1 else list(vals)
    return out


def _outcome_fields(info: dict[str, Any]) -> dict[str, str]:
    outcome = info.get("outcome") or {}
    fields: dict[str, str] = {}
    if "winner" in outcome:
        fields["winner"] = normalize_team(outcome["winner"])
        by = outcome.get("by") or {}
        if "runs" in by:
            fields["winner_runs"] = str(by["runs"])
        if "wickets" in by:
            fields["winner_wickets"] = str(by["wickets"])
    elif outcome.get("result") == "tie":
        fields["winner"] = "Tie"
        if "eliminator" in outcome:
            fields["eliminator"] = normalize_team(outcome["eliminator"])
    elif outcome.get("result") == "no result":
        fields["winner"] = "No Result"
    return fields


def _format_teams(teams: list[str]) -> str:
    sorted_teams = sorted(normalize_team(t) for t in teams)
    return f"{sorted_teams[0]} vs {sorted_teams[1]}"


def _outcome_by_label(outcome: dict[str, Any]) -> str:
    if "winner" not in outcome:
        return ""
    by = outcome.get("by") or {}
    if "runs" in by:
        return f"{by['runs']} runs"
    if "wickets" in by:
        return f"{by['wickets']} wickets"
    return ""


def _innings_score_and_boundaries(
    innings: dict[str, Any],
) -> tuple[str, int, int]:
    runs = 0
    wickets = 0
    fours = 0
    sixes = 0
    for over in innings.get("overs") or []:
        for delivery in over.get("deliveries") or []:
            r = delivery.get("runs") or {}
            runs += int(r.get("total") or 0)
            batter_runs = int(r.get("batter") or 0)
            if batter_runs == 4:
                fours += 1
            elif batter_runs == 6:
                sixes += 1
            wickets += len(delivery.get("wickets") or [])
    return f"{runs}-{wickets}", fours, sixes


def build_match_info_entry(match_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    info = payload["info"]
    teams = [normalize_team(t) for t in info.get("teams") or []]
    dates = info.get("dates") or [""]
    entry: dict[str, Any] = {
        "balls_per_over": str(info.get("balls_per_over", 6)),
        "team": teams,
        "gender": info.get("gender"),
        "season": normalize_season(info.get("season")),
        "date": _slash_date(dates[0]) if dates else "",
        "event": _event_name(info),
        "venue": normalize_venue(info.get("venue")),
        "city": info.get("city"),
        "toss_winner": normalize_team((info.get("toss") or {}).get("winner")),
        "toss_decision": (info.get("toss") or {}).get("decision"),
        "player_of_match": _player_of_match(info),
    }
    match_number = _event_match_number(info)
    if match_number:
        entry["match_number"] = match_number
    entry.update(_officials(info))
    entry.update(_outcome_fields(info))

    players = info.get("players") or {}
    for team_name, squad in players.items():
        entry[normalize_team(team_name)] = list(squad)
    return entry


def iter_delivery_rows(
    match_id: str, payload: dict[str, Any]
) -> Iterator[dict[str, Any]]:
    info = payload["info"]
    season = normalize_season(info.get("season"))
    dates = info.get("dates") or [""]
    start_date = _iso_date(dates[0]) if dates else ""
    venue = normalize_venue(info.get("venue"))
    teams = [normalize_team(t) for t in info.get("teams") or []]

    for innings_no, innings in enumerate(payload.get("innings") or [], start=1):
        batting_team = normalize_team(innings.get("team"))
        bowling_team = next((t for t in teams if t != batting_team), "")
        for over in innings.get("overs") or []:
            over_num = over.get("over", 0)
            for ball_idx, delivery in enumerate(over.get("deliveries") or [], start=1):
                ball = delivery.get("actual_delivery")
                if ball is None:
                    ball = f"{over_num}.{ball_idx}"
                runs = delivery.get("runs") or {}
                extras = delivery.get("extras") or {}
                wickets = delivery.get("wickets") or []
                wicket_type = None
                player_dismissed = None
                other_wicket_type = None
                other_player_dismissed = None
                if wickets:
                    wicket_type = wickets[0].get("kind")
                    player_dismissed = wickets[0].get("player_out")
                    if len(wickets) > 1:
                        other_wicket_type = wickets[1].get("kind")
                        other_player_dismissed = wickets[1].get("player_out")

                def _extra(key: str):
                    val = extras.get(key)
                    return val if val not in (None, 0) else None

                yield {
                    "match_id": int(match_id) if str(match_id).isdigit() else match_id,
                    "season": season,
                    "start_date": start_date,
                    "venue": venue,
                    "innings": innings_no,
                    "ball": str(ball),
                    "batting_team": batting_team,
                    "bowling_team": bowling_team,
                    "striker": delivery.get("batter"),
                    "non_striker": delivery.get("non_striker"),
                    "bowler": delivery.get("bowler"),
                    "runs_off_bat": int(runs.get("batter") or 0),
                    "extras": int(runs.get("extras") or 0),
                    "wides": _extra("wides"),
                    "noballs": _extra("noballs"),
                    "byes": _extra("byes"),
                    "legbyes": _extra("legbyes"),
                    "penalty": _extra("penalty"),
                    "wicket_type": wicket_type,
                    "player_dismissed": player_dismissed,
                    "other_wicket_type": other_wicket_type,
                    "other_player_dismissed": other_player_dismissed,
                }


def build_outcome_row(match_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    info = payload["info"]
    teams = info.get("teams") or []
    outcome = info.get("outcome") or {}
    dates = info.get("dates") or [""]
    date_str = _iso_date(dates[0]) if dates else ""

    if "winner" in outcome:
        winner = normalize_team(outcome["winner"])
        by = _outcome_by_label(outcome)
    elif outcome.get("result") == "tie":
        winner, by = "Tie", ""
    elif outcome.get("result") == "no result":
        winner, by = "No Result", ""
    else:
        winner, by = "", ""

    innings = payload.get("innings") or []
    inn1_team = inn1_score = inn2_team = inn2_score = ""
    fours_1 = fours_2 = sixes_1 = sixes_2 = 0
    if innings:
        inn1_team = normalize_team(innings[0].get("team"))
        inn1_score, fours_1, sixes_1 = _innings_score_and_boundaries(innings[0])
        if len(innings) > 1:
            inn2_team = normalize_team(innings[1].get("team"))
            inn2_score, fours_2, sixes_2 = _innings_score_and_boundaries(innings[1])

    toss = info.get("toss") or {}
    return {
        "match_id": match_id,
        "date": date_str,
        "winner": winner,
        "by": by,
        "teams": _format_teams(teams),
        "venue": normalize_venue(info.get("venue")),
        "toss_winner": normalize_team(toss.get("winner")),
        "toss_decision": toss.get("decision"),
        "1st innings team": inn1_team,
        "1st innings score": inn1_score,
        "2nd innings team": inn2_team,
        "2nd innings score": inn2_score,
        "Fours_1": fours_1,
        "Fours_2": fours_2,
        "Sixes_1": sixes_1,
        "Sixes_2": sixes_2,
    }


def convert_raw_json(raw_dir: Path) -> tuple[pd.DataFrame, dict, pd.DataFrame, dict]:
    """Return deliveries DF, match_info dict, outcomes DF, and summary stats."""
    files = iter_match_json_files(raw_dir)
    if not files:
        raise FileNotFoundError(
            f"No match JSON files in {raw_dir}. "
            "Download Cricsheet ipl_json.zip and extract into that folder."
        )

    delivery_rows: list[dict[str, Any]] = []
    outcomes: list[dict[str, Any]] = []
    match_info: dict[str, Any] = {}
    seasons: set[str] = set()

    for path in files:
        match_id = path.stem
        with open(path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        if "info" not in payload:
            continue
        season = normalize_season(payload["info"].get("season"))
        if season:
            seasons.add(season)
        match_info[match_id] = build_match_info_entry(match_id, payload)
        delivery_rows.extend(iter_delivery_rows(match_id, payload))
        outcomes.append(build_outcome_row(match_id, payload))

    deliveries = pd.DataFrame(delivery_rows, columns=DELIVERY_COLUMNS)
    outcomes_df = pd.DataFrame(outcomes, columns=OUTCOME_COLUMNS)
    summary = {
        "matches": len(match_info),
        "deliveries": len(deliveries),
        "season_min": min(seasons) if seasons else None,
        "season_max": max(seasons) if seasons else None,
        "seasons": sorted(seasons),
    }
    return deliveries, match_info, outcomes_df, summary
