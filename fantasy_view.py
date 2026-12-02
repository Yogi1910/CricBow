"""View-model for /fantasy — the Match desk.

One fixture (team A vs team B at a venue) drives every panel: the brief,
rivalry, venue profile, squad form and matchups.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from data_cache import get_all_matches, get_match_info_from_yaml

# code, short, name, accent, ink, home venue
TEAMS = (
    ("csk", "CSK", "Chennai Super Kings", "#f7c600", "#141a2e", "chepauk"),
    ("dc", "DC", "Delhi Capitals", "#174ea6", "#ffffff", "delhi"),
    ("gt", "GT", "Gujarat Titans", "#1c2c4a", "#ffffff", "ahmedabad"),
    ("kkr", "KKR", "Kolkata Knight Riders", "#3b215d", "#ffffff", "eden"),
    ("lsg", "LSG", "Lucknow Super Giants", "#1c6bba", "#ffffff", "lucknow"),
    ("mi", "MI", "Mumbai Indians", "#004ba0", "#ffffff", "wankhede"),
    ("pbks", "PBKS", "Punjab Kings", "#d3122a", "#ffffff", "mullanpur"),
    ("rr", "RR", "Rajasthan Royals", "#e11d74", "#ffffff", "jaipur"),
    ("rcb", "RCB", "Royal Challengers Bangalore", "#c41e24", "#ffffff", "chinnaswamy"),
    ("srh", "SRH", "Sunrisers Hyderabad", "#e85d04", "#ffffff", "uppal"),
)

# key, label, city, substrings matched against raw venue names
VENUES = (
    ("wankhede", "Wankhede", "Mumbai", ("wankhede",)),
    ("chinnaswamy", "Chinnaswamy", "Bengaluru", ("chinnaswamy",)),
    ("chepauk", "Chepauk", "Chennai", ("chidambaram", "chepauk")),
    ("eden", "Eden Gardens", "Kolkata", ("eden gardens",)),
    ("delhi", "Arun Jaitley", "Delhi", ("arun jaitley", "feroz shah kotla")),
    ("uppal", "Uppal", "Hyderabad", ("rajiv gandhi",)),
    ("jaipur", "Sawai Mansingh", "Jaipur", ("sawai mansingh",)),
    ("ahmedabad", "Narendra Modi", "Ahmedabad", ("narendra modi", "motera")),
    ("lucknow", "Ekana", "Lucknow", ("ekana",)),
    ("mullanpur", "Mullanpur", "New Chandigarh", ("mullanpur", "new chandigarh", "yadavindra")),
    ("mohali", "IS Bindra", "Mohali", ("bindra", "punjab cricket association")),
    ("guwahati", "Barsapara", "Guwahati", ("barsapara",)),
    ("dharamsala", "HPCA", "Dharamsala", ("himachal pradesh",)),
    ("vizag", "ACA-VDCA", "Visakhapatnam", ("rajasekhara reddy",)),
    ("pune", "MCA", "Pune", ("maharashtra cricket association",)),
    ("dypatil", "DY Patil", "Navi Mumbai", ("dy patil",)),
    ("brabourne", "Brabourne", "Mumbai", ("brabourne",)),
    ("dubai", "Dubai", "UAE", ("dubai international",)),
    ("abudhabi", "Abu Dhabi", "UAE", ("zayed",)),
    ("sharjah", "Sharjah", "UAE", ("sharjah",)),
)

TEAM_BY_CODE = {t[0]: t for t in TEAMS}
TEAM_BY_NAME = {t[2]: t for t in TEAMS}
VENUE_BY_KEY = {v[0]: v for v in VENUES}

DEFAULT_A, DEFAULT_B = "rcb", "mi"

# Bowler-credited dismissals; run outs and retirements don't count for the bowler.
_BOWLER_WICKETS = ("caught", "bowled", "lbw", "caught and bowled", "stumped", "hit wicket")
_NOT_OUT_TYPES = ("retired hurt",)

FORM_POINTS_NOTE = (
    "Form pts per innings: 1 per run, +1 per four, +2 per six, +8 at 30, +8 more at 50, "
    "+16 more at 100, −2 for a duck; 25 per wicket, +8 at 3, +8 more at 4, +16 more at 5."
)


def team_view(code: str) -> dict:
    code, short, name, accent, ink, home = TEAM_BY_CODE[code]
    return {"code": code, "short": short, "name": name, "accent": accent, "ink": ink, "home": home}


def teams_view() -> list[dict]:
    return [team_view(t[0]) for t in TEAMS]


def venues_view() -> list[dict]:
    return [{"key": k, "label": label, "city": city} for k, label, city, _ in VENUES]


def resolve_team(raw: str | None) -> str | None:
    """Accept a code ('rcb') or a full franchise name."""
    if not raw:
        return None
    raw = raw.strip()
    if raw.lower() in TEAM_BY_CODE:
        return raw.lower()
    team = TEAM_BY_NAME.get(raw)
    return team[0] if team else None


def _venue_key(raw) -> str | None:
    text = str(raw or "").lower()
    for key, _, _, tokens in VENUES:
        if any(tok in text for tok in tokens):
            return key
    return None


def _fmt_date(value) -> str:
    if pd.isna(value):
        return ""
    return f"{value.day} {value:%b %Y}"


def _score(text) -> tuple[float, float]:
    parts = str(text or "").split("-")
    try:
        return float(parts[0]), float(parts[1]) if len(parts) > 1 else np.nan
    except ValueError:
        return np.nan, np.nan


# ---------------------------------------------------------------- match table

@lru_cache(maxsize=1)
def _matches() -> pd.DataFrame:
    raw = get_match_info_from_yaml()
    df = pd.DataFrame({
        "match_id": raw["match_id"],
        "date": pd.to_datetime(raw["date"], errors="coerce"),
        "winner": raw["winner"].astype(str).where(raw["winner"].notna(), ""),
        "by": raw["by"].astype(str).where(raw["by"].notna(), ""),
        "venue": raw["venue"],
        "toss_winner": raw["toss_winner"],
        "toss_decision": raw["toss_decision"].astype(str).str.lower(),
        "t1": raw["1st innings team"],
        "t2": raw["2nd innings team"],
        "fours": pd.to_numeric(raw["Fours_1"], errors="coerce").fillna(0)
        + pd.to_numeric(raw["Fours_2"], errors="coerce").fillna(0),
        "sixes": pd.to_numeric(raw["Sixes_1"], errors="coerce").fillna(0)
        + pd.to_numeric(raw["Sixes_2"], errors="coerce").fillna(0),
    })
    s1 = raw["1st innings score"].map(_score)
    s2 = raw["2nd innings score"].map(_score)
    df["runs1"] = [s[0] for s in s1]
    df["runs2"] = [s[0] for s in s2]
    df["venue_key"] = df["venue"].map(_venue_key)
    df["season"] = df["date"].dt.year
    return df.sort_values(["date", "match_id"]).reset_index(drop=True)


def _latest_season() -> int:
    return int(_matches()["season"].max())


def _result_for(row, team: str) -> str:
    if row.winner == team:
        return "W"
    if row.winner in (row.t1, row.t2):
        return "L"
    return "N"


def team_form(code: str, n: int = 5) -> list[dict]:
    """Most recent n results, newest first."""
    name = TEAM_BY_CODE[code][2]
    m = _matches()
    games = m[(m["t1"] == name) | (m["t2"] == name)].tail(n).iloc[::-1]
    out = []
    for row in games.itertuples(index=False):
        opp = row.t2 if row.t1 == name else row.t1
        opp_team = TEAM_BY_NAME.get(opp)
        out.append({
            "res": _result_for(row, name),
            "opp": opp_team[1] if opp_team else opp,
            "date": _fmt_date(row.date),
            "by": row.by,
        })
    return out


def head_to_head(a: str, b: str) -> dict:
    name_a, name_b = TEAM_BY_CODE[a][2], TEAM_BY_CODE[b][2]
    m = _matches()
    h = m[((m["t1"] == name_a) & (m["t2"] == name_b)) | ((m["t1"] == name_b) & (m["t2"] == name_a))]
    wins_a = int((h["winner"] == name_a).sum())
    wins_b = int((h["winner"] == name_b).sum())
    total = len(h)

    def avg_score(name):
        runs = pd.concat([h.loc[h["t1"] == name, "runs1"], h.loc[h["t2"] == name, "runs2"]])
        return int(round(runs.mean())) if runs.notna().any() else None

    last = []
    for row in h.tail(5).iloc[::-1].itertuples(index=False):
        winner = TEAM_BY_NAME.get(row.winner)
        venue = VENUE_BY_KEY.get(row.venue_key)
        last.append({
            "date": _fmt_date(row.date),
            "winner": winner[0] if winner else None,
            "winner_short": winner[1] if winner else "No result",
            "by": row.by,
            "venue": venue[1] if venue else str(row.venue).split(",")[0],
        })
    recent_a = sum(1 for g in last if g["winner"] == a)
    recent_b = sum(1 for g in last if g["winner"] == b)
    return {
        "total": total,
        "wins_a": wins_a,
        "wins_b": wins_b,
        "other": total - wins_a - wins_b,
        "pct_a": round(100 * wins_a / total) if total else 0,
        "pct_b": round(100 * wins_b / total) if total else 0,
        "avg_a": avg_score(name_a),
        "avg_b": avg_score(name_b),
        "last": last,
        "recent_a": recent_a,
        "recent_b": recent_b,
    }


def venue_profile(key: str) -> dict | None:
    m = _matches()
    v = m[m["venue_key"] == key]
    if v.empty:
        return None
    _, label, city, _ = VENUE_BY_KEY[key]
    decided = v[(v["winner"] == v["t1"]) | (v["winner"] == v["t2"])]
    n_dec = len(decided)
    bat_first = int((decided["winner"] == decided["t1"]).sum())
    chase = n_dec - bat_first
    toss_won = int((decided["winner"] == decided["toss_winner"]).sum())

    latest = _latest_season()
    recent = v[v["season"] >= latest - 2]
    if len(recent) < 4:
        recent = v.tail(8)
    seasons = sorted(recent["season"].dropna().astype(int).unique())

    def mean_int(series):
        return int(round(series.mean())) if series.notna().any() else None

    chased = decided[decided["winner"] == decided["t2"]].dropna(subset=["runs2"])
    defended = decided[decided["winner"] == decided["t1"]].dropna(subset=["runs1"])
    best_chase = chased.loc[chased["runs2"].idxmax()] if not chased.empty else None
    low_defend = defended.loc[defended["runs1"].idxmin()] if not defended.empty else None

    def short(name):
        team = TEAM_BY_NAME.get(name)
        return team[1] if team else name

    last = []
    for row in v.tail(6).iloc[::-1].itertuples(index=False):
        if row.winner == row.t1:
            how = "Defended"
        elif row.winner == row.t2:
            how = "Chased"
        else:
            how = "No result"
        last.append({"how": how, "date": _fmt_date(row.date), "score": None if pd.isna(row.runs1) else int(row.runs1)})

    return {
        "key": key,
        "label": label,
        "city": city,
        "matches": len(v),
        "bat_first_pct": round(100 * bat_first / n_dec) if n_dec else None,
        "chase_pct": round(100 * chase / n_dec) if n_dec else None,
        "toss_win_pct": round(100 * toss_won / n_dec) if n_dec else None,
        "field_first_pct": round(100 * (recent["toss_decision"] == "field").mean()) if len(recent) else None,
        "par_all": mean_int(v["runs1"]),
        "par_recent": mean_int(recent["runs1"]),
        "second_recent": mean_int(recent["runs2"]),
        "recent_span": f"{seasons[0]}–{seasons[-1]}" if len(seasons) > 1 else (str(seasons[0]) if seasons else ""),
        "recent_matches": len(recent),
        "sixes_per_match": round(float(recent["sixes"].mean()), 1) if len(recent) else None,
        "best_chase": {
            "runs": int(best_chase["runs2"]),
            "by": short(best_chase["t2"]),
            "vs": short(best_chase["t1"]),
            "season": int(best_chase["season"]),
        } if best_chase is not None else None,
        "low_defend": {
            "runs": int(low_defend["runs1"]),
            "by": short(low_defend["t1"]),
            "vs": short(low_defend["t2"]),
            "season": int(low_defend["season"]),
        } if low_defend is not None else None,
        "last": last,
    }


# ---------------------------------------------------------------- player form

def _bat_points(runs, fours, sixes, out):
    pts = runs + fours + 2 * sixes
    pts += np.where(runs >= 30, 8, 0) + np.where(runs >= 50, 8, 0) + np.where(runs >= 100, 16, 0)
    pts -= np.where((runs == 0) & out, 2, 0)
    return pts


def _bowl_points(wkts):
    pts = 25 * wkts
    pts += np.where(wkts >= 3, 8, 0) + np.where(wkts >= 4, 8, 0) + np.where(wkts >= 5, 16, 0)
    return pts


@lru_cache(maxsize=1)
def _bat_innings() -> pd.DataFrame:
    df = get_all_matches()
    striker = df["striker"].to_numpy(dtype=object)
    runs = df["runs_off_bat"].to_numpy()
    work = pd.DataFrame({
        "player": striker,
        "match_id": df["match_id"].to_numpy(),
        "date": df["start_date"].to_numpy(dtype=object),
        "team": df["batting_team"].to_numpy(dtype=object),
        "runs": runs,
        "legal": df["wides"].isna().to_numpy().astype("int16"),
        "fours": (runs == 4).astype("int16"),
        "sixes": (runs == 6).astype("int16"),
    })
    inns = work.groupby(["player", "match_id", "date", "team"], as_index=False, sort=False).agg(
        runs=("runs", "sum"), balls=("legal", "sum"), fours=("fours", "sum"), sixes=("sixes", "sum"),
    )
    gone = df.loc[
        df["player_dismissed"].notna() & ~df["wicket_type"].astype(object).isin(_NOT_OUT_TYPES),
        ["match_id", "player_dismissed"],
    ]
    out_keys = set(zip(gone["match_id"].to_numpy(), gone["player_dismissed"].to_numpy(dtype=object)))
    inns["out"] = [(m, p) in out_keys for m, p in zip(inns["match_id"].to_numpy(), inns["player"].to_numpy())]
    inns["pts"] = _bat_points(inns["runs"].to_numpy(), inns["fours"].to_numpy(), inns["sixes"].to_numpy(), inns["out"].to_numpy())
    return inns.sort_values(["player", "date", "match_id"], ascending=[True, False, False]).reset_index(drop=True)


@lru_cache(maxsize=1)
def _bowl_innings() -> pd.DataFrame:
    df = get_all_matches()
    credited = df["wicket_type"].astype(object).isin(_BOWLER_WICKETS).to_numpy()
    work = pd.DataFrame({
        "player": df["bowler"].to_numpy(dtype=object),
        "match_id": df["match_id"].to_numpy(),
        "date": df["start_date"].to_numpy(dtype=object),
        "team": df["bowling_team"].to_numpy(dtype=object),
        "runs": df["runs_off_bat"].to_numpy() + df["wides"].fillna(0).to_numpy() + df["noballs"].fillna(0).to_numpy(),
        "legal": (df["wides"].isna() & df["noballs"].isna()).to_numpy().astype("int16"),
        "wkts": credited.astype("int16"),
    })
    inns = work.groupby(["player", "match_id", "date", "team"], as_index=False, sort=False).agg(
        runs=("runs", "sum"), balls=("legal", "sum"), wkts=("wkts", "sum"),
    )
    inns["runs"] = inns["runs"].astype(int)
    inns["pts"] = _bowl_points(inns["wkts"].to_numpy())
    return inns.sort_values(["player", "date", "match_id"], ascending=[True, False, False]).reset_index(drop=True)


def _squad(inns: pd.DataFrame, team_name: str) -> list[str]:
    """Players who featured for the team in its latest season."""
    rows = inns[inns["team"] == team_name]
    if rows.empty:
        return []
    latest = rows["date"].max()[:4]
    return sorted(rows.loc[rows["date"].str.startswith(latest), "player"].unique())


def _tier_bat(runs):
    return "hot" if runs >= 50 else ("warm" if runs >= 30 else "")


def _tier_bowl(wkts):
    return "hot" if wkts >= 3 else ("warm" if wkts >= 2 else "")


@lru_cache(maxsize=32)
def squad_form(code: str, n: int = 5) -> dict:
    name = TEAM_BY_CODE[code][2]
    bat = _bat_innings()
    bowl = _bowl_innings()

    batters = []
    last_bat = bat[bat["player"].isin(_squad(bat, name))].groupby("player", sort=False).head(n)
    for player, chunk in last_bat.groupby("player", sort=False):
        runs, balls = int(chunk["runs"].sum()), int(chunk["balls"].sum())
        outs = int(chunk["out"].sum())
        batters.append({
            "name": player,
            "inns": len(chunk),
            "runs": runs,
            "sr": round(100 * runs / balls, 1) if balls else 0.0,
            "avg": round(runs / outs, 1) if outs else None,
            "pts": round(float(chunk["pts"].mean()), 1),
            "last": chunk["date"].iloc[0][:4],
            "chips": [
                {"text": f"{int(r.runs)}{'' if r.out else '*'}", "sub": int(r.balls), "tier": _tier_bat(r.runs)}
                for r in chunk.itertuples(index=False)
            ],
        })

    bowlers = []
    last_bowl = bowl[bowl["player"].isin(_squad(bowl, name))].groupby("player", sort=False).head(n)
    for player, chunk in last_bowl.groupby("player", sort=False):
        runs, balls, wkts = int(chunk["runs"].sum()), int(chunk["balls"].sum()), int(chunk["wkts"].sum())
        bowlers.append({
            "name": player,
            "inns": len(chunk),
            "wkts": wkts,
            "econ": round(6 * runs / balls, 2) if balls else None,
            "overs": f"{balls // 6}.{balls % 6}",
            "pts": round(float(chunk["pts"].mean()), 1),
            "last": chunk["date"].iloc[0][:4],
            "chips": [
                {"text": f"{int(r.wkts)}/{int(r.runs)}", "sub": f"{int(r.balls) // 6}.{int(r.balls) % 6}", "tier": _tier_bowl(r.wkts)}
                for r in chunk.itertuples(index=False)
            ],
        })

    batters.sort(key=lambda p: (p["pts"], p["runs"]), reverse=True)
    bowlers.sort(key=lambda p: (p["pts"], -(p["econ"] or 99)), reverse=True)
    return {"batters": batters, "bowlers": bowlers}


# ---------------------------------------------------------------- matchups

@lru_cache(maxsize=1)
def player_lists() -> tuple[tuple[str, ...], tuple[str, ...]]:
    bat, bowl = _bat_innings(), _bowl_innings()
    return tuple(sorted(bat["player"].unique())), tuple(sorted(bowl["player"].unique()))


def _ball_stats(balls: pd.DataFrame, batter: str) -> dict:
    legal = balls["wides"].isna()
    runs = balls["runs_off_bat"]
    faced = int(legal.sum())
    scored = int(runs.sum())
    outs = int((
        balls["wicket_type"].astype(object).isin(_BOWLER_WICKETS)
        & (balls["player_dismissed"].astype(object) == batter)
    ).sum())
    return {
        "balls": faced,
        "runs": scored,
        "outs": outs,
        "sr": round(100 * scored / faced, 1) if faced else 0.0,
        "avg": round(scored / outs, 1) if outs else None,
        "dot_pct": round(100 * int((legal & (runs == 0)).sum()) / faced) if faced else 0,
        "fours": int((runs == 4).sum()),
        "sixes": int((runs == 6).sum()),
        "inns": int(balls["match_id"].nunique()),
    }


def _edge(stats: dict) -> tuple[str, str]:
    if stats["balls"] < 12:
        return "Small sample — treat as a hint, not a signal.", "flat"
    if stats["outs"] >= 2 and (stats["avg"] or 0) < 20:
        return "Bowler's edge — dismisses him cheaply.", "bowl"
    if stats["sr"] >= 150 and stats["outs"] <= 1:
        return "Batter's edge — scores fast and rarely falls.", "bat"
    if stats["sr"] < 110:
        return "Bowler keeps him quiet.", "bowl"
    return "Even contest.", "flat"


@lru_cache(maxsize=256)
def batter_vs_bowler(batter: str, bowler: str) -> dict:
    df = get_all_matches()
    balls = df[(df["striker"] == batter) & (df["bowler"] == bowler)]
    result = {"batter": batter, "bowler": bowler, "stats": None}
    if balls.empty:
        return result
    stats = _ball_stats(balls, batter)
    result["stats"] = stats
    result["edge"], result["tone"] = _edge(stats)
    return result


@lru_cache(maxsize=256)
def batter_vs_team(batter: str, code: str) -> dict:
    team = TEAM_BY_CODE[code]
    df = get_all_matches()
    balls = df[(df["striker"] == batter) & (df["bowling_team"] == team[2])]
    result = {"batter": batter, "team": team_view(code), "stats": None, "bowlers": []}
    if balls.empty:
        return result
    stats = _ball_stats(balls, batter)
    result["stats"] = stats
    result["edge"], result["tone"] = _edge(stats)
    rows = []
    for bowler, chunk in balls.groupby(balls["bowler"].astype(object), sort=False):
        row = _ball_stats(chunk, batter)
        if row["balls"]:
            row["name"] = bowler
            rows.append(row)
    rows.sort(key=lambda r: r["balls"], reverse=True)
    result["bowlers"] = rows[:8]
    return result


# ---------------------------------------------------------------- page

def _brief(a, b, h2h, venue, form_a, form_b, squads) -> list[dict]:
    ta, tb = TEAM_BY_CODE[a], TEAM_BY_CODE[b]
    cards = []

    if h2h["total"]:
        if h2h["wins_a"] == h2h["wins_b"]:
            head = f"Level {h2h['wins_a']}–{h2h['wins_b']}"
        else:
            lead, trail = (ta, tb) if h2h["wins_a"] > h2h["wins_b"] else (tb, ta)
            hi, lo = max(h2h["wins_a"], h2h["wins_b"]), min(h2h["wins_a"], h2h["wins_b"])
            head = f"{lead[1]} lead {hi}–{lo}"
        recent = (
            f"{ta[1]} took {h2h['recent_a']} of the last {len(h2h['last'])}"
            if h2h["recent_a"] >= h2h["recent_b"]
            else f"{tb[1]} took {h2h['recent_b']} of the last {len(h2h['last'])}"
        )
        cards.append({"kicker": "Rivalry", "head": head, "sub": f"{h2h['total']} meetings · {recent}", "accent": "team"})

    if venue and venue["chase_pct"] is not None:
        if venue["chase_pct"] >= 50:
            head, accent = f"Chasers win {venue['chase_pct']}%", "bowl"
        else:
            head, accent = f"Defenders win {venue['bat_first_pct']}%", "bat"
        field = f" · toss winners field {venue['field_first_pct']}% lately" if venue["field_first_pct"] is not None else ""
        cards.append({"kicker": venue["label"], "head": head, "sub": f"{venue['matches']} matches{field}", "accent": accent})

    if venue and venue["par_recent"]:
        delta = venue["par_recent"] - (venue["par_all"] or venue["par_recent"])
        trend = f"{'+' if delta >= 0 else ''}{delta} vs all-time" if venue["par_all"] else ""
        cards.append({
            "kicker": "Par score",
            "head": f"{venue['par_recent']} first innings",
            "sub": f"Average {venue['recent_span']}{' · ' + trend if trend else ''}",
            "accent": "bat",
        })

    wa = sum(1 for g in form_a if g["res"] == "W")
    wb = sum(1 for g in form_b if g["res"] == "W")
    cards.append({
        "kicker": "Current form",
        "head": f"{ta[1]} {wa}/5 · {tb[1]} {wb}/5",
        "sub": "Wins in each side's last five games",
        "accent": "field",
    })

    bats = [(p, code) for code in (a, b) for p in squads[code]["batters"]]
    if bats:
        p, code = max(bats, key=lambda x: x[0]["pts"])
        cards.append({
            "kicker": "In-form bat",
            "head": p["name"],
            "sub": f"{TEAM_BY_CODE[code][1]} · {p['runs']} runs in last {p['inns']} · SR {p['sr']}",
            "accent": "bat",
            "player": p["name"],
        })
    balls = [(p, code) for code in (a, b) for p in squads[code]["bowlers"]]
    if balls:
        p, code = max(balls, key=lambda x: (x[0]["pts"], -(x[0]["econ"] or 99)))
        cards.append({
            "kicker": "In-form ball",
            "head": p["name"],
            "sub": f"{TEAM_BY_CODE[code][1]} · {p['wkts']} wkts in last {p['inns']} · econ {p['econ']}",
            "accent": "bowl",
            "player": p["name"],
        })
    return cards


@lru_cache(maxsize=128)
def fixture_context(a: str, b: str, venue_key: str) -> dict:
    h2h = head_to_head(a, b)
    venue = venue_profile(venue_key)
    form_a, form_b = team_form(a), team_form(b)
    squads = {a: squad_form(a), b: squad_form(b)}
    quick = []
    for bat_side, bowl_side in ((a, b), (b, a)):
        bats, bowls = squads[bat_side]["batters"][:2], squads[bowl_side]["bowlers"][:1]
        quick += [{"bat": p["name"], "bowl": bowls[0]["name"]} for p in bats if bowls]
    return {
        "quick": quick,
        "h2h": h2h,
        "venue": venue,
        "form_a": form_a,
        "form_b": form_b,
        "squad_a": squads[a],
        "squad_b": squads[b],
        "brief": _brief(a, b, h2h, venue, form_a, form_b, squads),
    }


def resolve_fixture(raw_a, raw_b, raw_venue) -> tuple[str, str, str, bool]:
    """Returns (a, b, venue_key, venue_is_auto)."""
    a = resolve_team(raw_a) or DEFAULT_A
    b = resolve_team(raw_b) or (DEFAULT_B if a != DEFAULT_B else DEFAULT_A)
    if b == a:
        b = next(t[0] for t in TEAMS if t[0] != a)
    venue = (raw_venue or "").strip().lower()
    if venue in VENUE_BY_KEY:
        return a, b, venue, False
    return a, b, TEAM_BY_CODE[a][5], True


def default_matchup(ctx: dict, a: str, b: str) -> tuple[str, str]:
    """Top in-form batter of A vs top in-form bowler of B."""
    bat = ctx["squad_a"]["batters"]
    bowl = ctx["squad_b"]["bowlers"]
    return (bat[0]["name"] if bat else "V Kohli"), (bowl[0]["name"] if bowl else "JJ Bumrah")


def warm() -> None:
    _matches()
    _bat_innings()
    _bowl_innings()
    player_lists()
    a, b, v, _ = resolve_fixture(None, None, None)
    fixture_context(a, b, v)
