# Indian IPO Analytics (end-to-end project)

API -> raw JSON -> SQL -> Python cleaning -> Power BI dashboards -> ML model (listing gain).

## Phase 1: Data collection (no personal info needed)

1. **IPO history file** - `data/raw/kaggle/Initial_Public_Offering_Updated.xlsx` (652 IPOs, 2010 to May 2026:
   issue size, QIB/HNI/RII/Total subscription, offer price, list price, listing gain, CMP). Already included.
2. **Yahoo Finance via yfinance (API, no account/key)** - Nifty 50 and India VIX history, turned into
   "market mood before listing" features for every IPO.

### Setup
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows   (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python -m pytest -q                 # offline tests, should say 14 passed, 1 skipped (the skipped one needs a test database)
```

### Run
```bash
python -m src.ingestion.load_kaggle   # prints the IPO file's columns / missing values (works offline)
python -m src.ingestion.fetch_market  # fetches Nifty + VIX, writes data/interim/ipo_market_features.csv
```
Share the printed summaries with Claude. Resumable: raw market files are reused if they already exist
(delete `data/raw/market/*.csv` to force a fresh download).

### Output
- `data/raw/market/nifty50.csv`, `india_vix.csv` raw daily history (never edit)
- `data/interim/ipo_market_features.csv` nifty_ret_7d/30d/90d, vix_level, vix_change_7d per IPO
  (computed from the last trading day BEFORE listing, so no leakage)

### Optional (not used now)
- `fetch_prices.py`: company-wise prices; needs a ticker column, which the file does not have.
## Phase 2: Load into PostgreSQL

1. Create an empty database once (pgAdmin: right-click Databases > Create, or `psql -U postgres -c "CREATE DATABASE ipo_analytics;"`).
2. Copy `.env.example` to `.env` and fill the PG* lines (host, port, database, user, password). Never commit `.env`.
3. Run:
```bash
python -m src.database.load_raw
```
It creates schema `raw` with tables `ipo_history` and `ipo_market_features`, loads them, and checks row counts.
Re-running is safe (tables are emptied and reloaded, no duplicates).
4. Open `sql/02_sanity_checks.sql` in pgAdmin and run it. Expected: 652 / 652 rows, 0 missing features, 0 bad gain rows.

### Optional: Upstox IPO API (needs a full Upstox trading account, so skipped for now)
`src/ingestion/api_client.py` and `fetch_ipo.py` work with an Upstox access token in `.env`
(see `.env.example`). Upstox says API use requires a trading account, so this path is optional.

## Folder guide
`config/` settings | `src/` all reusable code | `notebooks/` exploration only |
`sql/` schema and queries | `dashboards/` Power BI | `reports/` findings | `docs/` assumptions
