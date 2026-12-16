-- Raw layer for the IPO project (PostgreSQL).
-- "Raw" = values exactly as collected. Only column names are converted to snake_case.
-- Safe to run many times (CREATE ... IF NOT EXISTS).

CREATE SCHEMA IF NOT EXISTS raw;

-- Source: data/raw/kaggle/Initial_Public_Offering_Updated.xlsx  (one row per IPO)
CREATE TABLE IF NOT EXISTS raw.ipo_history (
    ipo_name            TEXT        NOT NULL,
    listing_date        DATE        NOT NULL,
    issue_size_cr       NUMERIC,            -- issue size in INR crore
    qib_subscription    NUMERIC,            -- times subscribed (x)
    hni_subscription    NUMERIC,
    rii_subscription    NUMERIC,            -- 0 for REIT/InvIT (no retail category)
    total_subscription  NUMERIC,
    offer_price         NUMERIC,
    list_price          NUMERIC,
    listing_gain_pct    NUMERIC,            -- (list_price / offer_price - 1) * 100
    cmp_bse             NUMERIC,            -- one-time snapshot, NOT a model feature
    cmp_nse             NUMERIC,            -- one-time snapshot, NOT a model feature
    current_gain_pct    NUMERIC,            -- one-time snapshot, NOT a model feature
    PRIMARY KEY (ipo_name, listing_date)
);

-- Source: data/interim/ipo_market_features.csv  (Nifty 50 / India VIX before listing)
CREATE TABLE IF NOT EXISTS raw.ipo_market_features (
    ipo_name         TEXT NOT NULL,
    listing_date     DATE NOT NULL,
    nifty_ref_close  NUMERIC,
    nifty_ret_7d     NUMERIC,
    nifty_ret_30d    NUMERIC,
    nifty_ret_90d    NUMERIC,
    vix_level        NUMERIC,
    vix_change_7d    NUMERIC,
    PRIMARY KEY (ipo_name, listing_date)
);
