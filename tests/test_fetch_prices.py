"""Offline tests: Yahoo is replaced by a fake fetch function."""
import pandas as pd
import pytest

from src.ingestion import fetch_prices


def make_cfg(tmp_path, symbol_col="Symbol", date_col="Listing Date"):
    return {
        "kaggle": {"folder": str(tmp_path / "kaggle"), "symbol_col": symbol_col,
                   "listing_date_col": date_col},
        "paths": {"raw_prices": str(tmp_path / "prices"), "interim": str(tmp_path / "interim")},
        "prices": {"window_days": 60, "sleep_sec": 0},
    }


def write_csv(tmp_path):
    (tmp_path / "kaggle").mkdir()
    pd.DataFrame({
        "Symbol": ["AAA", "BBB", "ZZZ"],
        "Listing Date": ["10-01-2024", "15-02-2024", "01-03-2024"],
    }).to_csv(tmp_path / "kaggle" / "ipo.csv", index=False)


def fake_fetch(symbol, start, end):
    if symbol == "ZZZ":
        return pd.DataFrame()  # Yahoo does not know it
    idx = pd.bdate_range(start, periods=30)
    return pd.DataFrame({"Open": range(100, 130), "High": range(101, 131), "Low": range(99, 129),
                         "Close": range(100, 130), "Volume": [1000] * 30}, index=idx)


def test_summary_and_not_found(tmp_path):
    write_csv(tmp_path)
    cfg = make_cfg(tmp_path)
    rows, not_found = fetch_prices.run(cfg, fetch=fake_fetch, sleep_sec=0)
    assert [r["symbol"] for r in rows] == ["AAA", "BBB"]
    assert rows[0]["day1_open"] == 100 and rows[0]["close_day5"] == 105
    assert [n["symbol"] for n in not_found] == ["ZZZ"]
    assert (tmp_path / "interim" / "ipo_price_summary.csv").exists()
    assert (tmp_path / "prices" / "AAA.csv").exists()


def test_resume_skips_saved_symbols(tmp_path):
    write_csv(tmp_path)
    cfg = make_cfg(tmp_path)
    fetch_prices.run(cfg, fetch=fake_fetch, sleep_sec=0)
    calls = []

    def counting(symbol, start, end):
        calls.append(symbol)
        return fake_fetch(symbol, start, end)

    fetch_prices.run(cfg, fetch=counting, sleep_sec=0)
    assert calls == ["ZZZ"]  # only the previously missing one is retried


def test_wrong_column_gives_helpful_error(tmp_path):
    write_csv(tmp_path)
    cfg = make_cfg(tmp_path, symbol_col="Ticker")
    with pytest.raises(KeyError) as exc:
        fetch_prices.run(cfg, fetch=fake_fetch, sleep_sec=0)
    assert "Available columns" in str(exc.value)
