from flask import Flask, render_template, request, jsonify, Response, url_for, redirect, abort, send_file
import logging
import os
import re
from pathlib import Path
from copy import deepcopy
from bs4 import BeautifulSoup
from urllib.parse import quote

from data_cache import (
    get_all_players,
    get_all_matches,
    get_all_match_info,
    plot_exists,
    artifact_exists,
    missing_required_files,
    print_data_status,
    ensure_graph_dir,
    warm_caches,
)
from functools import lru_cache
from records_view import build_records_context
import fantasy_view

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("cricbow")


from data_preparation import batsmen_statistics_to_html, bowler_statistics_to_html,html_runs_balls_per_match, png_runs_scored_per_season
from data_preparation import plot_runs_and_strike_rate_curve,plot_dismissals_and_balls_faced_dual_axis
from data_preparation import plot_metrics_balls_per_bar_chart, plot_dismissal_types_bar, plot_average_runs_by_stadium
from data_preparation import plot_average_runs_against_teams,generate_player_bowler_plots
from data_preparation import generate_average_scores_curves, generate_dismissals_per_period, generate_boxplot_per_season
from data_preparation import plot_runs_warm,plot_boundaries_for_player, generate_average_total_runs_per_inning
from data_preparation import plotly_runs_by_season_figure, season_runs_insight


from ipl import get_top_players, get_players_df_with_most_teams, generate_squad_churn_chart

from team import generate_top_players_table, get_players_df_with_most_seasons_for_team, get_top_players_for_team


app = Flask(__name__)
_SECRET = os.environ.get("SECRET_KEY", "cricbow-dev-only-change-me")
app.config["SECRET_KEY"] = _SECRET
# Never leave the interactive debugger on in real deployments.
app.config["DEBUG"] = os.environ.get("FLASK_DEBUG", "0") in ("1", "true", "True")
_IS_PRODUCTION = bool(
    os.environ.get("DYNO")
    or os.environ.get("RENDER")
    or os.environ.get("RAILWAY_ENVIRONMENT")
    or os.environ.get("FLASK_ENV") == "production"
)
# On-request matplotlib is fine locally; off by default in production (prebuild charts).
_default_charts = "0" if _IS_PRODUCTION else "1"
GENERATE_CHARTS_ON_REQUEST = os.environ.get("CRICBOW_GENERATE_CHARTS", _default_charts) in (
    "1",
    "true",
    "True",
)
if _IS_PRODUCTION and _SECRET == "cricbow-dev-only-change-me":
    log.warning("SECRET_KEY is still the insecure default — set SECRET_KEY in the environment")

SITE_NAME = "CricBow"
SITE_TAGLINE = "IPL analysis that cuts through the noise"
DEFAULT_KEYWORDS = (
    "IPL stats, IPL analysis, cricket analytics, fantasy cricket, "
    "player statistics, IPL records, team form, CricBow"
)

SEO_PAGES = {
    "home": {
        "page_title": "IPL stats, fantasy edges & records",
        "page_description": (
            "Explore IPL ball-by-ball stats, player careers, team trends, fantasy matchups, "
            "and league records in one cricket analytics desk."
        ),
    },
    "player": {
        "page_title": "IPL player statistics",
        "page_description": (
            "Search IPL player stats, career splits, season charts, venues, and opposition "
            "matchups. Browse profiles from every season in the archive."
        ),
    },
    "team": {
        "page_title": "IPL team analytics",
        "page_description": (
            "Season patterns, top performers, and scoring trends for every IPL franchise."
        ),
    },
    "ipl": {
        "page_title": "IPL league insights",
        "page_description": (
            "Champions history, multi-team careers, and league-wide IPL trends in one place."
        ),
    },
    "fantasy": {
        "page_title": "Fantasy cricket desk",
        "page_description": (
            "Head-to-head edges, stadium tendencies, and last-five form for smarter fantasy picks."
        ),
    },
    "records": {
        "page_title": "IPL records & milestones",
        "page_description": (
            "Most runs, best bowling figures, fastest fifties, and the IPL marks worth arguing about."
        ),
    },
    "blog": {
        "page_title": "Cricket blog & essays",
        "page_description": (
            "Evergreen cricket essays from the CricBow desk — lasting ideas, not match-day noise."
        ),
    },
    "data_methods": {
        "page_title": "IPL data and methods",
        "page_description": (
            "Learn how CricBow sources IPL ball-by-ball data, defines statistics, "
            "and updates player, team, and record pages."
        ),
    },
}

# Current franchises with a team desk (also used for sitemap + slug maps).
IPL_FRANCHISE_TEAMS = (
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
)

# Player CSV stores short codes; map to franchise desk names.
IPL_TEAM_ALIASES = {
    "CSK": "Chennai Super Kings",
    "MI": "Mumbai Indians",
    "RCB": "Royal Challengers Bangalore",
    "KKR": "Kolkata Knight Riders",
    "KK": "Kolkata Knight Riders",
    "SRH": "Sunrisers Hyderabad",
    "RR": "Rajasthan Royals",
    "DC": "Delhi Capitals",
    "DD": "Delhi Capitals",
    "DD/DC": "Delhi Capitals",
    "PBKS": "Punjab Kings",
    "KXIP": "Punjab Kings",
    "GT": "Gujarat Titans",
    "LSG": "Lucknow Super Giants",
}

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify_name(name: str) -> str:
    """URL slug: 'V Kohli' → 'v-kohli', 'Chennai Super Kings' → 'chennai-super-kings'."""
    raw = (name or "").strip().lower()
    slug = _SLUG_RE.sub("-", raw).strip("-")
    return slug or "unknown"


def _unique_slug_maps(names):
    """Build name→slug and slug→name maps, disambiguating collisions with -2, -3, …"""
    forward = {}
    reverse = {}
    for name in names:
        base = slugify_name(name)
        slug = base
        n = 2
        while slug in reverse and reverse[slug] != name:
            slug = f"{base}-{n}"
            n += 1
        forward[name] = slug
        reverse[slug] = name
    return forward, reverse

