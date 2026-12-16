"""Fetch Nifty 50 and India VIX history from Yahoo Finance and build 'market mood' features
for every IPO in the IPO file. No account or API key needed.

Run from the project root:
    python -m src.ingestion.fetch_market

Output
- data/raw/market/nifty50.csv, data/raw/market/india_vix.csv   raw daily history (never edit)
- data/interim/ipo_market_features.csv   one row per IPO

Leakage rule: every feature uses only data from BEFORE the listing date
(the last trading day strictly before it), so it could have been known in advance.
Features: nifty_ret_7d, nifty_ret_30d, nifty_ret_90d, vix_level, vix_change_7d.
"""
from pathlib import Path

import pandas as pd

from src.ingestion.fetch_ipo import load_config
from src.ingestion.load_kaggle import read_kaggle
from src.utils.logger import get_logger

log = get_logger("fetch_market")

SYMBOLS = {"nifty50": "^NSEI", "india_vix": "^INDIAVIX"}


def yahoo_index_history(symbol, start, end):
    import yfinance as yf  # imported here so tests need no network/library
    return yf.Ticker(symbol).history(start=start, end=end, auto_adjust=False)


def _close_series(df):
    s = df["Close"].copy()
    s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
    return s.sort_index()


def _value_asof(series, date):
    """Last available value on or before `date` (None if before the series starts)."""
    if date < series.index[0]:
        return None
    return series.loc[:date].iloc[-1]


def compute_features(ipo_dates, nifty, vix):
    """ipo_dates: iterable of Timestamps. nifty, vix: close Series indexed by date."""
    rows = []
    for d in ipo_dates:
        d = pd.Timestamp(d).normalize()
        ref = d - pd.Timedelta(days=1)  # last day we may use = day before listing
        n_ref = _value_asof(nifty, ref)
        row = {"listing_date": d.date().isoformat(), "nifty_ref_close": n_ref}
        for days in (7, 30, 90):
            past = _value_asof(nifty, ref - pd.Timedelta(days=days))
            row[f"nifty_ret_{days}d"] = (n_ref / past - 1) * 100 if n_ref and past else None
        v_ref = _value_asof(vix, ref)
        v_past = _value_asof(vix, ref - pd.Timedelta(days=7))
        row["vix_level"] = v_ref
        row["vix_change_7d"] = (v_ref / v_past - 1) * 100 if v_ref and v_past else None
        rows.append(row)
    return pd.DataFrame(rows)


def run(cfg, fetch=yahoo_index_history):
    k = cfg["kaggle"]
    _, ipo = read_kaggle(k["folder"], k.get("filename"))
    date_col, name_col = k["date_col"], k["name_col"]
    for col in (date_col, name_col):
        if col not in ipo.columns:
            raise KeyError(f"Column '{col}' not in file. Available: {list(ipo.columns)}. "
                           "Fix kaggle.date_col / name_col in config/config.yaml.")
    ipo = ipo[[name_col, date_col]].copy()
    ipo[date_col] = pd.to_datetime(ipo[date_col])

    # need history from 90+ days before the earliest IPO up to the latest one
    start = (ipo[date_col].min() - pd.Timedelta(days=120)).strftime("%Y-%m-%d")
    end = (ipo[date_col].max() + pd.Timedelta(days=2)).strftime("%Y-%m-%d")

    raw_dir = Path(cfg["paths"]["raw_market"])
    raw_dir.mkdir(parents=True, exist_ok=True)
    series = {}
    for name, symbol in SYMBOLS.items():
        path = raw_dir / f"{name}.csv"
        if path.exists():
            df = pd.read_csv(path, index_col=0, parse_dates=True)
        else:
            df = fetch(symbol, start, end)
            if df is None or df.empty:
                raise RuntimeError(f"No data returned for {symbol}. Check internet / try again later.")
            df.to_csv(path)
        series[name] = _close_series(df)
        log.info("%s: %d rows (%s to %s)", name, len(series[name]),
                 series[name].index[0].date(), series[name].index[-1].date())

    feats = compute_features(ipo[date_col], series["nifty50"], series["india_vix"])
    feats.insert(0, "ipo_name", ipo[name_col].values)
    out = Path(cfg["paths"]["interim"])
    out.mkdir(parents=True, exist_ok=True)
    feats.to_csv(out / "ipo_market_features.csv", index=False)
    return feats


def main():
    cfg = load_config()
    feats = run(cfg)
    print("\n=== MARKET FEATURES SUMMARY (please share this with Claude) ===")
    print("rows:", len(feats))
    print("missing per column:\n", feats.isna().sum())
    print(feats.describe().round(2).T[["mean", "min", "max"]])


if __name__ == "__main__":
    main()
