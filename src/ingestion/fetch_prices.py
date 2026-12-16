"""Fetch post-listing price history from Yahoo Finance (yfinance) for every IPO in the Kaggle CSV.

No account or API key needed. Run from the project root:
    python -m src.ingestion.fetch_prices

Needs, in config/config.yaml -> kaggle:
    symbol_col        column that holds the NSE/BSE ticker (e.g. "RELIANCE")
    listing_date_col  column that holds the listing date
(run `python -m src.ingestion.load_kaggle` first to see the real column names)

Output
- data/raw/prices/{SYMBOL}.csv   raw daily OHLCV window (listing day + ~60 days), saved as-is
- data/interim/ipo_price_summary.csv  one row per IPO: first-day OHLC/volume, close after 5 and 20 trading days
Resumable: symbols already saved are skipped. Symbols Yahoo does not know are listed in
data/interim/prices_not_found.csv so you can fix them.
"""
import time
from pathlib import Path

import pandas as pd

from src.ingestion.fetch_ipo import load_config
from src.ingestion.load_kaggle import read_kaggle
from src.utils.logger import get_logger

log = get_logger("fetch_prices")


def yahoo_history(symbol, start, end, exchanges=(".NS", ".BO")):
    """Try NSE then BSE. Returns a DataFrame (may be empty)."""
    import yfinance as yf  # imported here so tests need no network/library

    for suffix in exchanges:
        df = yf.Ticker(f"{symbol}{suffix}").history(start=start, end=end, auto_adjust=False)
        if df is not None and not df.empty:
            return df
    return pd.DataFrame()


def summarize(symbol, df):
    """Turn a raw price window into one summary row. df must start on/after listing day."""
    df = df.sort_index()
    first = df.iloc[0]
    row = {
        "symbol": symbol,
        "first_trade_date": df.index[0].date().isoformat(),
        "day1_open": first["Open"], "day1_high": first["High"],
        "day1_low": first["Low"], "day1_close": first["Close"],
        "day1_volume": first["Volume"],
    }
    for n in (5, 20):  # trading days after listing day
        row[f"close_day{n}"] = df["Close"].iloc[n] if len(df) > n else None
    return row


def run(cfg, fetch=yahoo_history, sleep_sec=None):
    k = cfg["kaggle"]
    sym_col, date_col = k["symbol_col"], k["listing_date_col"]
    _, df = read_kaggle(k["folder"], k.get("filename"))
    for col in (sym_col, date_col):
        if col not in df.columns:
            raise KeyError(
                f"Column '{col}' not in CSV. Available columns: {list(df.columns)}. "
                "Fix symbol_col / listing_date_col in config/config.yaml."
            )

    df = df[[sym_col, date_col]].dropna().drop_duplicates()
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce", dayfirst=True)
    df = df.dropna()

    raw_dir = Path(cfg["paths"]["raw_prices"])
    raw_dir.mkdir(parents=True, exist_ok=True)
    interim = Path(cfg["paths"]["interim"])
    interim.mkdir(parents=True, exist_ok=True)
    window = cfg["prices"]["window_days"]
    sleep_sec = cfg["prices"]["sleep_sec"] if sleep_sec is None else sleep_sec

    rows, not_found = [], []
    for i, (symbol, listing) in enumerate(zip(df[sym_col], df[date_col]), 1):
        symbol = str(symbol).strip().upper()
        path = raw_dir / f"{symbol}.csv"
        if path.exists():
            hist = pd.read_csv(path, index_col=0, parse_dates=True)
        else:
            start = listing.strftime("%Y-%m-%d")
            end = (listing + pd.Timedelta(days=window)).strftime("%Y-%m-%d")
            try:
                hist = fetch(symbol, start, end)
            except Exception as exc:  # network hiccup etc: log and continue
                log.error("%s failed: %s", symbol, exc)
                not_found.append({"symbol": symbol, "listing_date": start, "reason": str(exc)[:100]})
                continue
            if hist is None or hist.empty:
                not_found.append({"symbol": symbol, "listing_date": start, "reason": "no data"})
                continue
            hist.index = pd.to_datetime(hist.index).tz_localize(None)
            hist.to_csv(path)
            time.sleep(sleep_sec)
        rows.append(summarize(symbol, hist))
        if i % 25 == 0:
            log.info("processed %d/%d", i, len(df))

    pd.DataFrame(rows).to_csv(interim / "ipo_price_summary.csv", index=False)
    pd.DataFrame(not_found).to_csv(interim / "prices_not_found.csv", index=False)
    return rows, not_found


def main():
    cfg = load_config()
    rows, not_found = run(cfg)
    print("\n=== PRICE FETCH SUMMARY (please share this with Claude) ===")
    print("symbols with data :", len(rows))
    print("symbols not found :", len(not_found), "(see data/interim/prices_not_found.csv)")
    if not_found:
        print("examples:", [n["symbol"] for n in not_found[:10]])


if __name__ == "__main__":
    main()