# Warm hot datasets once at startup (with gunicorn --preload this is shared COW RAM).
# Missing files: warn clearly; do not crash the process on import.
ensure_graph_dir()
_MISSING_DATA = missing_required_files()
if _MISSING_DATA:
    print_data_status()
    log.error("Missing required data files: %s", ", ".join(_MISSING_DATA))
else:
    try:
        warm_caches()
        log.info("Data caches warmed")
    except OSError as exc:
        log.warning("Could not warm data cache: %s", exc)


@app.route("/health")
def health():
    """Liveness/readiness for deploys and uptime checks."""
    missing = missing_required_files()
    payload = {
        "status": "ok" if not missing else "degraded",
        "missing_data": missing,
    }
    return jsonify(payload), (200 if not missing else 503)


@app.errorhandler(404)
def not_found(error):
    return (
        render_template(
            "error.html",
            error_code=404,
            error_title="Page not found",
            error_message="That route isn’t on the CricBow desk. Try Players, Teams, or Records.",
            page_title="Page not found",
            page_description="The requested CricBow page could not be found.",
            noindex=True,
        ),
        404,
    )


@app.errorhandler(500)
def server_error(error):
    log.exception("Unhandled server error")
    return (
        render_template(
            "error.html",
            error_code=500,
            error_title="Something broke",
            error_message="We hit an unexpected error. Refresh, or try another page.",
            page_title="Server error",
            page_description="CricBow encountered an unexpected error.",
            noindex=True,
        ),
        500,
    )


@app.errorhandler(FileNotFoundError)
def missing_data_error(error):
    log.error("Missing data file: %s", error)
    return (
        render_template(
            "error.html",
            error_code=503,
            error_title="Data not ready",
            error_message=(
                "A required dataset is missing. Run python data_cache.py, "
                "then follow README.md (Data setup)."
            ),
            page_title="Data not ready",
            page_description="CricBow is missing required data files.",
            noindex=True,
        ),
        503,
    )


@lru_cache(maxsize=256)
def _batsmen_html(player_name):
    return batsmen_statistics_to_html(player_name)


@lru_cache(maxsize=256)
def _bowler_html(player_name):
    return bowler_statistics_to_html(player_name)


@app.context_processor
def inject_site_seo():
    endpoint = request.endpoint or "home"
    # Profile routes inherit desk-level defaults; views override title/description.
    meta_key = {
        "player_profile": "player",
        "team_profile": "team",
        "articles": "blog",
        "blog_article": "blog",
    }.get(endpoint, endpoint)
    meta = SEO_PAGES.get(meta_key, SEO_PAGES["home"])
    root = request.url_root.rstrip("/")
    og_image = f"{root}{url_for('static', filename='team_logo/cricbowlogo3.jpeg')}"
    return {
        "site_name": SITE_NAME,
        "site_tagline": SITE_TAGLINE,
        "page_title": meta["page_title"],
        "page_description": meta["page_description"],
        "page_keywords": DEFAULT_KEYWORDS,
        "page_robots": "index,follow",
        "noindex": False,
        "canonical_url": request.base_url,
        "og_type": "website",
        "og_image": og_image,
        "player_url": player_url,
        "team_url": team_url,
        "article_url": article_url,
        "breadcrumbs": None,
        "breadcrumb_data": None,
        "structured_data": {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": SITE_NAME,
            "url": root,
            "description": SITE_TAGLINE,
            "potentialAction": {
                "@type": "SearchAction",
                "target": f"{root}/player?name={{search_term_string}}",
                "query-input": "required name=search_term_string",
            },
        },
    }


@lru_cache(maxsize=1)
def _home_stats():
    """Archive size for the home page counters - computed once per process."""
    try:
        matches = len(get_all_match_info())
        balls = len(get_all_matches())
        seasons = int(get_all_matches()["season"].astype(str).nunique())
        players = int(get_all_players()["player"].dropna().nunique())
    except Exception:  # never let a counter break the landing page
        log.exception("home stats unavailable")
        return []
    return [
        {"label": "Matches", "value": matches},
        {"label": "Deliveries", "value": balls},
        {"label": "Seasons", "value": seasons},
        {"label": "Players", "value": players},
    ]


def _home_franchises():
    return [
        {
            "name": name,
            "url": team_url(name),
            "logo": f"team_logo/{name}.jpeg",
        }
        for name in IPL_FRANCHISE_TEAMS
        if os.path.isfile(os.path.join(app.static_folder, "team_logo", f"{name}.jpeg"))
    ]


def _home_records():
    """(top record holders, total leaderboard count) for the home page."""
    try:
        ctx = _records_template_context()
        return list(ctx["stage"])[:4], ctx["total_boards"]
    except Exception:
        log.exception("home records unavailable")
        return [], 0


@app.route('/')
def home():
    asset_v = int(max(
        os.path.getmtime(os.path.join(app.static_folder, name))
        for name in ('home.css', 'home.js')
    ))
    highlights, total_boards = _home_records()
    return render_template(
        'home.html',
        stats=_home_stats(),
        highlights=highlights,
        total_boards=total_boards,
        franchises=_home_franchises(),
        asset_v=asset_v,
    )


@app.route("/data-methods")
def data_methods():
    deliveries = get_all_matches()
    match_info = get_all_match_info()
    seasons = sorted(
        {str(match.get("season")) for match in match_info.values() if match.get("season")},
        key=int,
    )
    dates = [str(value) for value in deliveries["start_date"].dropna() if str(value)]
    latest_match_date = max(dates) if dates else "Unavailable"
    canonical = url_for("data_methods", _external=True)
    description = SEO_PAGES["data_methods"]["page_description"]
    crumbs, crumb_ld = make_breadcrumbs(
        ("Home", url_for("home", _external=True)),
        ("Data & methods", canonical),
    )
    return render_template(
        "data_methods.html",
        first_season=seasons[0] if seasons else "Unavailable",
        last_season=seasons[-1] if seasons else "Unavailable",
        season_count=len(seasons),
        match_count=len(match_info),
        delivery_count=len(deliveries),
        latest_match_date=latest_match_date,
        page_title=SEO_PAGES["data_methods"]["page_title"],
        page_description=description,
        canonical_url=canonical,
        breadcrumbs=crumbs,
        breadcrumb_data=crumb_ld,
        structured_data={
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": "IPL data and methods",
            "description": description,
            "url": canonical,
            "about": {
                "@type": "Dataset",
                "name": "CricBow IPL ball-by-ball archive",
                "isBasedOn": "Cricsheet IPL JSON",
            },
        },
    )


