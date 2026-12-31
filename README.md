# OSRS Market Pipeline

An hourly data pipeline and market analysis of the Old School RuneScape Grand Exchange, a player-driven economy with 4,000+ tradeable items.

> **Status:** 🚧 In progress — data collection running, analysis in development.

## Questions this project answers

<!-- Write 2–3 questions in your own words. Examples to replace:
1. Which items give the best high-alchemy profit after rune costs?
2. Which items have the best flipping margins after the 2% GE tax, considering trade volume?
3. Does trading volume follow a daily pattern by player time zone?
-->

1.
2.
3.

## Architecture

<!-- Fill in as you build. Current state: -->

1. **Ingest:** Python script calls the [OSRS Wiki real-time prices API](https://oldschool.runescape.wiki/w/RuneScape:Real-time_Prices) (v2) for hourly averages (`/1h`) and the item list (`/mapping`).
2. **Schedule:** GitHub Actions, hourly, authenticating to AWS with OIDC (no long-lived keys). Each run checks the last 6 hours and fills any gaps.
3. **Storage:** Raw JSON in Amazon S3, named by the hour the prices cover. Hourly history backfilled from 2026-12-01.
4. **Model:** PostgreSQL in Docker (local only). Tables: `items`, `prices`, `item_categories`.
5. **Analyze:** SQL queries and views (see `analysis_plan.md`)
6. **Visualize:** _(planned)_ 3–4 charts

## Design decisions

- **Files are named by the API's timestamp, not the run time.** Re-running the same hour overwrites its file instead of creating duplicates, so the pipeline is idempotent.
- **Each run checks the last 6 hours and fills gaps.** Missed or delayed runs are recovered automatically.
- **Item list (`/mapping`) is fetched once per day,** since it only changes with game updates.
- **Null prices stay null.** A null means no trades on that side that hour, not a price of 0.

## Findings

_Coming once enough data is collected._

## How to run

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python src/fetch_prices.py
```

## How I used AI

Ingestion and infrastructure code was written with Claude Code under rules in [`CLAUDE.md`](CLAUDE.md); I made the design decisions and reviewed and tested every change. All SQL and analysis are my own.

## Data notes

- Prices come from the OSRS Wiki real-time API. Data before 30 September 2026 was sourced from RuneLite only; newer data comes from Jagex and covers all game clients.
- Data collection started on API v2 on 2026-12-18.
