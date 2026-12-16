"""Offline tests for market features: Yahoo replaced by fake data."""
import pandas as pd
import pytest

from src.ingestion import fetch_market


def fake_fetch(symbol, start, end):
    idx = pd.bdate_range(start, end)
    base = 100.0 if symbol == "^NSEI" else 15.0
    return pd.DataFrame({"Close": [base + i for i in range(len(idx))]}, index=idx)


def make_cfg(tmp_path):
    folder = tmp_path / "kaggle"
    folder.mkdir()
    pd.DataFrame({"IPO_Name": ["A", "B"], "Date": ["2024-03-15", "2024-06-14"]}).to_excel(
        folder / "ipo.xlsx", index=False)
    return {"kaggle": {"folder": str(folder), "filename": "ipo.xlsx", "date_col": "Date", "name_col": "IPO_Name"},
            "paths": {"raw_market": str(tmp_path / "market"), "interim": str(tmp_path / "interim")}}


def test_features_use_only_past_data(tmp_path):
    cfg = make_cfg(tmp_path)
    feats = fetch_market.run(cfg, fetch=fake_fetch)
    assert list(feats.ipo_name) == ["A", "B"]
    assert (feats.nifty_ret_30d > 0).all()          # fake index only goes up
    assert feats.vix_level.notna().all()
    nifty = pd.Series(range(10, 20), index=pd.date_range("2024-01-01", periods=10))
    f = fetch_market.compute_features([pd.Timestamp("2024-01-08")], nifty, nifty)
    # reference day is 2024-01-07 (value 16) -> must not use listing day (value 17)
    assert f.nifty_ref_close[0] == 16


def test_before_data_start_gives_none():
    nifty = pd.Series([100, 101], index=pd.to_datetime(["2024-01-02", "2024-01-03"]))
    f = fetch_market.compute_features([pd.Timestamp("2024-01-03")], nifty, nifty)
    assert pd.isna(f.nifty_ret_90d[0])


def test_wrong_column_error(tmp_path):
    cfg = make_cfg(tmp_path)
    cfg["kaggle"]["date_col"] = "Listing"
    with pytest.raises(KeyError) as exc:
        fetch_market.run(cfg, fetch=fake_fetch)
    assert "Available" in str(exc.value)
