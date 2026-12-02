# Project Structure

## Application

- `app.py` creates the Flask app, defines routes, and assembles page data.
- `templates/` contains Jinja pages, shared partials, and macros.
- `static/` contains page styles/scripts, team and player images, generated charts, and record tables.
- `Procfile` defines the production Gunicorn command.

## Data and Analytics

- `data/raw/ipl_json/` holds the source Cricsheet IPL match JSON.
- `etl/` converts raw match files into app datasets and refreshes derived record tables.
- `data/processed/` contains generated delivery, match, player, and season datasets used at runtime.
- `data_cache.py` loads and caches the processed datasets.
- `data_preparation.py`, `ipl.py`, `team.py`, and `fantasy_view.py` compute page analytics and charts.
- `records.py` builds record CSVs; `records_view.py` assembles leaderboard view data.

## Maintenance

- `scripts/rebuild_data.py` rebuilds processed data and record tables from `data/raw/ipl_json/`.
- `scripts/rebuild_charts.py` rebuilds selected player/team charts and the IPL squad-churn heatmap.

Raw Cricsheet JSON is the source of truth. Processed CSV/JSON files, record tables, and chart images are derived outputs; rebuild them after updating the raw archive.