@app.route('/robots.txt')
def robots_txt():
    root = request.url_root.rstrip("/")
    body = "\n".join([
        "User-agent: *",
        "Allow: /",
        f"Sitemap: {root}/sitemap.xml",
        "",
    ])
    return Response(body, mimetype="text/plain")


@app.route('/sitemap.xml')
def sitemap_xml():
    root = request.url_root.rstrip("/")
    locs = [
        f"{root}/",
        f"{root}/player",
        f"{root}/ipl",
        f"{root}/fantasy",
        f"{root}/records",
        f"{root}/blog",
        f"{root}/data-methods",
    ]
    for slug in _player_slug_maps()[0].values():
        locs.append(f"{root}/player/{quote(slug, safe='-')}")
    for slug in _team_slug_maps()[0].values():
        locs.append(f"{root}/team/{quote(slug, safe='-')}")
    try:
        for article in load_articles_from_directory():
            locs.append(f"{root}/blog/{quote(article['slug'], safe='-')}")
    except OSError:
        log.warning("Sitemap: could not load articles directory")

    urls = "\n".join(
        f"  <url><loc>{loc}</loc><changefreq>weekly</changefreq></url>"
        for loc in locs
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}\n"
        "</urlset>\n"
    )
    return Response(xml, mimetype="application/xml")

player_data = get_all_players()
@app.route('/get_suggestions', methods=['GET'])
def get_suggestions():
    input_text = (request.args.get('input_text', '') or '').strip().lower()
    names = player_data['player'].dropna().astype(str)
    if input_text:
        matched_players = [name for name in names if input_text in name.lower()][:20]
    else:
        matched_players = []
    return jsonify({'suggestions': matched_players})

@lru_cache(maxsize=1)
def _player_name_list():
    return get_all_players()["player"].dropna().astype(str).tolist()


@lru_cache(maxsize=1)
def _player_slug_maps():
    return _unique_slug_maps(_player_name_list())


@lru_cache(maxsize=1)
def _team_slug_maps():
    return _unique_slug_maps(list(IPL_FRANCHISE_TEAMS))


def player_slug(name: str) -> str:
    forward, _ = _player_slug_maps()
    return forward.get(name, slugify_name(name))


def team_slug(name: str) -> str:
    forward, _ = _team_slug_maps()
    return forward.get(name, slugify_name(name))


def player_url(name: str, external: bool = False) -> str:
    return url_for("player_profile", slug=player_slug(name), _external=external)


def team_url(name: str, external: bool = False) -> str:
    return url_for("team_profile", slug=team_slug(name), _external=external)


def article_url(article_or_slug, external: bool = False) -> str:
    slug = (
        article_or_slug["slug"]
        if isinstance(article_or_slug, dict)
        else article_or_slug
    )
    return url_for("blog_article", slug=slug, _external=external)


@lru_cache(maxsize=256)
def _related_teammates(player_name: str, team_code: str, limit: int = 6):
    """Other players with the same ipl_team code in all_players.csv."""
    team_code = (team_code or "").strip()
    if not team_code or team_code == "—":
        return ()
    players = get_all_players()
    if "ipl_team" not in players.columns:
        return ()
    codes = players["ipl_team"].astype(str).str.strip()
    same = players.loc[codes == team_code, "player"].dropna().astype(str).tolist()
    return tuple(n for n in same if n != player_name)[:limit]


def resolve_franchise_team(raw: str):
    """Map player CSV team codes (RCB, CSK, …) to franchise desk names."""
    s = (raw or "").strip()
    if not s or s == "—":
        return None
    if s in IPL_FRANCHISE_TEAMS:
        return s
    return IPL_TEAM_ALIASES.get(s) or IPL_TEAM_ALIASES.get(s.upper())


def _related_articles(article, limit: int = 3):
    return tuple(
        a for a in load_articles_from_directory() if a["id"] != article["id"]
    )[:limit]


def make_breadcrumbs(*crumbs):
    """Build UI crumbs + BreadcrumbList JSON-LD.

    Each crumb is (name, url). Pass url=None for the current page (uses request.url).
    """
    items = []
    schema_items = []
    for i, (name, url) in enumerate(crumbs, start=1):
        href = url if url is not None else request.url
        items.append({"name": name, "url": url})
        entry = {
            "@type": "ListItem",
            "position": i,
            "name": name,
            "item": href,
        }
        schema_items.append(entry)
    return items, {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": schema_items,
    }


def resolve_team_name(query: str):
    """Exact (case-insensitive) match against franchise desk teams."""
    q = (query or "").strip()
    if not q:
        return None
    for name in IPL_FRANCHISE_TEAMS:
        if name.lower() == q.lower():
            return name
    return None


def resolve_player_name(query: str):
    """Map typed search text to a real player name.

    Returns (resolved_name, candidates). candidates is non-empty when the query
    is ambiguous / unmatched and we should not invent a fake player page.
    """
    q = (query or "").strip()
    if not q:
        return None, []

    names = _player_name_list()
    exact = [n for n in names if n.lower() == q.lower()]
    if exact:
        return exact[0], []

    starts = [n for n in names if n.lower().startswith(q.lower())]
    if len(starts) == 1:
        return starts[0], []
    if len(starts) > 1:
        return None, starts[:12]

    contains = [n for n in names if q.lower() in n.lower()]
    if len(contains) == 1:
        return contains[0], []
    if len(contains) > 1:
        return None, contains[:12]

    return None, []


