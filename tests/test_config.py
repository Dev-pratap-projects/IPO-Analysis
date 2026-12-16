"""The real config file must parse and contain every key the scripts read."""
from src.ingestion.fetch_ipo import load_config


def test_real_config_is_valid():
    cfg = load_config("config/config.yaml")
    for key in ("raw_listings", "raw_details", "raw_prices", "raw_market", "interim"):
        assert key in cfg["paths"]
    for key in ("folder", "filename", "date_col", "name_col"):
        assert key in cfg["kaggle"]
    assert cfg["prices"]["window_days"] > 0
    assert cfg["api"]["records_per_page"] <= 30
