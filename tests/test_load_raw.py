"""Mapping tests run anywhere. The database test runs only if TEST_DATABASE_URL is set
(e.g. postgresql+psycopg2://user:pass@localhost/test_db) and is skipped otherwise."""
import os

import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from src.database import load_raw
from src.ingestion.load_kaggle import read_kaggle

HISTORY = pd.DataFrame({
    "Date": pd.to_datetime(["2024-01-10", "2024-02-12"]), "IPO_Name": ["A Ltd", "B REIT"],
    "Issue_Size(crores)": [500.0, 900.0], "QIB": [10.0, 5.0], "HNI": [20.0, 3.0], "RII": [5.0, 0.0],
    "Total": [11.0, 4.0], "Offer Price": [100, 100], "List Price": [120.0, 95.0],
    "Listing Gain": [20.0, -5.0], "CMP(BSE)": [130.0, None], "CMP(NSE)": [None, None], "Current Gains": [30.0, None],
})
FEATURES = pd.DataFrame({
    "ipo_name": ["A Ltd", "B REIT"], "listing_date": ["2024-01-10", "2024-02-12"],
    "nifty_ref_close": [21000.0, 22000.0], "nifty_ret_7d": [0.5, -0.2], "nifty_ret_30d": [2.0, 1.0],
    "nifty_ret_90d": [5.0, 4.0], "vix_level": [14.0, 15.0], "vix_change_7d": [-3.0, 2.0],
})


def test_prepare_history_renames_columns():
    out = load_raw.prepare_history(HISTORY)
    assert list(out.columns)[:2] == ["listing_date", "ipo_name"]
    assert "total_subscription" in out.columns and len(out) == 2


def test_prepare_history_missing_column_message():
    with pytest.raises(KeyError) as exc:
        load_raw.prepare_history(HISTORY.drop(columns=["QIB"]))
    assert "QIB" in str(exc.value)


def test_real_excel_maps_cleanly():
    _, df = read_kaggle("data/raw/kaggle", "Initial_Public_Offering_Updated.xlsx")
    out = load_raw.prepare_history(df)
    assert len(out) == 652 and not out.duplicated(["ipo_name", "listing_date"]).any()


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="needs a PostgreSQL test database")
def test_load_is_idempotent():
    engine = create_engine(os.environ["TEST_DATABASE_URL"])
    h, f = load_raw.prepare_history(HISTORY), load_raw.prepare_features(FEATURES)
    assert load_raw.load_tables(engine, h, f) == (2, 2)
    assert load_raw.load_tables(engine, h, f) == (2, 2)  # second run: no duplicates
    with engine.connect() as c:
        assert c.execute(text("SELECT COUNT(*) FROM raw.ipo_history WHERE cmp_nse IS NULL")).scalar() == 2