# Story tiers: featured → primary → spotlight → more (collapse)
# Arc: form → tempo/grounds → opposition → outs → phase hitting → recent form
PLAYER_CHART_SPECS = [
    {
        "key": "runs_season",
        "pattern": "runs_per_season_bar_plot_{}.png",
        "caption": "Runs by season",
        "insight": "Hover a season for exact runs.",
        "tier": "featured",
        "interactive": True,
        "fn": png_runs_scored_per_season,
    },
    {
        "key": "sr_curve",
        "pattern": "plot_runs_and_strike_rate_curve_{}.png",
        "caption": "Tempo by over",
        "insight": "Runs piled up and strike rate by over — powerplay vs death.",
        "tier": "primary",
        "fn": plot_runs_and_strike_rate_curve,
    },
    {
        "key": "stadium",
        "pattern": "stadium_average_chart_{}.png",
        "caption": "Average by stadium",
        "insight": "Top grounds by innings average (min. matches).",
        "tier": "primary",
        "fn": plot_average_runs_by_stadium,
    },
    {
        "key": "opposition",
        "pattern": "opposition_average_chart_{}.png",
        "caption": "Average vs opposition",
        "insight": "Which attacks they feast on — and which keep them quiet.",
        "tier": "spotlight",
        "fn": plot_average_runs_against_teams,
    },
    {
        "key": "dismissal_types",
        "pattern": "dismissal_types_bar_chart_{}.png",
        "caption": "How they get out",
        "insight": "Share of each dismissal type across their IPL career.",
        "tier": "more",
        "fn": plot_dismissal_types_bar,
    },
    {
        "key": "vs_bowlers",
        "pattern": "bowler_bar_plots_{}.png",
        "caption": "Bowlers who dismiss them",
        "insight": "Career dismissals against bowlers faced often enough to matter.",
        "tier": "more",
        "fn": generate_player_bowler_plots,
    },
    {
        "key": "over_periods",
        "pattern": "plot_metrics_balls_per_bar_chart_{}.png",
        "caption": "Boundary rate by phase",
        "insight": "Balls between fours and sixes in powerplay, middle, and death.",
        "tier": "more",
        "fn": plot_metrics_balls_per_bar_chart,
    },
    {
        "key": "boundaries",
        "pattern": "boundaries_for_player_{}.png",
        "caption": "Boundaries by over",
        "insight": "Where the fours and sixes actually land across the innings.",
        "tier": "more",
        "fn": plot_boundaries_for_player,
    },
    {
        "key": "balls_dismissals",
        "pattern": "plot_balls_and_dismissals_{}.png",
        "caption": "Risk by over",
        "insight": "Balls faced vs wickets lost — where the innings usually ends.",
        "tier": "more",
        "fn": plot_dismissals_and_balls_faced_dual_axis,
    },
    {
        "key": "runs_bar",
        "pattern": "runs_bar_plot_{}.png",
        "caption": "Recent innings",
        "insight": "Last 40 innings with a running average overlaid.",
        "tier": "more",
        "fn": html_runs_balls_per_match,
    },
    {
        "key": "innings_warm",
        "pattern": "runs_warm_{}.png",
        "caption": "Typical innings shape",
        "insight": "Average scoring path: runs vs balls faced in 1st vs 2nd innings.",
        "tier": "more",
        "fn": plot_runs_warm,
    },
]

_CHART_BY_KEY = {spec["key"]: spec for spec in PLAYER_CHART_SPECS}


def _player_chart_slots(player_name: str):
    slots = []
    featured_insight = season_runs_insight(player_name)
    for spec in PLAYER_CHART_SPECS:
        filename = spec["pattern"].format(player_name)
        interactive = bool(spec.get("interactive"))
        png_ready = plot_exists(filename)
        insight = spec["insight"]
        if spec["key"] == "runs_season" and featured_insight:
            insight = featured_insight
        slots.append({
            "key": spec["key"],
            "file": filename,
            "caption": spec["caption"],
            "insight": insight,
            "tier": spec["tier"],
            "interactive": interactive,
            "png_ready": png_ready,
            # Interactive featured charts mount without a prebuilt PNG.
            "ready": interactive or png_ready,
        })
    return {
        "featured": next((c for c in slots if c["tier"] == "featured"), None),
        "primary": [c for c in slots if c["tier"] == "primary"],
        "spotlight": next((c for c in slots if c["tier"] == "spotlight"), None),
        "more": [c for c in slots if c["tier"] == "more"],
        "all": slots,
    }


@lru_cache(maxsize=256)
def _cached_plotly_season(player_name: str):
    return plotly_runs_by_season_figure(player_name)


@lru_cache(maxsize=256)
def _cached_season_insight(player_name: str):
    return season_runs_insight(player_name)


def _empty_player_charts():
    return {"featured": None, "primary": [], "spotlight": None, "more": [], "all": []}


def _render_player_hub():
    crumbs, crumb_ld = make_breadcrumbs(
        ("Home", url_for("home", _external=True)),
        ("Players", url_for("player", _external=True)),
    )
    return render_template(
        "player.html",
        player_name="",
        unresolved=True,
        is_hub=True,
        popular_players=("V Kohli", "RG Sharma", "JJ Bumrah", "MS Dhoni", "S Dhawan", "YS Chahal"),
        candidates=[],
        html_table="",
        html_table1="",
        country="—",
        ipl_team="—",
        batting_style="—",
        age="—",
        debut="—",
        charts=_empty_player_charts(),
        photo_exists=False,
        page_title=SEO_PAGES["player"]["page_title"],
        page_description=SEO_PAGES["player"]["page_description"],
        canonical_url=url_for("player", _external=True),
        breadcrumbs=crumbs,
        breadcrumb_data=crumb_ld,
    )


