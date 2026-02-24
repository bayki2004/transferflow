# TransferFlow

An interactive visualisation of football transfer flows between countries, leagues, and clubs — built with Python, DuckDB, and Streamlit.

![Transfer Flow Map](https://img.shields.io/badge/built%20with-Streamlit-FF4B4B?logo=streamlit)
![Python](https://img.shields.io/badge/python-3.12-blue?logo=python)

## What it does

- Scrapes transfer data from Transfermarkt (2015–2024) across 13 leagues
- Stores every transfer in a local DuckDB database
- Renders transfer corridors as directional arrows on a dark world map
- Arrow thickness and colour scale with transfer volume or total fee
- Sidebar filters: flow type, season, transfer type, country, club, fee range

## Flow types

| Mode | What each arrow represents |
|---|---|
| Country → Country | All transfers between two nations |
| Country → League | Players from a country arriving in a specific league |
| Country → Club | Players from a country arriving at a specific club |
| Club → Country | Players leaving a club to a destination country |

## Stack

| Layer | Tool |
|---|---|
| Scraping | `requests` + `BeautifulSoup` |
| Storage | DuckDB |
| Data wrangling | pandas |
| Map | pydeck (deck.gl `LineLayer` + `PolygonLayer`) |
| App | Streamlit |
| Packaging | uv |

## Run locally

```bash
git clone https://github.com/bayki2004/transferflow.git
cd transferflow

# Install uv if you don't have it
curl -Lsf https://astral.sh/uv/install.sh | sh

# Install dependencies and run
uv run streamlit run app.py
```

The repo ships with `transfers.duckdb` (Premier League, 2015–2024) so the app works immediately without scraping.

## Scrape more data

```bash
# All leagues (takes a while — be polite to Transfermarkt)
uv run python scrape.py

# Single league
uv run python scrape.py --league ES1   # La Liga
uv run python scrape.py --league L1    # Bundesliga
```

Supported league IDs: `GB1` `ES1` `L1` `IT1` `FR1` `PO1` `NL1` `BE1` `SC1` `TR1` `BRA1` `AR1N` `MLS1`

## Project structure

```
transferflow/
├── scrape.py          # Transfermarkt scraper → DuckDB
├── queries.py         # SQL query helpers (get_flows, get_seasons, …)
├── geo.py             # Country name → (lat, lng) centroids
├── app.py             # Streamlit app
├── queries.sql        # Reference SQL (standalone DuckDB examples)
├── transfers.duckdb   # Pre-scraped database
└── pyproject.toml
```
