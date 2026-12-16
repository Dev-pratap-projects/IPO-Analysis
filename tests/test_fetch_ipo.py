"""Offline tests: the Upstox API is replaced by a fake client, so no token or internet is needed."""
import json

from src.ingestion import fetch_ipo
from src.ingestion.api_client import UpstoxClient


class FakeClient:
    def __init__(self):
        self.detail_calls = 0

    def list_ipos(self, status, issue_type=None, page_number=1, records=30):
        items = {1: [{"id": "a-ipo", "name": "A"}, {"id": "b-ipo", "name": "B"}],
                 2: [{"id": "c-ipo", "name": "C"}]}[page_number]
        return {"status": "success", "data": items,
                "meta_data": {"page": {"page_number": page_number, "total_pages": 2}}}

    def ipo_details(self, ipo_id):
        self.detail_calls += 1
        return {"status": "success",
                "data": {"id": ipo_id, "lot_size": 10, "listing_price": 120.5,
                         "timeline": {"listing_date": "2025-01-10"}}}


def make_cfg(tmp_path):
    return {
        "api": {"records_per_page": 30},
        "collection": {"statuses": ["listed"], "issue_types": ["regular"], "max_pages": 10},
        "paths": {"raw_listings": str(tmp_path / "listings"),
                  "raw_details": str(tmp_path / "details"),
                  "interim": str(tmp_path / "interim")},
    }


def test_pagination_collects_all_pages(tmp_path):
    cfg = make_cfg(tmp_path)
    rows = fetch_ipo.fetch_listings(FakeClient(), cfg)
    assert [r["id"] for r in rows] == ["a-ipo", "b-ipo", "c-ipo"]
    assert len(list((tmp_path / "listings").glob("*.json"))) == 2  # raw pages saved


def test_details_are_resumable_and_flattened(tmp_path):
    cfg = make_cfg(tmp_path)
    client = FakeClient()
    ids = ["a-ipo", "b-ipo", "c-ipo"]
    d1 = fetch_ipo.fetch_details(client, ids, cfg)
    assert client.detail_calls == 3
    d2 = fetch_ipo.fetch_details(client, ids, cfg)  # second run reads from disk
    assert client.detail_calls == 3 and len(d2) == 3

    rows = fetch_ipo.fetch_listings(client, cfg)
    df_list, df_det = fetch_ipo.flatten(rows, d1, cfg["paths"]["interim"])
    assert len(df_list) == 3
    assert "timeline_listing_date" in df_det.columns  # nested JSON flattened
    assert (tmp_path / "interim" / "ipo_details.csv").exists()


def test_missing_token_raises(monkeypatch):
    monkeypatch.delenv("UPSTOX_ACCESS_TOKEN", raising=False)
    try:
        UpstoxClient()
    except Exception as exc:
        assert "UPSTOX_ACCESS_TOKEN" in str(exc)
    else:
        raise AssertionError("should have raised")


def test_retry_on_429(monkeypatch):
    calls = {"n": 0}

    class Resp:
        def __init__(self, code):
            self.status_code, self.text = code, ""
        def json(self):
            return {"ok": True}

    client = UpstoxClient(token="dummy", min_interval=0)
    def fake_get(url, params=None, timeout=None):
        calls["n"] += 1
        return Resp(429 if calls["n"] < 3 else 200)
    monkeypatch.setattr(client.session, "get", fake_get)
    monkeypatch.setattr("time.sleep", lambda s: None)
    assert client.get("/v2/ipos") == {"ok": True}
    assert calls["n"] == 3