def _render_player_unresolved(raw_name: str, candidates):
    return render_template(
        "player.html",
        player_name=raw_name.strip(),
        unresolved=True,
        is_hub=False,
        candidates=candidates,
        html_table="",
        html_table1="",
        country="—",
        ipl_team="—",
        batting_style="—",
        age="—",
        debut="—",
        charts=_empty_player_charts(),
        photo_exists=False,
        page_title="Find a player",
        page_description="Search IPL player profiles on CricBow.",
        noindex=True,
        canonical_url=url_for("player", _external=True),
    )


def _career_total_values(table_html):
    table = BeautifulSoup(table_html, "html.parser").find("table")
    if table is None:
        return {}

    headers = [cell.get_text(" ", strip=True) for cell in table.select("thead th")]
    for row in table.select("tbody tr"):
        cells = row.find_all(["th", "td"], recursive=False)
        if cells and cells[0].get_text(" ", strip=True).lower() == "total":
            return {
                header: cell.get_text(" ", strip=True)
                for header, cell in zip(headers[1:], cells[1:])
                if header
            }
    return {}


def _render_player_profile(player_name: str):
    html_table = _batsmen_html(player_name)
    html_table1 = _bowler_html(player_name)
    batting_totals = _career_total_values(html_table)
    bowling_totals = _career_total_values(html_table1)

    try:
        batting_runs = int(float(batting_totals.get("Runs", 0)))
        bowling_wickets = int(float(bowling_totals.get("Wkts", 0)))
    except (TypeError, ValueError):
        batting_runs = bowling_wickets = 0

    if batting_runs >= bowling_wickets:
        profile_stats_label = "Batting career"
        profile_stats = [
            {"label": "Runs", "value": f"{batting_runs:,}", "discipline": "bat"},
            {"label": "Average", "value": batting_totals.get("Avg", "0"), "discipline": "bat"},
            {"label": "Strike rate", "value": batting_totals.get("SR", "0"), "discipline": "bat"},
            {"label": "100s", "value": batting_totals.get("100+", "0"), "discipline": "bat"},
        ]
    else:
        profile_stats_label = "Bowling career"
        profile_stats = [
            {"label": "Wickets", "value": str(bowling_wickets), "discipline": "bowl"},
            {"label": "Economy", "value": bowling_totals.get("Econ", "0"), "discipline": "bowl"},
            {"label": "Average", "value": bowling_totals.get("Avg", "0"), "discipline": "bowl"},
            {"label": "5-wicket hauls", "value": bowling_totals.get("5W", "0"), "discipline": "bowl"},
        ]

    players = get_all_players()
    player_info = players[players["player"] == player_name]
    if player_info.empty:
        country = ipl_team = batting_style = age = debut = "—"
    else:
        row = player_info.iloc[0]
        country = row.get("country", "—")
        ipl_team = row.get("ipl_team", "—")
        batting_style = row.get("batting_style", "—")
        age = row.get("age", "—")
        debut = row.get("debut", "—")

    charts = _player_chart_slots(player_name)
    photo_slug = player_name.lower().replace(" ", "_")
    photo_exists = os.path.isfile(
        os.path.join("static", "player_images", f"{photo_slug}.jpeg")
    )
    canonical = player_url(player_name, external=True)
    crumbs, crumb_ld = make_breadcrumbs(
        ("Home", url_for("home", _external=True)),
        ("Players", url_for("player", _external=True)),
        (player_name, canonical),
    )
    related = list(_related_teammates(player_name, str(ipl_team)))
    franchise_team = resolve_franchise_team(str(ipl_team))

    return render_template(
        "player.html",
        player_name=player_name,
        unresolved=False,
        is_hub=False,
        candidates=[],
        html_table=html_table,
        html_table1=html_table1,
        country=country,
        ipl_team=ipl_team,
        franchise_team=franchise_team,
        batting_style=batting_style,
        age=age,
        debut=debut,
        charts=charts,
        photo_exists=photo_exists,
        profile_stats_label=profile_stats_label,
        profile_stats=profile_stats,
        related_teammates=related,
        page_title=f"{player_name} IPL statistics",
        page_description=(
            f"IPL batting and bowling breakdown for {player_name}: career form, "
            f"venues, opposition matchups, and season charts on CricBow."
        ),
        canonical_url=canonical,
        breadcrumbs=crumbs,
        breadcrumb_data=crumb_ld,
        structured_data={
            "@context": "https://schema.org",
            "@type": "Person",
            "name": player_name,
            "description": f"IPL statistics for {player_name}",
            "url": canonical,
        },
    )


@app.route("/player", methods=["GET", "POST"])
def player():
    """Player desk hub + legacy ?name= redirects to /player/<slug>."""
    raw_name = (request.args.get("name") or "").strip()
    if not raw_name:
        return _render_player_hub()

    player_name, candidates = resolve_player_name(raw_name)
    if player_name is None:
        return _render_player_unresolved(raw_name, candidates)

    return redirect(player_url(player_name), code=301)


@app.route('/player/chart')
def player_chart():
    """Generate one player chart on demand (disk-cached)."""
    raw_name = request.args.get('name', '')
    key = request.args.get('key', '')
    player_name, candidates = resolve_player_name(raw_name)
    if player_name is None or candidates:
        return jsonify({"ok": False, "ready": False, "error": "unknown_player"}), 404

    spec = _CHART_BY_KEY.get(key)
    if not spec:
        return jsonify({"ok": False, "ready": False, "error": "unknown_chart"}), 404

    filename = spec["pattern"].format(player_name)
    if not plot_exists(filename):
        if not GENERATE_CHARTS_ON_REQUEST:
            return jsonify({"ok": False, "ready": False, "error": "not_cached"}), 404
        try:
            spec["fn"](player_name)
        except Exception:
            log.exception("Chart generation failed (%s / %s)", key, player_name)
            return jsonify({"ok": False, "ready": False, "error": "generate_failed"}), 500

    ready = plot_exists(filename)
    return jsonify({
        "ok": True,
        "ready": ready,
        "key": key,
        "url": url_for('static', filename=f'graph_images/{filename}') if ready else None,
    })


