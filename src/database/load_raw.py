"""Load the collected IPO data into the PostgreSQL 'raw' schema.

Run from the project root (after fetch_market has produced data/interim/ipo_market_features.csv):
    python -m src.database.load_raw

What it does
1. Runs sql/01_create_raw_tables.sql (creates schema + tables if missing)
2. Empties the two tables and reloads them, so re-running never creates duplicates
3. Checks the row counts in the database match the files, and prints a summary
"""
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from src.database.connection import get_engine
from src.ingestion.fetch_ipo import load_config
from src.ingestion.load_kaggle import read_kaggle
from src.utils.logger import get_logger

log = get_logger("load_raw")

SCHEMA_SQL = "sql/01_create_raw_tables.sql"

HISTORY_MAP = {
    "Date": "listing_date", "IPO_Name": "ipo_name", "Issue_Size(crores)": "issue_size_cr",
    "QIB": "qib_subscription", "HNI": "hni_subscription", "RII": "rii_subscription",
    "Total": "total_subscription", "Offer Price": "offer_price", "List Price": "list_price",
    "Listing Gain": "listing_gain_pct", "CMP(BSE)": "cmp_bse", "CMP(NSE)": "cmp_nse",
    "Current Gains": "current_gain_pct",
}
FEATURE_COLS = ["ipo_name", "listing_date", "nifty_ref_close", "nifty_ret_7d", "nifty_ret_30d",
                "nifty_ret_90d", "vix_level", "vix_change_7d"]


def prepare_history(df):
    missing = [c for c in HISTORY_MAP if c not in df.columns]
    if missing:
        raise KeyError(f"IPO file is missing columns {missing}. Found: {list(df.columns)}")
    out = df[list(HISTORY_MAP)].rename(columns=HISTORY_MAP)
    out["listing_date"] = pd.to_datetime(out["listing_date"]).dt.date
    return out


def prepare_features(df):
    missing = [c for c in FEATURE_COLS if c not in df.columns]
    if missing:
        raise KeyError(f"Market features file is missing columns {missing}. Found: {list(df.columns)}")
    out = df[FEATURE_COLS].copy()
    out["listing_date"] = pd.to_datetime(out["listing_date"]).dt.date
    return out


def load_tables(engine, history, features, schema_sql=SCHEMA_SQL):
    ddl = Path(schema_sql).read_text(encoding="utf-8")
    with engine.begin() as conn:  # one transaction: all or nothing
        conn.exec_driver_sql(ddl)
        conn.execute(text("TRUNCATE raw.ipo_history, raw.ipo_market_features"))
        history.to_sql("ipo_history", conn, schema="raw", if_exists="append",
                       index=False, method="multi", chunksize=200)
        features.to_sql("ipo_market_features", conn, schema="raw", if_exists="append",
                        index=False, method="multi", chunksize=200)
    with engine.connect() as conn:
        n_hist = conn.execute(text("SELECT COUNT(*) FROM raw.ipo_history")).scalar()
        n_feat = conn.execute(text("SELECT COUNT(*) FROM raw.ipo_market_features")).scalar()
    if (n_hist, n_feat) != (len(history), len(features)):
        raise RuntimeError(f"Row count mismatch: db=({n_hist},{n_feat}) files=({len(history)},{len(features)})")
    return n_hist, n_feat


def main():
    from dotenv import load_dotenv
    load_dotenv()
    cfg = load_config()
    k = cfg["kaggle"]
    _, raw_hist = read_kaggle(k["folder"], k.get("filename"))
    feat_path = Path(cfg["paths"]["interim"]) / "ipo_market_features.csv"
    if not feat_path.exists():
        raise FileNotFoundError(f"{feat_path} not found. Run: python -m src.ingestion.fetch_market")

    history = prepare_history(raw_hist)
    features = prepare_features(pd.read_csv(feat_path))
    n_hist, n_feat = load_tables(get_engine(), history, features)

    print("\n=== SQL LOAD SUMMARY (please share this with Claude) ===")
    print("raw.ipo_history        rows:", n_hist)
    print("raw.ipo_market_features rows:", n_feat)
    print("Now run sql/02_sanity_checks.sql in pgAdmin to verify.")


if __name__ == "__main__":
    main()
