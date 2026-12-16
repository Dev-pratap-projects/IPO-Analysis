"""Collect Indian IPO data from the Upstox API.

Run from the project root:
    python -m src.ingestion.fetch_ipo

Steps
1. Page through GET /v2/ipos for every (status, issue_type) combo in config.yaml
   -> raw JSON saved as-is in data/raw/listings/
2. For every IPO id found, call GET /v2/ipos/{id}
   -> raw JSON saved as-is in data/raw/details/{id}.json  (skipped if it already exists,
      so you can stop and re-run safely)
3. Flatten both into CSVs in data/interim/ (ipo_listings.csv, ipo_details.csv)

Raw JSON is never edited. All cleaning happens later in src/cleaning/.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

from src.ingestion.api_client import UpstoxClient
from src.utils.logger import get_logger

log = get_logger("fetch_ipo")


def load_config(path="config/config.yaml"):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _save_json(obj, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def fetch_listings(client, cfg):
    """Return a list of IPO summary dicts (also saves each raw page)."""
    out_dir = Path(cfg["paths"]["raw_listings"])
    per_page = cfg["api"]["records_per_page"]
    rows = []
    for status in cfg["collection"]["statuses"]:
        for issue_type in cfg["collection"]["issue_types"]:
            page = 1
            while page <= cfg["collection"]["max_pages"]:
                resp = client.list_ipos(status, issue_type, page, per_page)
                data = resp.get("data") or []
                meta = resp.get("meta_data") or {}
                # docs: meta_data.page.total_pages (fallback to flat layout just in case)
                total_pages = (meta.get("page") or {}).get("total_pages") \
                    or meta.get("total_pages") or page
                _save_json(
                    {"fetched_at": datetime.now(timezone.utc).isoformat(),
                     "status": status, "issue_type": issue_type,
                     "page_number": page, "response": resp},
                    out_dir / f"{status}_{issue_type}_page{page:03d}.json",
                )
                for item in data:
                    item = dict(item)
                    item["_query_status"] = status
                    item["_query_issue_type"] = issue_type
                    rows.append(item)
                log.info("status=%s type=%s page %d/%s -> %d IPOs",
                         status, issue_type, page, total_pages, len(data))
                if not data or page >= total_pages:
                    break
                page += 1
    return rows


def fetch_details(client, ids, cfg):
    """Fetch details for each id; resumable. Returns list of detail dicts."""
    out_dir = Path(cfg["paths"]["raw_details"])
    details, failed = [], []
    for i, ipo_id in enumerate(ids, 1):
        path = out_dir / f"{ipo_id}.json"
        if path.exists():
            details.append(json.loads(path.read_text(encoding="utf-8")))
            continue
        try:
            resp = client.ipo_details(ipo_id)
        except RuntimeError as exc:  # keep going; report at the end
            log.error("Failed %s: %s", ipo_id, exc)
            failed.append(ipo_id)
            continue
        _save_json(resp, path)
        details.append(resp)
        if i % 25 == 0:
            log.info("details fetched: %d/%d", i, len(ids))
    if failed:
        log.warning("%d IPO detail calls failed: %s", len(failed), failed[:10])
    return details


def flatten(listings, details, interim_dir):
    interim = Path(interim_dir)
    interim.mkdir(parents=True, exist_ok=True)

    df_list = pd.DataFrame(listings).drop_duplicates(subset="id")
    df_list.to_csv(interim / "ipo_listings.csv", index=False)

    records = [d.get("data", d) for d in details]
    df_det = pd.json_normalize(records, sep="_")
    df_det.to_csv(interim / "ipo_details.csv", index=False)
    return df_list, df_det


def main():
    from dotenv import load_dotenv
    load_dotenv()
    cfg = load_config()
    client = UpstoxClient(base_url=cfg["api"]["base_url"],
                          min_interval=cfg["api"]["min_interval_sec"])

    listings = fetch_listings(client, cfg)
    ids = list(dict.fromkeys(r["id"] for r in listings))  # unique, keep order
    log.info("Total unique IPOs found: %d", len(ids))

    details = fetch_details(client, ids, cfg)
    df_list, df_det = flatten(listings, details, cfg["paths"]["interim"])

    print("\n=== SUMMARY (please share this with Claude) ===")
    print("listings rows :", len(df_list), "| columns:", list(df_list.columns))
    print("details rows  :", len(df_det), "| columns:", list(df_det.columns))
    for col in ("bidding_start_date", "timeline_listing_date"):
        src = df_list if col in df_list.columns else df_det
        if col in src.columns:
            s = pd.to_datetime(src[col], errors="coerce")
            print(f"{col}: {s.min()} -> {s.max()}")
    if "issue_type" in df_list.columns:
        print(df_list["issue_type"].value_counts())


if __name__ == "__main__":
    main()