@app.route('/player/chart-data')
def player_chart_data():
    """JSON Plotly figure for interactive charts (featured season, etc.)."""
    raw_name = request.args.get('name', '')
    key = request.args.get('key', '')
    player_name, candidates = resolve_player_name(raw_name)
    if player_name is None or candidates:
        return jsonify({"ok": False, "error": "unknown_player"}), 404

    if key != "runs_season":
        return jsonify({"ok": False, "error": "unknown_chart"}), 404

    figure = _cached_plotly_season(player_name)
    if not figure:
        return jsonify({"ok": False, "error": "no_data"}), 404

    return jsonify({
        "ok": True,
        "key": key,
        "figure": figure,
        "insight": _cached_season_insight(player_name),
    })


@app.route("/player/<slug>")
def player_profile(slug):
    """Canonical player profile at /player/<slug> (e.g. /player/v-kohli)."""
    _, reverse = _player_slug_maps()
    player_name = reverse.get(slug)
    if not player_name:
        abort(404)

    canonical_slug = player_slug(player_name)
    if slug != canonical_slug:
        return redirect(url_for("player_profile", slug=canonical_slug), code=301)

    return _render_player_profile(player_name)


@app.after_request
def add_static_cache_headers(response):
    """Long-cache graph PNGs; keep CSS/JS short-lived so redesigns aren't stuck."""
    path = request.path or ""
    if path.startswith("/static/graph_images") or path.startswith("/static/graph_images_team"):
        response.headers["Cache-Control"] = "public, max-age=604800, immutable"
    elif path.endswith((".css", ".js")) and path.startswith("/static/"):
        response.headers["Cache-Control"] = "public, max-age=120, must-revalidate"
    elif path.startswith("/static/") and response.status_code == 200:
        response.headers.setdefault("Cache-Control", "public, max-age=86400")
    return response


# Team chart story: featured totals → phase scoring/wickets → consistency
TEAM_CHART_SPECS = [
    {
        "key": "innings_totals",
        "pattern": "ave_runs_per_season_{}.png",
        "caption": "Season totals: bat first vs chase",
        "insight": "How this side scores when setting versus chasing, year by year.",
        "tier": "featured",
        "fn": generate_average_total_runs_per_inning,
    },
    {
        "key": "phase_runs",
        "pattern": "avg_runs_per_period_{}.png",
        "caption": "Runs by phase",
        "insight": "Powerplay, middle, and death run contribution across seasons.",
        "tier": "primary",
        "fn": generate_average_scores_curves,
    },
    {
        "key": "phase_wickets",
        "pattern": "avg_runs_dismissals_per_period_{}.png",
        "caption": "Wickets by phase",
        "insight": "Where this batting group typically loses wickets.",
        "tier": "primary",
        "fn": generate_dismissals_per_period,
    },
    {
        "key": "consistency",
        "pattern": "boxplot_per_season_{}.png",
        "caption": "How consistent are totals",
        "insight": "Spread of innings scores each season — tight box means predictable, tall means boom-or-bust.",
        "tier": "more",
        "fn": generate_boxplot_per_season,
    },
]


def _team_chart_slots(team_name: str):
    slots = []
    for spec in TEAM_CHART_SPECS:
        filename = spec["pattern"].format(team_name)
        ready = artifact_exists(f"static/graph_images_team/{filename}")
        slots.append({
            "key": spec["key"],
            "file": filename,
            "caption": spec["caption"],
            "insight": spec["insight"],
            "tier": spec["tier"],
            "ready": ready,
        })
    return {
        "featured": next((c for c in slots if c["tier"] == "featured"), None),
        "primary": [c for c in slots if c["tier"] == "primary"],
        "more": [c for c in slots if c["tier"] == "more"],
        "all": slots,
    }


@lru_cache(maxsize=32)
def _cached_team_page(team_name: str):
    season_leaders = generate_top_players_table(team_name)
    # Heavy matplotlib work is opt-in — prebuild with scripts/rebuild_charts.py for deploys.
    if GENERATE_CHARTS_ON_REQUEST:
        for spec in TEAM_CHART_SPECS:
            try:
                spec["fn"](team_name)
            except Exception:
                log.exception("Team chart generation failed (%s / %s)", spec["key"], team_name)
    most_matches = get_top_players_for_team(team_name)
    longest_stints = get_players_df_with_most_seasons_for_team(team_name)
    return season_leaders, most_matches, longest_stints


@app.route("/team")
def team():
    """Legacy ?team_name= redirects to /team/<slug>; bare /team → default franchise."""
    raw = (request.args.get("team_name") or "").strip()
    if raw:
        resolved = resolve_team_name(raw)
        if resolved is None:
            abort(404)
        return redirect(team_url(resolved), code=301)
    return redirect(team_url("Chennai Super Kings"), code=302)


@app.route("/team/<slug>")
def team_profile(slug):
    _, reverse = _team_slug_maps()
    team_name = reverse.get(slug)
    if not team_name:
        abort(404)

    canonical_slug = team_slug(team_name)
    if slug != canonical_slug:
        return redirect(url_for("team_profile", slug=canonical_slug), code=301)

    season_leaders, most_matches, longest_stints = _cached_team_page(team_name)
    peak_batting = max(season_leaders, key=lambda row: row["runs"], default=None)
    peak_bowling = max(season_leaders, key=lambda row: row["wickets"], default=None)
    team_peaks = None
    if peak_batting and peak_bowling:
        team_peaks = {"batting": peak_batting, "bowling": peak_bowling}
    canonical = team_url(team_name, external=True)
    crumbs, crumb_ld = make_breadcrumbs(
        ("Home", url_for("home", _external=True)),
        ("Teams", url_for("team", _external=True)),
        (team_name, canonical),
    )
    return render_template(
        "team.html",
        season_leaders=season_leaders,
        team_peaks=team_peaks,
        team_name=team_name,
        most_matches=most_matches,
        longest_stints=longest_stints,
        charts=_team_chart_slots(team_name),
        page_title=f"{team_name} IPL analytics",
        page_description=(
            f"Season scoring patterns, top batsmen and bowlers, and franchise trends "
            f"for {team_name} on CricBow."
        ),
        canonical_url=canonical,
        breadcrumbs=crumbs,
        breadcrumb_data=crumb_ld,
        structured_data={
            "@context": "https://schema.org",
            "@type": "SportsTeam",
            "name": team_name,
            "sport": "Cricket",
            "url": canonical,
        },
    )






