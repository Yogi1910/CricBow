import json 
import pandas as pd

from data_cache import get_all_matches, get_all_match_info, get_purple_orange_players


    
def get_top_players_for_team(team_name):

    data = get_all_match_info()
    # Create a dictionary to store the match count for each player in the specified team
    team_players_match_count = {}

    # Iterate through the matches and update match counts for players in the specified team
    for match_id, match_info in data.items():
        teams = match_info['team']
        if team_name in teams:
            for player in match_info[team_name]:
                if player in team_players_match_count:
                    team_players_match_count[player] += 1
                else:
                    team_players_match_count[player] = 1

    sorted_players = sorted(team_players_match_count.items(), key=lambda x: x[1], reverse=True)
    return [{"player": player, "matches": int(count)} for player, count in sorted_players]


def get_players_df_with_most_seasons_for_team(team_name):
    # Load the JSON data from the fixed file path
    data = get_all_match_info()

    # Create a dictionary to store the list of seasons each player has participated in for the specified team
    player_seasons = {}

    # Iterate through the matches and update the seasons for each player in the specified team
    for match_info in data.values():
        teams = match_info['team']
        seasons = match_info['season']
        if team_name in teams:
            for player in match_info[team_name]:
                if player in player_seasons:
                    player_seasons[player].add(seasons)
                else:
                    player_seasons[player] = {seasons}

    # Create a DataFrame from the data
    df = pd.DataFrame(player_seasons.items(), columns=["Player", "Seasons"])

    # Calculate the number of seasons each player has been a part of
    df['season_count'] = df['Seasons'].apply(len)
    df = df.sort_values(by="season_count", ascending=False)
    return [
        {"player": rec["Player"], "seasons": int(rec["season_count"])}
        for rec in df.to_dict("records")
    ]


def generate_top_players_table(team_name="Chennai Super Kings"):
    data = get_all_matches()

    team_batting_data = data[data['batting_team'] == team_name]
    team_bowling_data = data[data['bowling_team'] == team_name]

    # Filtering out non-valid wicket types
    non_valid_wicket_types = ['run out', 'retired hurt', 'retired out', 'stumped']
    team_bowling_data = team_bowling_data[team_bowling_data['player_dismissed'].notna()]
    team_bowling_data = team_bowling_data[~team_bowling_data['other_wicket_type'].isin(non_valid_wicket_types)]

    # pandas 3+: groupby.apply no longer keeps the group key as a column
    scored = (
        team_batting_data.groupby(['season', 'striker'], as_index=False)
        .agg({'runs_off_bat': 'sum'})
    )
    top_scorers = scored.loc[scored.groupby('season')['runs_off_bat'].idxmax()].reset_index(drop=True)

    wickets = (
        team_bowling_data.groupby(['season', 'bowler'], as_index=False)
        .agg({'player_dismissed': 'count'})
    )
    top_wicket_takers = wickets.loc[wickets.groupby('season')['player_dismissed'].idxmax()].reset_index(drop=True)

    combined_table = pd.merge(top_scorers, top_wicket_takers, on='season', suffixes=('_top_scorer', '_top_wicket_taker'))
    combined_table.columns = ['Season', 'Batsmen', 'Runs', 'Bowler', 'Wickets']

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



def generate_purple_orange_players(team_name="Chennai Super Kings"):
    # Read the CSV file into a DataFrame
    data = get_purple_orange_players()
    
    # Filter the DataFrame for the specified team
    team_data = data[data['Team'] == team_name]
    
    # Drop the 'Team' column to exclude it from the result
    team_data = team_data.iloc[:, 1:]
    team_data = team_data.to_html(index=False)

    
    return team_data
