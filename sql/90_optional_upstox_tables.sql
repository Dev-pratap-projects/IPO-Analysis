-- DRAFT raw tables for the IPO project (PostgreSQL syntax).
-- Based on the Upstox API docs, NOT on real data yet. After your first fetch,
-- compare with the SUMMARY columns and adjust before running.
-- Raw layer = load as-is (text/numeric), clean later in Python.

CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.ipo_listings (
    id                  TEXT PRIMARY KEY,   -- slug, e.g. "some-company-ipo"
    symbol              TEXT,
    name                TEXT,
    status              TEXT,
    isin                TEXT,
    issue_type          TEXT,               -- regular | sme
    issue_size          NUMERIC,            -- INR crore
    industry            TEXT,
    minimum_price       NUMERIC,
    maximum_price       NUMERIC,
    bidding_start_date  TEXT,
    bidding_end_date    TEXT,
    total_subscription  TEXT                -- decimal string in API
);

CREATE TABLE IF NOT EXISTS raw.ipo_details (
    id                          TEXT PRIMARY KEY REFERENCES raw.ipo_listings(id),
    face_value                  NUMERIC,
    tick_size                   NUMERIC,
    lot_size                    INTEGER,
    minimum_quantity            INTEGER,
    cut_off_price               NUMERIC,
    listing_price               NUMERIC,    -- NULL until listed
    listing_exchange            TEXT,
    rhp_url                     TEXT,
    drhp_url                    TEXT,
    timeline_application_start_date TEXT,
    timeline_application_end_date   TEXT,
    timeline_allotment_date         TEXT,
    timeline_listing_date           TEXT,
    total_subscription              TEXT
);
