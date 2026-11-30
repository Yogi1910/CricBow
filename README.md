# CricBow

IPL analytics web app (Flask): player/team profiles, fantasy edges, records, and an evergreen blog.

Pages: `/` home, `/player`, `/team`, `/fantasy`, `/records`, `/blog`.

## First-time data

Download the [Cricsheet IPL JSON zip](https://cricsheet.org/downloads/), extract `*.json` into `data/raw/ipl_json/`, then:

```bash
python scripts/rebuild_data.py
python scripts/rebuild_charts.py
```

## Quick start

```bash
python -m venv .venv
# Windows
.\.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
python data_cache.py          # verify data/processed/* files
python app.py                 # http://127.0.0.1:5000
```

Local debug (off by default):

```bash
# Windows PowerShell
$env:FLASK_DEBUG="1"; python app.py
```

Production-style process (Linux/macOS deploy):

```bash
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
gunicorn --bind 0.0.0.0:5000 --workers 2 --threads 4 --preload app:app
```

`Procfile` uses gunicorn with `--preload` (one data load, shared across workers). Required env:

| Variable | Notes |
|----------|--------|
| `SECRET_KEY` | Required in production (no default) |
| `PORT` | Set by the host |
| `CRICBOW_GENERATE_CHARTS` | Optional `1` to build missing PNGs on request (off by default — prebuild with `python scripts/rebuild_charts.py`) |

Health check: `GET /health` (returns `503` if `data/processed/*` is missing).

**Deploy checklist:** commit `data/processed/*` + `static/records_data/*`, set `SECRET_KEY`, prebuild charts for popular players/teams, point the platform health check at `/health`.

Python **3.13+** is supported with the current `requirements.txt`.

## Data layout

| Path | Role |
|------|------|
| `data/raw/ipl_json/` | Cricsheet raw match JSON (monthly download; gitignored if large) |
| `data/processed/` | App-facing derived files (ball-by-ball, match info, player CSVs) |
| `static/records_data/` | Precomputed records tables |

Source of truth is **Cricsheet `ipl_json` only** (YAML is not used).

## Monthly data update

1. Download the latest [Cricsheet IPL JSON zip](https://cricsheet.org/downloads/).
2. Extract all `*.json` match files into `data/raw/ipl_json/` (replace older files).
3. Rebuild derived datasets:

```bash
python scripts/rebuild_data.py
# equivalent: python -m etl.rebuild
# optional: python scripts/rebuild_data.py --league ipl --skip-records
```

4. Confirm files, then run / redeploy:

```bash
python data_cache.py
python scripts/rebuild_charts.py
python app.py
# or: gunicorn … app:app
```

Rebuild reads raw JSON and writes:

- `data/processed/all_matches.csv`
- `data/processed/all_match_info.json`
- `data/processed/all_match_info_from_yaml.csv` (outcomes / venues; name kept for app compat)
- `data/processed/all_players.csv`
- `data/processed/bowler_and_batsmen.csv`
- `data/processed/purple_orange_players.csv`
- refreshes `static/records_data/*.csv` (builders in `records.py`)

It prints match count and season range, and exits with an error if `data/raw/ipl_json/` is missing or empty. Team/venue aliases (e.g. RCB Bengaluru→Bangalore) are applied at build time.

## Project layout (short)

- `app.py` — Flask routes
- `data_cache.py` — cached loaders from `data/processed/`
- `etl/` — offline JSON → processed pipeline
- `scripts/rebuild_data.py` — one-command monthly rebuild
- `fantasy_view.py` — Match desk view-model (fixtures, form, rivalry, matchup lab)
- `records.py` — all-time leaderboard CSVs
- `ipl.py` — season/match views
- `data_preparation.py` / `team.py` — player and team stats
- `templates/` + `static/` — UI

Deploy on a Python host with the processed files already built (not Netlify-only / frontend-only).

## SEO (after deploy)

1. Confirm `https://<your-deployed-host>/robots.txt` and `https://<your-deployed-host>/sitemap.xml` load.
2. In [Google Search Console](https://search.google.com/search-console), add the property and submit the sitemap URL.
3. Spot-check Coverage for `/player/*`, `/team/*`, and `/blog/*` (canonical slug URLs).
4. Share evergreen essays from `/blog` — off-page links still matter more than meta tags alone.
