import json
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
import numpy as np

from data_cache import get_all_match_info
from functools import lru_cache

@lru_cache(maxsize=1)
def get_top_players():
    # Fixed JSON file path
    data = get_all_match_info()

    # Create a dictionary to store the match count for each player
    player_match_count = {}

    # Iterate through the matches and update match counts for each player
    for match_id, match_info in data.items():
        teams = match_info['team']
        for team_players in teams:
            for player in match_info[team_players]:
                if player in player_match_count:
                    player_match_count[player] += 1
                else:
                    player_match_count[player] = 1

    # Sort the players by match count in descending order
    sorted_players = sorted(player_match_count.items(), key=lambda x: x[1], reverse=True)

    # Get the top 20 players with the most matches played
    # top_20_players = sorted_players[:20]

    # Convert the top 20 players into a DataFrame
    df = pd.DataFrame(sorted_players, columns=['Player', 'Matches'])
    html_table = df.to_html(index=False)

    return html_table



@lru_cache(maxsize=1)
def get_players_df_with_most_teams():
    # Load the JSON data from the fixed file path
    data = get_all_match_info()

    # Create a dictionary to store the list of teams each player has played for
    player_teams = {}

    # Iterate through the matches and update the teams for each player
    for match_info in data.values():
        teams = match_info['team']
        for team_players in teams:
            for player in match_info[team_players]:
                if player in player_teams:
                    player_teams[player].add(team_players)
                else:
                    player_teams[player] = {team_players}

    # Create a DataFrame from the data
    df = pd.DataFrame(player_teams.items(), columns=["Player", "Teams"])

    # Calculate the number of teams each player has played for
    df['Num of Teams'] = df['Teams'].apply(len)

    # Filter players who have played for more than 3 teams
    df = df[df['Num of Teams'] > 3]

    # Sort the DataFrame based on the number of teams in descending order
    df = df.sort_values(by="Num of Teams", ascending=False)

    html_table = df.to_html(index=False)

    return html_table



def total_unique_players_for_team_by_season(team_name):
    # Load the JSON data from the fixed file path
    data = get_all_match_info()

    # Create a set to store unique players for all seasons
    total_unique_players_all_seasons = set()

    # Create a dictionary to store the total unique players for each season
    unique_players_by_season = {}

    # Iterate through the matches and add players who played for the specified team to the sets
    for match_info in data.values():
        teams = match_info['team']
        season = match_info['season']
        if team_name in teams:
            if season not in unique_players_by_season:
                unique_players_by_season[season] = set()
            for player in match_info[team_name]:
                unique_players_by_season[season].add(player)
                total_unique_players_all_seasons.add(player)

    # Calculate the total number of unique players across all seasons
    total_unique_players_count = len(total_unique_players_all_seasons)

    # Calculate the sum of player counts for all seasons
    total_players_all_seasons = sum(len(players) for players in unique_players_by_season.values())

    # Calculate the average number of unique players per season
    average_unique_players_per_season = round(total_players_all_seasons / len(unique_players_by_season), )

    return unique_players_by_season, total_unique_players_count, total_players_all_seasons, average_unique_players_per_season

def generate_squad_churn_chart(output_path=None):
    from pathlib import Path

    teams = [
        "Chennai Super Kings",
        "Punjab Kings",
        "Gujarat Titans",
        "Royal Challengers Bangalore",
        "Kolkata Knight Riders",
        "Mumbai Indians",
        "Sunrisers Hyderabad",
        "Rajasthan Royals",
        "Lucknow Super Giants",
        "Delhi Capitals",
    ]
    team_counts = {}
    for team_name in teams:
        players_by_season, _, _, _ = total_unique_players_for_team_by_season(team_name)
        team_counts[team_name] = {
            str(season): len(players)
            for season, players in players_by_season.items()
        }

    seasons = sorted(
        {season for counts in team_counts.values() for season in counts},
        key=int,
    )
    if not seasons:
        raise ValueError("No IPL season data is available for the squad churn chart")

    frame = pd.DataFrame.from_dict(team_counts, orient="index").reindex(columns=seasons)
    output = Path(output_path) if output_path else (
        Path(__file__).resolve().parent
        / "static"
        / "graph_images"
        / "total_unique_players_for_team_by_season.png"
    )
    output.parent.mkdir(parents=True, exist_ok=True)

    figure, axis = plt.subplots(figsize=(12, 5.2), constrained_layout=True)
    sns.heatmap(
        frame,
        annot=True,
        fmt=".0f",
        cmap=sns.color_palette("coolwarm", as_cmap=True),
        linewidths=0.5,
        linecolor="#ffffff",
        cbar_kws={"label": "Players"},
        annot_kws={"fontsize": 8},
        ax=axis,
    )
    axis.set_title("Unique players used by franchise each season", loc="left", pad=12)
    axis.set_xlabel("IPL season")
    axis.set_ylabel("")
    axis.set_xticklabels(axis.get_xticklabels(), rotation=45, ha="right")
    axis.set_yticklabels(axis.get_yticklabels(), rotation=0)
    figure.savefig(output, dpi=160, bbox_inches="tight")
    plt.close(figure)
    return output


if __name__ == "__main__":
    print(generate_squad_churn_chart())
