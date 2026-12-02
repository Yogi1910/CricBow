"""View-model for /records: turns record CSVs into ranked boards with data bars."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import pandas as pd

_DIR = Path(__file__).resolve().parent / "static" / "records_data"

# id, title, csv, name col, value col, sub cols, unit, lower_is_better, bar
_GROUPS = (
    {
        "id": "batting",
        "accent": "bat",
        "title": "Batting",
        "blurb": "Career piles, peak innings and boundary hunters.",
        "boards": (
            ("most-runs", "Most runs", "most_runs", "Player", "Total Runs", (), "runs", False, True),
            ("highest-individual-score", "Highest scores", "highest_scores", "Player", "Runs", ("Season",), "runs", False, True),
            ("most-centuries", "Most hundreds", "most_hundreds", "Player", "Count", (), "100s", False, True),
            ("fastest-fifty", "Fastest fifty", "fastest_fifty", "Batsman", "Balls", ("Season",), "balls", True, True),
            ("most-fours", "Most fours", "most_fours", "Player", "Four Count", (), "fours", False, True),
            ("most-sixes", "Most sixes", "most_sixes", "Player", "Six Count", (), "sixes", False, True),
        ),
    },
    {
        "id": "bowling",
        "accent": "bowl",
        "title": "Bowling",
        "blurb": "Wickets, figures and economy that still hold up.",
        "boards": (
            ("most-wickets", "Most wickets", "most_wickets", "bowler", "count", (), "wkts", False, True),
            ("best-bowling", "Best figures", "best_figures", "bowler", "wickets_runs_format", ("season",), "", False, False),
            ("best-bowling-average", "Best average", "best_bowling_average", "bowler", "bowling_average", ("ball",), "avg", True, True),
            ("best-bowling-sr", "Best strike rate", "best_bowling_sr", "bowler", "strike_rate", ("ball",), "balls/wkt", True, True),
            ("best-bowling-economy", "Best economy", "best_bowling_economy", "bowler", "economy_rate", ("ball",), "econ", True, True),
            ("four-plus-wickets", "4+ wicket hauls", "four_plus_wickets", "Bowler", "4+ wickets", (), "hauls", False, True),
            ("hat-tricks", "Hat-tricks", "hat_tricks", "Player", "Season", ("Team", "Against"), "", False, False),
        ),
    },
    {
        "id": "teams",
        "accent": "team",
        "title": "Teams",
        "blurb": "Franchise highs, rivalries and win rates.",
        "boards": (
            ("highest-innings-total", "Highest totals", "highest_innings_total", "Batting Team", "Total Score", ("Season",), "", False, True),
            ("team-with-most-matches", "Most matches", "most_no_of_matches_teams", "Team", "Total Matches", (), "matches", False, True),
            ("most-matches-between-teams", "Biggest rivalries", "most_head_to_head", "Teams", "Matches", (), "matches", False, True),
            ("biggest-victory-margins-runs", "Biggest wins", "biggest_victories", "Teams", "Margin", (), "runs", False, True),
            ("best-win-percentage", "Best win %", "best_win_per_teams", "Team", "Win%", ("Matches",), "", False, True),
        ),
    },
    {
        "id": "fielding",
        "accent": "field",
        "title": "Fielding",
        "blurb": "Catches, stumpings and run-outs that change games.",
        "boards": (
            ("most-catches", "Most catches", "most_catches", "Fielder", "Catches", (), "catches", False, True),
            ("most-stumping-done", "Keeper stumpings", "most_stumping_done", "Fielder", "Stumped_Count", (), "stumpings", False, True),
            ("most-stumped", "Most times stumped", "most_stumped", "Player_Out", "Stumped_Count", (), "times", False, True),
            ("most-run-out", "Most run-outs", "most_run_out", "Player_Out", "Run_Out_Count", (), "run-outs", False, True),
        ),
    },
)

_STAGE = (
    ("most-runs", "Most runs"),
    ("most-wickets", "Most wickets"),
    ("highest-individual-score", "Highest score"),
    ("most-sixes", "Most sixes"),
    ("best-bowling", "Best figures"),
    ("highest-innings-total", "Highest total"),
)

_PLAYER_BOARDS = frozenset({
    "most-runs", "highest-individual-score", "most-centuries", "fastest-fifty",
    "most-fours", "most-sixes", "most-wickets", "best-bowling", "best-bowling-average",
    "best-bowling-sr", "best-bowling-economy", "four-plus-wickets", "hat-tricks",
    "most-catches", "most-stumping-done", "most-stumped", "most-run-out",
})

_NUM = re.compile(r"-?\d+(?:\.\d+)?")
_DIGITS = re.compile(r"^\d{4,}$")


def _text(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    return str(value).strip()


def _number(value):
    match = _NUM.search(_text(value).replace(",", ""))
    return float(match.group()) if match else None


def _fmt(value):
    text = _text(value)
    if _DIGITS.fullmatch(text):
        return f"{int(text):,}"
    return text


@lru_cache(maxsize=64)
def _read_board_csv(csv_stem: str) -> pd.DataFrame:
    frame = pd.read_csv(_DIR / f"{csv_stem}.csv")
    frame.columns = [str(c).strip() for c in frame.columns]
    return frame


def _sub_parts(bid: str, row: dict, sub_cols: tuple) -> list[str]:
    parts = [_text(row.get(c)) for c in sub_cols]
    parts = [p for p in parts if p]
    if bid in ("best-bowling-average", "best-bowling-sr", "best-bowling-economy"):
        return [f"{parts[0]} balls"] if parts else []
    if bid == "hat-tricks" and len(parts) == 2:
        return [f"{parts[0]} vs {parts[1]}"]
    if bid in ("fastest-fifty", "highest-innings-total", "best-bowling", "highest-individual-score"):
        return [f"IPL {parts[0]}"] if parts else []
    if bid == "best-win-percentage" and parts:
        return [f"{parts[0]} matches"]
    return parts


def _board(spec, player_href, limit_visible=10, limit_html=25):
    """Build one board.

    CSVs can be long (100+ rows). We only embed `limit_html` rows in the page
    so /records stays a ~200KB document instead of ~1MB.
    """
    bid, title, csv, name_col, value_col, sub_cols, unit, lower, bar = spec
    frame = _read_board_csv(csv)
    values = frame[value_col].tolist()
    numbers = [_number(v) for v in values]
    usable = [n for n in numbers if n is not None and n > 0]
    best = (min(usable) if lower else max(usable)) if usable else None
    linkable = bid in _PLAYER_BOARDS

    rows = []
    records = frame.to_dict(orient="records")
    total = 0
    for rank, row in enumerate(records, start=1):
        name = _text(row.get(name_col))
        if not name:
            continue
        total += 1
        if len(rows) >= limit_html:
            continue
        n = numbers[rank - 1]
        width = None
        if bar and best and n:
            width = round(100 * (best / n if lower else n / best), 1)
        rows.append({
            "rank": rank,
            "name": name,
            "href": player_href(name) if linkable else None,
            "sub": " · ".join(_sub_parts(bid, row, sub_cols)),
            "value": _fmt(row.get(value_col)),
            "raw": _text(row.get(value_col)),
            "width": width,
            "hidden": rank > limit_visible,
        })
    return {
        "id": bid,
        "title": title,
        "unit": unit,
        "lower": lower,
        "total": total,
        "hidden_count": max(0, len(rows) - limit_visible),
        "rows": rows,
    }


def build_records_context(player_href):
    """Build the records page view-model.

    player_href(name) should return a relative URL (e.g. /player/v-kohli).
    Prefer a cheap callable — avoid Flask url_for per row.
    """
    groups = []
    by_id = {}
    accent_of = {}
    for group in _GROUPS:
        boards = [_board(spec, player_href) for spec in group["boards"]]
        for board in boards:
            by_id[board["id"]] = board
            accent_of[board["id"]] = group["accent"]
        groups.append({
            "id": group["id"],
            "accent": group["accent"],
            "title": group["title"],
            "blurb": group["blurb"],
            "boards": boards,
        })

    stage = []
    for bid, caption in _STAGE:
        top = by_id[bid]["rows"][0]
        stage.append({
            "id": bid,
            "caption": caption,
            "name": top["name"],
            "value": top["value"],
            "raw": top["raw"],
            "unit": by_id[bid]["unit"],
            "sub": top["sub"],
            "href": top["href"],
            "accent": accent_of[bid],
        })
    total_boards = sum(len(g["boards"]) for g in groups)
    return {"groups": groups, "stage": stage, "total_boards": total_boards}