def _split_html_table(table_html: str, visible_rows: int = 8, *, include_more: bool = True):
    soup = BeautifulSoup(table_html, "html.parser")
    table = soup.find("table")
    if table is None:
        return {"initial": table_html, "more": "", "remaining": 0}

    tbody = table.find("tbody")
    if tbody is None:
        return {"initial": str(table), "more": "", "remaining": 0}

    rows = tbody.find_all("tr", recursive=False)
    if len(rows) <= visible_rows:
        return {"initial": str(table), "more": "", "remaining": 0}

    more_html = ""
    if include_more:
        more_table = deepcopy(table)
        more_rows = more_table.select("tbody > tr")
        for row in more_rows[:visible_rows]:
            row.decompose()
        more_html = str(more_table)

    for row in rows[visible_rows:]:
        row.extract()

    return {
        "initial": str(table),
        "more": more_html,
        "remaining": len(rows) - visible_rows,
    }


@app.route("/ipl/table/<table_key>")
def ipl_table_rows(table_key):
    table_loaders = {
        "most-matches": get_top_players,
        "most-franchises": get_players_df_with_most_teams,
    }
    loader = table_loaders.get(table_key)
    if loader is None:
        abort(404)

    table = _split_html_table(loader())
    return Response(table["more"], mimetype="text/html")


@app.route('/ipl')
def ipl():
    most_matches = _split_html_table(get_top_players(), include_more=False)
    most_teams = _split_html_table(get_players_df_with_most_teams(), include_more=False)
    return render_template(
        'ipl.html',
        most_matches=most_matches,
        most_teams=most_teams,
        page_title="IPL league insights",
        page_description=(
            "IPL champions, Orange and Purple Cap history, longevity marks, "
            "season finishes, and stadiums on CricBow."
        ),
    )


@app.route("/ipl/squad-churn.png")
def ipl_squad_churn_chart():
    chart_path = (
        Path(app.root_path)
        / "static"
        / "graph_images"
        / "total_unique_players_for_team_by_season.png"
    )
    if not chart_path.is_file():
        if not GENERATE_CHARTS_ON_REQUEST:
            abort(404)
        try:
            generate_squad_churn_chart(chart_path)
        except Exception:
            log.exception("Squad churn chart generation failed")
            abort(500)
    return send_file(chart_path, mimetype="image/png", max_age=86400)


def _name_arg(key: str, default: str) -> str:
    value = (request.values.get(key) or "").strip()[:60]
    return value or default


def _fantasy_matchups(ctx, a, b):
    default_bat, default_bowl = fantasy_view.default_matchup(ctx, a, b)
    vs_team = fantasy_view.resolve_team(request.values.get("vteam")) or b
    return {
        "duel": fantasy_view.batter_vs_bowler(_name_arg("bat", default_bat), _name_arg("bowl", default_bowl)),
        "vsteam": fantasy_view.batter_vs_team(_name_arg("vbat", default_bat), vs_team),
    }


def _fantasy_fixture():
    args = request.values
    return fantasy_view.resolve_fixture(
        args.get("a") or args.get("team1"),
        args.get("b") or args.get("team2"),
        args.get("v"),
    )


@app.route('/fantasy', methods=['GET', 'POST'])
def fantasy():
    a, b, venue_key, venue_auto = _fantasy_fixture()
    ctx = fantasy_view.fixture_context(a, b, venue_key)
    batters, bowlers = fantasy_view.player_lists()
    asset_v = int(max(
        os.path.getmtime(os.path.join(app.static_folder, name))
        for name in ('fantasy.css', 'fantasy.js')
    ))
    return render_template(
        'fantasy.html',
        a=fantasy_view.team_view(a),
        b=fantasy_view.team_view(b),
        teams=fantasy_view.teams_view(),
        venues=fantasy_view.venues_view(),
        venue_key=venue_key,
        venue_auto=venue_auto,
        all_batters=batters,
        all_bowlers=bowlers,
        points_note=fantasy_view.FORM_POINTS_NOTE,
        asset_v=asset_v,
        **ctx,
        **_fantasy_matchups(ctx, a, b),
    )


@app.route('/fantasy/matchup')
def fantasy_matchup():
    """HTML fragment for the matchup lab (fetched by fantasy.js)."""
    a, b, venue_key, _ = _fantasy_fixture()
    ctx = fantasy_view.fixture_context(a, b, venue_key)
    kind = "team" if request.args.get("kind") == "team" else "duel"
    return render_template(
        'partials/fantasy_matchup.html',
        kind=kind,
        a=fantasy_view.team_view(a),
        b=fantasy_view.team_view(b),
        **_fantasy_matchups(ctx, a, b),
    )





@lru_cache(maxsize=1)
def _records_template_context():
    """Ranked record boards - static until process restart."""
    # Path-style hrefs (no url_for per row) — first paint was spending ~2s on URL building.
    forward, _ = _player_slug_maps()

    def _href(name: str) -> str:
        return f"/player/{forward.get(name, slugify_name(name))}"

    return build_records_context(_href)


@app.route('/records')
def records():
    ctx = dict(_records_template_context())
    ctx['asset_v'] = int(max(
        os.path.getmtime(os.path.join(app.static_folder, name))
        for name in ('records.css', 'records.js')
    ))
    return render_template('records.html', **ctx)



def _extract_html_body(content: str) -> str:
    """Prefer <body> inner HTML so article fragments nest cleanly in layout."""
    soup = BeautifulSoup(content, "html.parser")
    body = soup.body
    if body is None:
        return content
    # Drop chrome rendered by the page template instead.
    for node in body.select("title, .article-summary"):
        node.decompose()
    return body.decode_contents().strip()


