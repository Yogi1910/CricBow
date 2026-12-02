import pandas as pd

from data_cache import get_all_matches, get_all_match_info


def get_top_players_for_team(team_name):
    data = get_all_match_info()
    team_players_match_count = {}

    for match_info in data.values():
        if team_name not in match_info["team"]:
            continue
        for player in match_info[team_name]:
            team_players_match_count[player] = team_players_match_count.get(player, 0) + 1

    sorted_players = sorted(
        team_players_match_count.items(), key=lambda item: item[1], reverse=True
    )
    return [
        {"player": player, "matches": int(count)}
        for player, count in sorted_players
    ]


def get_players_df_with_most_seasons_for_team(team_name):
    data = get_all_match_info()
    player_seasons = {}

    for match_info in data.values():
        if team_name not in match_info["team"]:
            continue
        season = match_info["season"]
        for player in match_info[team_name]:
            if player in player_seasons:
                player_seasons[player].add(season)
            else:
                player_seasons[player] = {season}

    df = pd.DataFrame(player_seasons.items(), columns=["Player", "Seasons"])
    df["season_count"] = df["Seasons"].apply(len)
    df = df.sort_values(by="season_count", ascending=False)
    return [
        {"player": rec["Player"], "seasons": int(rec["season_count"])}
        for rec in df.to_dict("records")
    ]


def generate_top_players_table(team_name="Chennai Super Kings"):
    data = get_all_matches()
    team_batting_data = data[data["batting_team"] == team_name]
    team_bowling_data = data[data["bowling_team"] == team_name]
    non_valid_wicket_types = ["run out", "retired hurt", "retired out", "stumped"]
    team_bowling_data = team_bowling_data[team_bowling_data["player_dismissed"].notna()]
    team_bowling_data = team_bowling_data[
        ~team_bowling_data["other_wicket_type"].isin(non_valid_wicket_types)
    ]

    scored = (
        team_batting_data.groupby(["season", "striker"], as_index=False)
        .agg({"runs_off_bat": "sum"})
    )
    top_scorers = scored.loc[
        scored.groupby("season")["runs_off_bat"].idxmax()
    ].reset_index(drop=True)

    wickets = (
        team_bowling_data.groupby(["season", "bowler"], as_index=False)
        .agg({"player_dismissed": "count"})
    )
    top_wicket_takers = wickets.loc[
        wickets.groupby("season")["player_dismissed"].idxmax()
    ].reset_index(drop=True)

    combined_table = pd.merge(
        top_scorers,
        top_wicket_takers,
        on="season",
        suffixes=("_top_scorer", "_top_wicket_taker"),
    )
    combined_table.columns = ["Season", "Batsmen", "Runs", "Bowler", "Wickets"]

    return [
        {
            "season": str(row.Season),
            "batter": row.Batsmen,
            "runs": int(row.Runs),
            "bowler": row.Bowler,
            "wickets": int(row.Wickets),
        }
        for row in combined_table.itertuples(index=False)
    ]