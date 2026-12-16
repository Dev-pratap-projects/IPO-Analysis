# Data sources

| Source | What it gives | Status |
|---|---|---|
| Upstox IPO API (OPTIONAL, needs trading account) | name, symbol, ISIN, issue type, issue size (Rs crore), price band, bidding dates, total subscription, lot size, listing price, timeline | Scripts written; waiting for first real run |
| IPO history xlsx (Initial_Public_Offering_Updated.xlsx) | 652 IPOs 2010 to May 2026: category subscription, offer/list price, listing gain, CMP snapshot | In data/raw/kaggle, inspected |

| Yahoo Finance via yfinance (^NSEI, ^INDIAVIX) | Nifty 50 and VIX history for market-mood features (no account) | fetch_market.py written; waiting for first real run |

## Known gaps
- Upstox API gives only TOTAL subscription (no QIB/HNI/retail split).
- How far back `status=listed` goes in the API is unknown until the first run.
- Upstox rate limits: standard APIs 50/sec, 500/min, 2000/30 min. Our script uses ~5/sec.

## Assumptions (update as we learn)
- Listing gain % = (listing_price - issue price) / issue price * 100, where issue price is the cut-off/upper price band.

## Findings from inspecting the IPO file
- Date = listing date. Listing Gain matches (List Price / Offer Price - 1) in every row.
- 13 rows have RII = 0: REITs/InvITs (no retail category). Flag them.
- CMP / Current Gains are a one-time snapshot: do NOT use as model features (leakage).
- No ticker, sector, price band, lot size or exchange columns. SME IPOs appear absent.
- Years are uneven: 2012-2014 only 21 IPOs, 2025 has 107.
- 69 IPO names are cut off with "..." in the source file (e.g. "Knowledge Realty T...", mostly 2025-2026 listings).
  Names + listing date are still unique, so they work as the key, but they cannot be matched to official company names/tickers as they are.
