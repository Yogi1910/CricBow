import pandas as pd
import plotly.express as px
import plotly.graph_objs as go
import plotly.io as pio
import plotly.offline as pyo
import seaborn as sns
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('agg')
import numpy as np
import csv,math
from scipy.interpolate import make_interp_spline

from data_cache import get_all_matches, plot_exists, ensure_graph_dir, artifact_exists
from chart_theme import (
    CB_ALERT,
    CB_GRID,
    CB_HUE,
    CB_INK,
    CB_MUTE,
    CB_PAPER,
    CB_SIGNAL,
    CB_SIGNAL_DEEP,
    CB_SIGNAL_SOFT,
    apply_cb_theme,
    label_bar_peaks,
    save_cb_fig,
)

apply_cb_theme()


def _over_from_ball(value) -> int:
    """Parse Cricsheet-style ball labels ('0.1', '19.5') into 0-based over numbers."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return -1
    text = str(value).strip()
    try:
        return int(text.split(".", 1)[0])
    except (TypeError, ValueError):
        try:
            return int(float(text))
        except (TypeError, ValueError):
            return -1


# ##########################    player.html   ############################################################################


teams_dict = {
    "Mumbai Indians": "MI","Royal Challengers Bangalore": "RCB","Royal Challengers Bengaluru": "RCB",
    "Kolkata Knight Riders": "KKR","Chennai Super Kings": "CSK",
    "Rajasthan Royals": "RR","Kings XI Punjab": "KXIP","Delhi Daredevils": "DC","Sunrisers Hyderabad": "SRH","Deccan Chargers": "DC",
    "Delhi Capitals": "DC","Pune Warriors": "PW","Gujarat Lions": "GL","Punjab Kings": "KXIP","Gujarat Titans": "GT","Rising Pune Supergiant": "RPS",
    "Lucknow Super Giants": "LSG","Kochi Tuskers Kerala": "KTK","Rising Pune Supergiants": "RPS"}

def batsmen_statistics_to_html(player_name="V Kohli"):
    data = get_all_matches()
    striker_rows = data.loc[data["striker"] == player_name]

    def player_statistics(innings_value):
        player_appearances = striker_rows
        if innings_value == 1:
            player_appearances = player_appearances.loc[player_appearances["innings"] == 1]
        elif innings_value == 2:
            player_appearances = player_appearances.loc[player_appearances["innings"] == 2]

        num_innings_player = player_appearances["match_id"].nunique()
        total_runs_off_bat = player_appearances["runs_off_bat"].sum()
        num_times_dismissed = int((player_appearances["player_dismissed"] == player_name).sum())
        num_times_notout = num_innings_player - num_times_dismissed
        avg = round(total_runs_off_bat / num_times_dismissed, 1) if num_times_dismissed > 0 else 0

        balls_faced = int(player_appearances["wides"].isna().sum())
        strike_rate = round((total_runs_off_bat * 100) / balls_faced, 1) if balls_faced > 0 else 0
        num_fours = int((player_appearances["runs_off_bat"] == 4).sum())
        num_sixes = int((player_appearances["runs_off_bat"] == 6).sum())

        match_runs = player_appearances.groupby("match_id")["runs_off_bat"].sum()
        count_100 = int((match_runs >= 100).sum())
        count_50 = int(((match_runs >= 50) & (match_runs < 100)).sum())
        count_30 = int(((match_runs >= 30) & (match_runs < 50)).sum())

        return {
            "Inns": num_innings_player,
            "Runs": total_runs_off_bat,
            "NO": num_times_notout,
            "Avg": avg,
            "Balls": balls_faced,
            "SR": strike_rate,
            "4s": num_fours,
            "6s": num_sixes,
            "100+": count_100,
            "50+": count_50,
            "30-50": count_30,
        }

    rows = {
        "1st": player_statistics(1),
        "2nd": player_statistics(2),
        "Total": player_statistics("both"),
    }
    combined_df = pd.DataFrame.from_dict(rows, orient="index")
    return combined_df.to_html(classes="player-stats-table")

def bowler_statistics_to_html(bowler_name="JJ Bumrah"):
    # Load CSV data into a DataFrame
    df = get_all_matches()
    
    # Filter rows where the bowler's name matches
    bowler_df = df[(df['bowler'] == bowler_name)]
    
    # Filter rows for 1st innings
    first_innings_df = bowler_df[bowler_df['innings'] == 1]
    
    # Filter rows for 2nd innings
    second_innings_df = bowler_df[bowler_df['innings'] == 2]
    
    # Calculate required statistics for 1st innings
    innings_1st = int(first_innings_df['match_id'].nunique())
    balls_delivered_1st = first_innings_df[(first_innings_df['wides'].isnull())].shape[0]

    

    runs_given_1st = int(first_innings_df['runs_off_bat'].sum() + first_innings_df['wides'].sum() + first_innings_df['noballs'].sum())

    notvalid_dismissals = ['run out', 'retired out', 'retire hurt']
    wickets_1st = first_innings_df[~first_innings_df['wicket_type'].isin(notvalid_dismissals)]['wicket_type'].count()


    if balls_delivered_1st==0:
        economy_1st = 0
        wicket_runs_1st = 0
        avg_1st = 0
        strike_rate_1st = 0
        five_wickets_hauls_1st = 0
        runs_given_1st = 0
    else:

        economy_1st = round(runs_given_1st / (balls_delivered_1st / 6), 2)
        
        wicket_runs_1st = first_innings_df['runs_off_bat'] + first_innings_df['extras']
        avg_1st = (wicket_runs_1st.sum() / wickets_1st).round(2) if wickets_1st > 0 else 0
        strike_rate_1st = (balls_delivered_1st / wickets_1st).round(2) if wickets_1st > 0 else 0

        match_wicket_counts_1st = first_innings_df.groupby('match_id')['wicket_type'].count()
        five_wickets_hauls_1st = match_wicket_counts_1st[match_wicket_counts_1st >= 5].count()
    
    # Calculate required statistics for 2nd innings
    innings_2nd = second_innings_df['match_id'].nunique()
    balls_delivered_2nd = second_innings_df[(second_innings_df['wides'].isnull())].shape[0]
    runs_given_2nd = int(second_innings_df['runs_off_bat'].sum() + second_innings_df['wides'].sum() + second_innings_df['noballs'].sum())
    wickets_2nd = second_innings_df[~second_innings_df['wicket_type'].isin(notvalid_dismissals)]['wicket_type'].count()

    if balls_delivered_2nd==0:
        economy_2nd = 0
        wicket_runs_2nd = 0
        avg_2nd = 0
        strike_rate_2nd = 0
        five_wickets_hauls_2nd = 0
        runs_given_2nd= 0

    else:

        

        
        economy_2nd = round(runs_given_2nd / (balls_delivered_2nd / 6), 2)
        
        wicket_runs_2nd = second_innings_df['runs_off_bat'] + second_innings_df['extras']
        avg_2nd = (wicket_runs_2nd.sum() / wickets_2nd).round(2) if wickets_2nd > 0 else 0
        strike_rate_2nd = (balls_delivered_2nd / wickets_2nd).round(2) if wickets_2nd > 0 else 0

        match_wicket_counts_2nd = second_innings_df.groupby('match_id')['wicket_type'].count()
        five_wickets_hauls_2nd = match_wicket_counts_2nd[match_wicket_counts_2nd >= 5].count()

    # Calculate total statistics
    total_innings = int(innings_1st +innings_2nd)
    total_balls_delivered = balls_delivered_1st + balls_delivered_2nd
    total_runs_given = runs_given_1st + runs_given_2nd
    total_wickets_taken = wickets_1st + wickets_2nd
    total_economy = 0 if total_balls_delivered==0 else round(total_runs_given / (total_balls_delivered / 6), 2)
    total_avg = ((wicket_runs_1st.sum() + wicket_runs_2nd.sum()) / total_wickets_taken).round(2) if total_wickets_taken > 0 else 0
    total_strike_rate = (total_balls_delivered / total_wickets_taken).round(2) if total_wickets_taken > 0 else 0
    total_five_wickets_hauls = five_wickets_hauls_1st + five_wickets_hauls_2nd
    
    # Create DataFrames for each innings and the total
    innings_1st_df = pd.DataFrame({

        'Inns': [innings_1st],
        'Balls': [balls_delivered_1st],
        'Runs': [runs_given_1st],
        'Wkts': [wickets_1st],
        'Econ': [economy_1st],
        'Avg': [avg_1st],
        'SR': [strike_rate_1st],
        '5W': [five_wickets_hauls_1st]
    })
    
    innings_2nd_df = pd.DataFrame({

        'Inns': [innings_2nd],
        'Balls': [balls_delivered_2nd],
        'Runs': [runs_given_2nd],
        'Wkts': [wickets_2nd],
        'Econ': [economy_2nd],
        'Avg': [avg_2nd],
        'SR': [strike_rate_2nd],
        '5W': [five_wickets_hauls_2nd]
    })
    
    total_df = pd.DataFrame({
        'Inns': [int(total_innings)],
        'Balls': [total_balls_delivered],
        'Runs': [total_runs_given],
        'Wkts': [total_wickets_taken],
        'Econ': [total_economy],
        'Avg': [total_avg],
        'SR': [total_strike_rate],
        '5W': [total_five_wickets_hauls]
    })
    
    # Concatenate DataFrames and reset index
    result_df = pd.concat([innings_1st_df, innings_2nd_df, total_df]).reset_index(drop=True)
    result_df.index =  ["1st", "2nd","Total"] 
    


    return result_df.to_html(index=True, classes="player-stats-table")

def html_runs_balls_per_match(player_name="V Kohli"):
    """Recent innings form — last 40 scores with rolling average (story: current form)."""
    ensure_graph_dir()
    if plot_exists(f"runs_bar_plot_{player_name}.png"):
        return
    data = get_all_matches()
    player_data = data[data["striker"] == player_name]
    if player_data.empty:
        return

    match_stats = (
        player_data.groupby("match_id", sort=True)
        .agg(
            total_runs=("runs_off_bat", "sum"),
            dismissed=("player_dismissed", lambda s: int((s == player_name).sum())),
        )
        .reset_index()
    )
    if match_stats.empty:
        return

    match_stats = match_stats.tail(40).reset_index(drop=True)
    match_stats["innings_no"] = np.arange(1, len(match_stats) + 1)
    cum_outs = match_stats["dismissed"].cumsum().replace(0, np.nan)
    match_stats["running_avg"] = match_stats["total_runs"].cumsum() / cum_outs

    fig, ax = plt.subplots(figsize=(10, 4.8))
    colors = [CB_ALERT if r == 0 else CB_SIGNAL for r in match_stats["total_runs"]]
    ax.bar(match_stats["innings_no"], match_stats["total_runs"], color=colors, width=0.78, linewidth=0)
    ax.plot(
        match_stats["innings_no"],
        match_stats["running_avg"],
        color=CB_INK,
        linewidth=2.2,
        label="Running average",
    )
    ax.set_title("Recent innings (last 40)")
    ax.set_xlabel("")
    ax.set_ylabel("")
    step = 5 if len(match_stats) > 20 else 1
    ticks = match_stats["innings_no"][::step]
    ax.set_xticks(ticks)
    ax.set_xticklabels(ticks)
    ax.legend(loc="upper left")
    label_bar_peaks(ax, top_n=1, color=CB_SIGNAL_DEEP)
    ymax = float(match_stats["total_runs"].max() or 1)
    ax.set_ylim(0, ymax * 1.14)
    plt.tight_layout()
    save_cb_fig(f"static/graph_images/runs_bar_plot_{player_name}.png")


def _season_runs_series(player_name: str):
    """Return (seasons, runs) lists for a batter, or (None, None) if empty."""
    data = get_all_matches()
    player_data = data[data["striker"] == player_name]
    if player_data.empty:
        return None, None
    season_stats = player_data.groupby("season")["runs_off_bat"].sum()
    if season_stats.empty:
        return None, None
    seasons = season_stats.index.astype(str).tolist()
    runs = [float(v) for v in season_stats.values]
    return seasons, runs


def season_runs_insight(player_name: str) -> str | None:
    """One-line editorial insight for the featured season chart."""
    seasons, runs = _season_runs_series(player_name)
    if not seasons:
        return None
    peak_i = max(range(len(runs)), key=lambda i: runs[i])
    return f"Peak {int(runs[peak_i])} runs in {seasons[peak_i]}. Hover any season for the exact total."


def plotly_runs_by_season_figure(player_name: str = "V Kohli"):
    """Interactive Plotly figure dict for featured season chart (JSON-serializable)."""
    import json

    seasons, runs = _season_runs_series(player_name)
    if not seasons:
        return None

    peak_i = max(range(len(runs)), key=lambda i: runs[i])
    peak = max(runs) or 1.0
    colors = []
    for i, r in enumerate(runs):
        if i == peak_i:
            colors.append(CB_SIGNAL_DEEP)
        elif r >= peak * 0.7:
            colors.append(CB_SIGNAL)
        else:
            colors.append(CB_SIGNAL_SOFT)
    text = [f"{int(r)}" if i == peak_i else "" for i, r in enumerate(runs)]

    fig = go.Figure(
        data=[
            go.Bar(
                x=seasons,
                y=runs,
                marker=dict(color=colors, line=dict(width=0), cornerradius=3),
                hovertemplate="<b>%{x}</b><br>%{y:.0f} runs<extra></extra>",
                text=text,
                textposition="outside",
                textfont=dict(color=CB_SIGNAL_DEEP, size=12, family="Manrope, system-ui, sans-serif"),
                cliponaxis=False,
                width=0.72,
            )
        ]
    )
    fig.update_layout(
        height=340,
        margin=dict(l=52, r=24, t=36, b=72),
        paper_bgcolor="#ffffff",
        plot_bgcolor="#fafcfa",
        font=dict(color=CB_INK, family="Manrope, system-ui, sans-serif", size=12),
        showlegend=False,
        bargap=0.22,
        hoverlabel=dict(
            bgcolor="#ffffff",
            bordercolor=CB_SIGNAL_SOFT,
            font=dict(color=CB_INK, size=13, family="Manrope, system-ui, sans-serif"),
        ),
        xaxis=dict(
            tickangle=-40,
            showgrid=False,
            zeroline=False,
            color=CB_MUTE,
            tickfont=dict(size=11),
            fixedrange=True,
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor=CB_GRID,
            zeroline=False,
            color=CB_MUTE,
            tickfont=dict(size=11),
            rangemode="tozero",
            fixedrange=True,
            title=dict(text="Runs", font=dict(size=11, color=CB_MUTE)),
        ),
    )
    # to_json normalizes numpy types for Flask jsonify
    return json.loads(fig.to_json())


def png_runs_scored_per_season(player_name="V Kohli"):
    ensure_graph_dir()
    if plot_exists(f"runs_per_season_bar_plot_{player_name}.png"):
        return
    seasons, runs = _season_runs_series(player_name)
    if not seasons:
        return

    peak = max(runs) if runs else 1.0
    peak_i = max(range(len(runs)), key=lambda i: runs[i])
    bar_colors = [
        CB_SIGNAL_DEEP if i == peak_i else (CB_SIGNAL if r >= peak * 0.7 else CB_SIGNAL_SOFT)
        for i, r in enumerate(runs)
    ]
    plt.figure(figsize=(10, 5.4))
    ax = plt.gca()
    x = list(range(len(seasons)))
    ax.bar(x, runs, color=bar_colors, width=0.72, linewidth=0)
    ax.set_xticks(x)
    ax.set_xticklabels(seasons, rotation=45, ha="right")

    plt.title("Runs by season")
    plt.xlabel("")
    plt.ylabel("")
    label_bar_peaks(ax, top_n=1, color=CB_SIGNAL_DEEP)
    ymax = max(runs) if runs else 0
    ax.set_ylim(0, ymax * 1.14 if ymax else 1)

    plt.tight_layout()
    save_cb_fig("static/graph_images/runs_per_season_bar_plot_{}.png".format(player_name))

def _shade_over_phases(ax) -> None:
    """Subtle powerplay / middle / death bands for over charts."""
    ax.axvspan(0.5, 6.5, color=CB_SIGNAL_SOFT, alpha=0.12, zorder=0)
    ax.axvspan(6.5, 16.5, color="#eef1ec", alpha=0.55, zorder=0)
    ax.axvspan(16.5, 20.5, color=CB_SIGNAL, alpha=0.08, zorder=0)


def plot_runs_and_strike_rate_curve(player_name="V Kohli"):
    ensure_graph_dir()
    if plot_exists(f"plot_runs_and_strike_rate_curve_{player_name}.png"):
        return
    df = get_all_matches().copy()
    df["over_no"] = df["ball"].map(_over_from_ball) + 1
    player_df = df[df["striker"] == player_name]
    if player_df.empty:
        return

    overs = list(range(1, 21))
    runs, strike_rates = [], []
    for over in overs:
        over_df = player_df[player_df["over_no"] == over]
        r = float(over_df["runs_off_bat"].sum())
        b = int(over_df.shape[0])
        runs.append(r)
        strike_rates.append(round(r / b * 100, 1) if b else 0.0)

    overs_smooth = np.linspace(1, 20, 400)
    runs_smooth = make_interp_spline(overs, runs, k=2)(overs_smooth)
    sr_smooth = make_interp_spline(overs, strike_rates, k=2)(overs_smooth)

    fig, ax1 = plt.subplots(figsize=(10, 5))
    _shade_over_phases(ax1)
    ax1.plot(overs_smooth, runs_smooth, color=CB_INK, label="Runs", linewidth=2.4)
    ax1.tick_params(axis="y", labelcolor=CB_INK)
    ax1.set_xlim(0.5, 20.5)
    ax1.set_xticks([1, 6, 11, 16, 20])

    ax2 = ax1.twinx()
    ax2.plot(overs_smooth, sr_smooth, color=CB_SIGNAL, label="Strike rate", linewidth=2.4)
    ax2.tick_params(axis="y", labelcolor=CB_SIGNAL)

    ax1.set_title("Tempo by over")
    ax1.set_xlabel("")
    ax1.set_ylabel("")
    ax2.set_ylabel("")
    lines, labels = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines + lines2, labels + labels2, loc="upper left")
    fig.tight_layout()
    save_cb_fig(f"static/graph_images/plot_runs_and_strike_rate_curve_{player_name}.png")


def plot_dismissals_and_balls_faced_dual_axis(player_name="V Kohli"):
    ensure_graph_dir()
    if plot_exists(f"plot_balls_and_dismissals_{player_name}.png"):
        return
    df = get_all_matches().copy()
    df["over_no"] = df["ball"].map(_over_from_ball) + 1
    player_df = df[df["striker"] == player_name]
    if player_df.empty:
        return

    overs = list(range(1, 21))
    dismissals = []
    balls_faced = []
    for over in overs:
        over_df = player_df[player_df["over_no"] == over]
        dismissals.append(int((over_df["player_dismissed"] == player_name).sum()))
        balls_faced.append(int(over_df.shape[0]))

    fig, ax1 = plt.subplots(figsize=(10, 4.8))
    _shade_over_phases(ax1)
    ax1.bar(overs, dismissals, color=CB_SIGNAL_DEEP, width=0.7, label="Dismissals", zorder=2)
    ax1.set_ylabel("Dismissals", color=CB_SIGNAL_DEEP)
    ax1.tick_params(axis="y", labelcolor=CB_SIGNAL_DEEP)
    ax1.set_xticks([1, 6, 11, 16, 20])
    ax1.set_xlim(0.5, 20.5)

    ax2 = ax1.twinx()
    ax2.plot(overs, balls_faced, color=CB_INK, marker="o", markersize=4, linewidth=2.2, label="Balls faced")
    ax2.set_ylabel("Balls faced", color=CB_INK)
    ax2.tick_params(axis="y", labelcolor=CB_INK)

    ax1.set_title("Risk by over")
    ax1.set_xlabel("")
    lines, labels = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines + lines2, labels + labels2, loc="upper left")
    fig.tight_layout()
    save_cb_fig(f"static/graph_images/plot_balls_and_dismissals_{player_name}.png")


def plot_metrics_balls_per_bar_chart(player_name="V Kohli"):
    """Boundary frequency by phase only — one clear comparison."""
    ensure_graph_dir()
    if plot_exists(f"plot_metrics_balls_per_bar_chart_{player_name}.png"):
        return
    df = get_all_matches().copy()
    df["over_no"] = df["ball"].map(_over_from_ball) + 1
    player_df = df[df["striker"] == player_name]
    if player_df.empty:
        return

    phases = [("Powerplay", 1, 6), ("Middle", 7, 16), ("Death", 17, 20)]
    rows = []
    for label, lo, hi in phases:
        part = player_df[(player_df["over_no"] >= lo) & (player_df["over_no"] <= hi)]
        balls = int(part.shape[0])
        fours = int((part["runs_off_bat"] == 4).sum())
        sixes = int((part["runs_off_bat"] == 6).sum())
        rows.append({"Phase": label, "Metric": "Balls / 4", "Value": (balls / fours) if fours else 0})
        rows.append({"Phase": label, "Metric": "Balls / 6", "Value": (balls / sixes) if sixes else 0})

    plot_df = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(10, 4.8))
    sns.barplot(
        data=plot_df,
        x="Phase",
        y="Value",
        hue="Metric",
        palette=[CB_SIGNAL, CB_INK],
        ax=ax,
        errorbar=None,
    )
    ax.set_title("Boundary rate by phase")
    ax.set_xlabel("")
    ax.set_ylabel("Balls between boundaries")
    ax.legend(title=None, loc="upper right")
    fig.tight_layout()
    save_cb_fig(f"static/graph_images/plot_metrics_balls_per_bar_chart_{player_name}.png")


def plot_dismissal_types_bar(player_name="V Kohli"):
    ensure_graph_dir()
    if plot_exists(f"dismissal_types_bar_chart_{player_name}.png"):
        return
    df = get_all_matches()
    player_df = df[(df["striker"] == player_name) & (df["wicket_type"].notna())].copy()
    if player_df.empty:
        return
    player_df["wicket_type"] = player_df["wicket_type"].astype(str).replace("caught and bowled", "c&b")

    dismissal_types = player_df["wicket_type"].value_counts()
    if dismissal_types.empty:
        return
    # Fold rare modes so the chart stays readable.
    if len(dismissal_types) > 6:
        head = dismissal_types.head(5)
        other = int(dismissal_types.iloc[5:].sum())
        dismissal_types = pd.concat([head, pd.Series({"other": other})])

    total = float(dismissal_types.sum())
    labels = dismissal_types.index.tolist()
    values = dismissal_types.astype(float).tolist()
    peak_i = int(np.argmax(values))
    colors = [CB_SIGNAL_DEEP if i == peak_i else CB_SIGNAL_SOFT for i in range(len(values))]

    fig, ax = plt.subplots(figsize=(10, 4.6))
    x = np.arange(len(labels))
    ax.bar(x, values, color=colors, width=0.72, linewidth=0)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=0)
    ax.set_title("How they get out")
    ax.set_xlabel("")
    ax.set_ylabel("")
    for i, count in enumerate(values):
        ax.text(i, count + max(values) * 0.02, f"{count / total * 100:.0f}%", ha="center", va="bottom", fontsize=10, color=CB_MUTE)
    ax.set_ylim(0, max(values) * 1.18)
    fig.tight_layout()
    save_cb_fig(f"static/graph_images/dismissal_types_bar_chart_{player_name}.png")

def _short_venue_label(venue: str, max_len: int = 26) -> str:
    """Keep stadium labels readable on the player chart."""
    name = str(venue).split(",")[0].strip()
    if len(name) <= max_len:
        return name
    return name[: max_len - 1].rstrip() + "…"


def plot_average_runs_by_stadium(player_name="V Kohli", min_unique_matches=5):
    ensure_graph_dir()
    if plot_exists(f"stadium_average_chart_{player_name}.png"):
        return
    df = get_all_matches()
    player_df = df[df["striker"] == player_name]

    matches_by_venue = player_df.groupby("venue")["match_id"].nunique()
    qualified_venues = matches_by_venue.index[matches_by_venue >= min_unique_matches]

    if len(qualified_venues) < 5:
        fig, ax = plt.subplots(figsize=(10, 4.5))
        ax.text(
            0.5,
            0.5,
            f"{player_name} has not played enough matches in any venue.",
            ha="center",
            va="center",
            transform=ax.transAxes,
            fontsize=13,
            color=CB_MUTE,
        )
        ax.set_axis_off()
    else:
        qualified_player_df = player_df[player_df["venue"].isin(qualified_venues)]
        avg_runs_by_stadium = (
            qualified_player_df.groupby("venue")["runs_off_bat"].sum()
            / qualified_player_df.groupby("venue")["match_id"].nunique()
        ).sort_values(ascending=False).head(12)

        labels = [_short_venue_label(v) for v in avg_runs_by_stadium.index]
        values = avg_runs_by_stadium.astype(float).tolist()
        n = len(values)
        fig_h = max(4.8, 0.48 * n + 1.4)
        fig, ax = plt.subplots(figsize=(10, fig_h))
        y = list(range(n))
        ax.barh(y, values, color=CB_SIGNAL, height=0.68, linewidth=0)
        ax.set_yticks(y)
        ax.set_yticklabels(labels, fontsize=9)
        ax.invert_yaxis()
        ax.set_xlabel("")
        ax.set_ylabel("")
        ax.set_title(f"Average by stadium (min {min_unique_matches})")
        if values:
            ax.set_xlim(0, max(values) * 1.12)

    plt.tight_layout()
    save_cb_fig("static/graph_images/stadium_average_chart_{}.png".format(player_name), horizontal=True)

def plot_average_runs_against_teams(player_name="V Kohli", min_unique_matches=5):
    ensure_graph_dir()
    if plot_exists(f"opposition_average_chart_{player_name}.png"):
        return
    # Read the CSV file
    df = get_all_matches()

    # Filter rows for the specified player
    player_df = df[df['striker'] == player_name]

    # Group by bowling team and calculate average runs per unique match
    avg_runs_against_teams = (player_df.groupby('bowling_team')['runs_off_bat'].sum() /
                              player_df.groupby('bowling_team')['match_id'].nunique())

    # Filter teams where the player has played at least min_unique_matches
    qualified_teams = avg_runs_against_teams.index[player_df.groupby('bowling_team')['match_id'].nunique() >= min_unique_matches]

    # Create a new figure and axis
    fig, ax = plt.subplots(figsize=(10, 5))

    # Check if there are enough qualified teams to plot
    if len(qualified_teams) < 1:
        message = f"{player_name} has not played enough matches against any bowling team. Not enough data to plot."
        # Display the message as text in the center of the plot
        ax.text(0.5, 0.5, message, horizontalalignment='center', verticalalignment='center', transform=ax.transAxes, fontsize=14, color=CB_MUTE)
    else:
        # Filter rows for qualified teams and group by team to calculate average runs
        qualified_player_df = player_df.loc[player_df['bowling_team'].isin(qualified_teams)].copy()

        # Replace team names with abbreviations using teams_dict
        qualified_player_df['bowling_team'] = (
            qualified_player_df['bowling_team'].astype(str).replace(teams_dict)
        )

        # Calculate average runs against teams
        avg_runs_against_teams = (qualified_player_df.groupby('bowling_team')['runs_off_bat'].sum() /
                                  qualified_player_df.groupby('bowling_team')['wicket_type'].count())

        avg_runs_against_teams = avg_runs_against_teams.sort_values(ascending=False)

        ax = sns.barplot(x=avg_runs_against_teams.index, y=avg_runs_against_teams.values, color=CB_SIGNAL)

        ax.set_xlabel('')
        ax.set_ylabel('')
        ax.set_title(f"Average vs opposition (min {min_unique_matches})")
        ax.tick_params(axis="x", labelrotation=0)
        label_bar_peaks(ax, top_n=3)

    plt.tight_layout()
    save_cb_fig("static/graph_images/opposition_average_chart_{}.png".format(player_name))

def generate_player_bowler_plots(player_name="V Kohli", min_balls=20):
    """Single story: which bowlers dismiss this batter most (qualified sample)."""
    ensure_graph_dir()
    if plot_exists(f"bowler_bar_plots_{player_name}.png"):
        return

    match_data = get_all_matches()
    faced = match_data[match_data["striker"] == player_name]
    balls_by_bowler = faced.groupby("bowler")["ball"].count()
    qualified = balls_by_bowler[balls_by_bowler >= min_balls].index

    dismissals = match_data[match_data["player_dismissed"] == player_name]["bowler"].value_counts()
    dismissals = dismissals[dismissals.index.isin(qualified)].head(8)

    fig, ax = plt.subplots(figsize=(10, max(4.2, 0.45 * max(len(dismissals), 1) + 1.2)))
    if dismissals.empty:
        ax.axis("off")
        ax.text(
            0.5,
            0.5,
            f"Not enough qualified bowler dismissals for {player_name}.",
            ha="center",
            va="center",
            fontsize=13,
            color=CB_MUTE,
        )
    else:
        labels = dismissals.index.tolist()[::-1]
        values = dismissals.astype(float).tolist()[::-1]
        colors = [CB_SIGNAL_DEEP if v == max(values) else CB_SIGNAL for v in values]
        y = np.arange(len(labels))
        ax.barh(y, values, color=colors, height=0.68, linewidth=0)
        ax.set_yticks(y)
        ax.set_yticklabels(labels, fontsize=9)
        ax.set_xlabel("")
        ax.set_title("Bowlers who dismiss them most")
        ax.set_xlim(0, max(values) * 1.15)
        for yi, v in zip(y, values):
            ax.text(v + 0.08, yi, f"{int(v)}", va="center", fontsize=9, color=CB_MUTE)

    fig.tight_layout()
    save_cb_fig(f"static/graph_images/bowler_bar_plots_{player_name}.png", horizontal=True)


def _mean_innings_path(player_df: pd.DataFrame, player_name: str, max_balls: int = 60) -> pd.DataFrame:
    """Average cumulative runs by balls faced across innings."""
    paths = []
    for _, group in player_df.groupby("match_id", sort=False):
        balls = 0
        runs = 0
        for _, row in group.iterrows():
            if pd.isna(row.get("wides")):
                balls += 1
            runs += float(row["runs_off_bat"] or 0)
            if balls > 0:
                paths.append({"balls": balls, "runs": runs})
            if balls >= max_balls:
                break
    if not paths:
        return pd.DataFrame(columns=["balls", "runs"])
    path_df = pd.DataFrame(paths)
    return path_df.groupby("balls", as_index=False)["runs"].mean()


def plot_runs_warm(player_name="V Kohli"):
    """Typical scoring path — mean runs vs balls in 1st vs 2nd innings."""
    ensure_graph_dir()
    if plot_exists(f"runs_warm_{player_name}.png"):
        return
    data = get_all_matches()
    inn1 = data[(data["striker"] == player_name) & (data["innings"] == 1)]
    inn2 = data[(data["striker"] == player_name) & (data["innings"] == 2)]
    if inn1.empty and inn2.empty:
        return

    path1 = _mean_innings_path(inn1, player_name)
    path2 = _mean_innings_path(inn2, player_name)

    fig, ax = plt.subplots(figsize=(10, 4.8))
    if not path1.empty:
        ax.plot(path1["balls"], path1["runs"], color=CB_INK, linewidth=2.4, label="1st innings")
    if not path2.empty:
        ax.plot(path2["balls"], path2["runs"], color=CB_SIGNAL, linewidth=2.4, label="2nd innings")
    ax.set_title("Typical innings shape")
    ax.set_xlabel("Balls faced")
    ax.set_ylabel("Average runs")
    ax.legend(loc="upper left")
    fig.tight_layout()
    save_cb_fig(f"static/graph_images/runs_warm_{player_name}.png")


def plot_boundaries_for_player(player_name="V Kohli"):
    """Fours and sixes counted by over — where the hitting happens."""
    ensure_graph_dir()
    if plot_exists(f"boundaries_for_player_{player_name}.png"):
        return
    data = get_all_matches()
    player_data = data[data["striker"] == player_name].copy()
    if player_data.empty:
        return

    player_data["over_no"] = player_data["ball"].map(_over_from_ball) + 1
    valid = player_data[player_data["wides"].isnull()]
    overs = list(range(1, 21))
    fours = []
    sixes = []
    for over in overs:
        part = valid[valid["over_no"] == over]
        fours.append(int((part["runs_off_bat"] == 4).sum()))
        sixes.append(int((part["runs_off_bat"] == 6).sum()))

    fig, ax = plt.subplots(figsize=(10, 4.8))
    _shade_over_phases(ax)
    x = np.arange(1, 21)
    ax.bar(x - 0.18, fours, width=0.36, color=CB_SIGNAL, label="Fours", linewidth=0)
    ax.bar(x + 0.18, sixes, width=0.36, color=CB_INK, label="Sixes", linewidth=0)
    ax.set_xlim(0.5, 20.5)
    ax.set_xticks([1, 6, 11, 16, 20])
    ax.set_title("Boundaries by over")
    ax.set_xlabel("")
    ax.set_ylabel("")
    ax.legend(loc="upper left")
    fig.tight_layout()
    save_cb_fig(f"static/graph_images/boundaries_for_player_{player_name}.png")

# ##########################    team.html   ############################################################################


def _short_season_label(season) -> str:
    text = str(season)
    return text[-2:] if len(text) >= 2 else text


def _team_innings_totals(team_name: str) -> pd.DataFrame:
    data = get_all_matches()
    team_data = data[data["batting_team"] == team_name].copy()
    if team_data.empty:
        return team_data
    team_data["total_runs"] = team_data["runs_off_bat"] + team_data["extras"].fillna(0)
    return (
        team_data.groupby(["season", "match_id", "innings"], observed=True)["total_runs"]
        .sum()
        .reset_index()
    )


def _team_phase_frame(team_name: str) -> pd.DataFrame:
    data = get_all_matches()
    team_data = data[data["batting_team"] == team_name].copy()
    if team_data.empty:
        return team_data
    team_data["total_runs"] = team_data["runs_off_bat"] + team_data["extras"].fillna(0)
    team_data["over"] = team_data["ball"].map(_over_from_ball)

    def _phase(over: float) -> str:
        if over <= 5:
            return "Powerplay"
        if over <= 15:
            return "Middle"
        return "Death"

    team_data["phase"] = team_data["over"].map(_phase)
    return team_data


def generate_average_total_runs_per_inning(team_name="Chennai Super Kings"):
    """Featured: bat-first vs chase average totals by season (one clear chart)."""
    ensure_graph_dir()
    if artifact_exists(f"static/graph_images_team/ave_runs_per_season_{team_name}.png"):
        return
    innings = _team_innings_totals(team_name)
    if innings.empty:
        return

    season_avg = (
        innings.groupby(["season", "innings"], observed=True)["total_runs"].mean().reset_index()
    )
    season_avg["season_label"] = season_avg["season"].map(_short_season_label)
    season_avg["Innings"] = season_avg["innings"].map({1: "Bat first", 2: "Chase"})

    fig, ax = plt.subplots(figsize=(10, 5.2))
    sns.barplot(
        data=season_avg,
        x="season_label",
        y="total_runs",
        hue="Innings",
        palette={"Bat first": CB_INK, "Chase": CB_SIGNAL},
        ax=ax,
        errorbar=None,
    )
    ax.set_title("Season totals: bat first vs chase")
    ax.set_xlabel("")
    ax.set_ylabel("Avg innings total")
    ax.legend(title=None, loc="upper left")
    ymin = max(100, float(season_avg["total_runs"].min()) - 15)
    ymax = float(season_avg["total_runs"].max()) + 12
    ax.set_ylim(ymin, ymax)
    fig.tight_layout()
    save_cb_fig(f"static/graph_images_team/ave_runs_per_season_{team_name}.png")


def generate_boxplot_per_season(team_name="Chennai Super Kings"):
    """Consistency story: spread of innings totals each season."""
    ensure_graph_dir()
    if artifact_exists(f"static/graph_images_team/boxplot_per_season_{team_name}.png"):
        return
    innings = _team_innings_totals(team_name)
    if innings.empty:
        return

    innings = innings.copy()
    innings["season_label"] = innings["season"].map(_short_season_label)
    innings["Innings"] = innings["innings"].map({1: "Bat first", 2: "Chase"})

    fig, ax = plt.subplots(figsize=(10, 5))
    sns.boxplot(
        data=innings,
        x="season_label",
        y="total_runs",
        hue="Innings",
        palette={"Bat first": CB_SIGNAL, "Chase": CB_MUTE},
        width=0.75,
        flierprops=dict(marker="o", markersize=4, markerfacecolor=CB_ALERT, markeredgecolor=CB_ALERT),
        ax=ax,
    )
    ax.set_title("How consistent are totals")
    ax.set_xlabel("")
    ax.set_ylabel("Innings total")
    ax.legend(title=None, loc="upper right")
    ax.set_ylim(70, max(float(innings["total_runs"].max()), 240) + 10)
    fig.tight_layout()
    save_cb_fig(f"static/graph_images_team/boxplot_per_season_{team_name}.png")


def generate_average_scores_curves(team_name="Chennai Super Kings"):
    """Phase scoring over seasons — three lines, one panel."""
    ensure_graph_dir()
    if artifact_exists(f"static/graph_images_team/avg_runs_per_period_{team_name}.png"):
        return
    team_data = _team_phase_frame(team_name)
    if team_data.empty:
        return

    phase_avg = (
        team_data.groupby(["season", "match_id", "phase"], observed=True)["total_runs"]
        .sum()
        .groupby(["season", "phase"])
        .mean()
        .reset_index()
    )
    if phase_avg.empty:
        return
    phase_avg["season_label"] = phase_avg["season"].map(_short_season_label)
    order = ["Powerplay", "Middle", "Death"]
    colors = {"Powerplay": CB_SIGNAL_SOFT, "Middle": CB_SIGNAL, "Death": CB_SIGNAL_DEEP}

    fig, ax = plt.subplots(figsize=(10, 5))
    for phase in order:
        part = phase_avg[phase_avg["phase"] == phase].sort_values("season")
        if part.empty:
            continue
        ax.plot(
            part["season_label"],
            part["total_runs"],
            marker="o",
            markersize=4.5,
            linewidth=2.3,
            color=colors[phase],
            label=phase,
        )
    ax.set_title("Runs by phase over seasons")
    ax.set_xlabel("")
    ax.set_ylabel("Avg runs in phase")
    ax.legend(title=None, loc="upper left")
    fig.tight_layout()
    save_cb_fig(f"static/graph_images_team/avg_runs_per_period_{team_name}.png")


def generate_dismissals_per_period(team_name="Chennai Super Kings"):
    """Where wickets fall by phase — one chart, not a 6-panel dump."""
    ensure_graph_dir()
    if artifact_exists(f"static/graph_images_team/avg_runs_dismissals_per_period_{team_name}.png"):
        return
    team_data = _team_phase_frame(team_name)
    if team_data.empty:
        return

    dismissals = (
        team_data[team_data["player_dismissed"].notna()]
        .groupby(["season", "match_id", "phase"], observed=True)
        .size()
        .groupby(["season", "phase"])
        .mean()
        .reset_index(name="dismissals")
    )
    if dismissals.empty:
        return
    dismissals["season_label"] = dismissals["season"].map(_short_season_label)
    order = ["Powerplay", "Middle", "Death"]
    colors = {"Powerplay": CB_SIGNAL_SOFT, "Middle": CB_SIGNAL, "Death": CB_INK}

    fig, ax = plt.subplots(figsize=(10, 5))
    for phase in order:
        part = dismissals[dismissals["phase"] == phase].sort_values("season")
        if part.empty:
            continue
        ax.plot(
            part["season_label"],
            part["dismissals"],
            marker="o",
            markersize=4.5,
            linewidth=2.3,
            color=colors[phase],
            label=phase,
        )
    ax.set_title("Wickets by phase over seasons")
    ax.set_xlabel("")
    ax.set_ylabel("Avg wickets in phase")
    ax.legend(title=None, loc="upper left")
    fig.tight_layout()
    save_cb_fig(f"static/graph_images_team/avg_runs_dismissals_per_period_{team_name}.png")


def get_unique_strikers(team_name="Channai Super Kings"):
    data = get_all_matches()
    mask = (data["batting_team"] == team_name) & (data["season"] == "2022")
    return data.loc[mask, "striker"].dropna().unique().tolist()

def get_unique_bowlers(team_name="Chennai Super Kings"):
    data = get_all_matches()
    mask = (data["bowling_team"] == team_name) & (data["season"] == "2022")
    return data.loc[mask, "bowler"].dropna().unique().tolist()