# Evergreen desk essays only (skip tournament/squad pieces that go stale).
_EVERGREEN_ARTICLE_FILES = frozenset(
    {
        "article1.html",  # Post-2007 World Cup shifts
        "article2.html",  # Women's cricket potential
        "article3.html",  # Fielding standards
        "article4.html",  # Bilaterals
        "article5.html",  # Future of Test cricket
    }
)


@lru_cache(maxsize=1)
def load_articles_from_directory(directory_path="templates/articles"):
    articles = []
    if not os.path.isdir(directory_path):
        return tuple(articles)
    used_slugs = set()
    for filename in sorted(os.listdir(directory_path)):
        if not filename.endswith(".html"):
            continue
        if filename not in _EVERGREEN_ARTICLE_FILES:
            continue
        with open(os.path.join(directory_path, filename), "r", encoding="utf-8") as file:
            content = file.read()
        soup = BeautifulSoup(content, "html.parser")
        title_element = soup.title
        summary = ""
        summary_div = soup.find("div", class_="article-summary")
        if summary_div:
            summary_paragraph = summary_div.find("p")
            if summary_paragraph:
                summary = summary_paragraph.get_text(strip=True)
        title = title_element.text.strip() if title_element else "Title Not Found"
        image = filename.split(".")[0] + ".jpeg"
        file_slug = filename.replace(".html", "")
        base = slugify_name(title) or file_slug
        slug = base
        n = 2
        while slug in used_slugs:
            slug = f"{base}-{n}"
            n += 1
        used_slugs.add(slug)
        articles.append(
            {
                "id": len(articles) + 1,
                "slug": slug,
                "file_slug": file_slug,
                "title": title,
                "content": _extract_html_body(content),
                "summary": summary,
                "image": image,
            }
        )
    return tuple(articles)


def _find_article(*, article_id=None, slug=None):
    for article in load_articles_from_directory():
        if article_id is not None and article["id"] == article_id:
            return article
        if slug is not None and (
            article["slug"] == slug or article.get("file_slug") == slug
        ):
            return article
    return None


def _render_blog_article(article):
    root = request.url_root.rstrip("/")
    canonical = article_url(article, external=True)
    image_path = f"article_images/{article['image']}"
    og_image = f"{root}{url_for('static', filename=image_path)}"
    crumbs, crumb_ld = make_breadcrumbs(
        ("Home", url_for("home", _external=True)),
        ("Blog", url_for("blog", _external=True)),
        (article["title"], canonical),
    )
    description = article.get("summary") or "CricBow cricket essay."
    return render_template(
        "article.html",
        article=article,
        related_articles=list(_related_articles(article)),
        page_title=article.get("title", "Essay"),
        page_description=description,
        canonical_url=canonical,
        og_type="article",
        og_image=og_image,
        breadcrumbs=crumbs,
        breadcrumb_data=crumb_ld,
        structured_data={
            "@context": "https://schema.org",
            "@type": "BlogPosting",
            "headline": article.get("title", "Essay"),
            "description": description,
            "image": og_image,
            "url": canonical,
            "mainEntityOfPage": canonical,
            "author": {"@type": "Organization", "name": SITE_NAME},
            "publisher": {
                "@type": "Organization",
                "name": SITE_NAME,
                "logo": {
                    "@type": "ImageObject",
                    "url": f"{root}{url_for('static', filename='team_logo/cricbowlogo3.jpeg')}",
                },
            },
        },
    )


@app.route("/articles/<int:article_id>")
def articles(article_id):
    """Legacy numeric essay URLs → permanent redirect to /blog/<slug>."""
    article = _find_article(article_id=article_id)
    if article:
        return redirect(article_url(article), code=301)
    return (
        render_template(
            "error.html",
            error_code=404,
            error_title="Essay not found",
            error_message="That essay isn’t on the desk anymore.",
            page_title="Essay not found",
            page_description="The requested essay could not be found.",
            noindex=True,
        ),
        404,
    )


@app.route("/blog/<slug>")
def blog_article(slug):
    article = _find_article(slug=slug)
    if not article:
        return (
            render_template(
                "error.html",
                error_code=404,
                error_title="Essay not found",
                error_message="That essay isn’t on the desk anymore.",
                page_title="Essay not found",
                page_description="The requested essay could not be found.",
                noindex=True,
            ),
            404,
        )
    # Alias (file slug) → canonical title slug
    if slug != article["slug"]:
        return redirect(article_url(article), code=301)
    return _render_blog_article(article)


@app.route("/blog")
def blog():
    posts = load_articles_from_directory()
    crumbs, crumb_ld = make_breadcrumbs(
        ("Home", url_for("home", _external=True)),
        ("Blog", url_for("blog", _external=True)),
    )
    return render_template(
        "news.html",
        posts=posts,
        page_title="Cricket blog & essays",
        page_description=(
            "Evergreen cricket essays from the CricBow desk — lasting ideas, not match-day noise."
        ),
        canonical_url=url_for("blog", _external=True),
        breadcrumbs=crumbs,
        breadcrumb_data=crumb_ld,
    )


@app.route('/news')
def news():
    """Old News URL — permanent redirect to the Blog desk."""
    return redirect(url_for('blog'), code=301)


@app.route('/news/<int:news_id>')
def news_article(news_id):
    """Timed briefs retired; send readers to the evergreen blog."""
    return redirect(url_for('blog'), code=301)


def _warm_page_caches():
    """Precompute first-paint work for /records and /fantasy so cold hits stay snappy."""
    if _MISSING_DATA:
        return
    try:
        _records_template_context()
        fantasy_view.warm()
        log.info("Page caches warmed (records + fantasy defaults)")
    except Exception:
        log.exception("Could not warm page caches")


_warm_page_caches()


if __name__ == '__main__':
    port = int(os.environ.get("PORT", "5000"))
    debug = app.config["DEBUG"]
    # Built-in server is for local use only. Prefer: gunicorn -b 0.0.0.0:5000 app:app
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=port, debug=debug)
