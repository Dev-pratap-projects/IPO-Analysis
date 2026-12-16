-- Run these in pgAdmin / psql after loading. Good first SQL practice too.

-- 1. Row counts (expect 652 and 652)
SELECT 'ipo_history' AS tbl, COUNT(*) FROM raw.ipo_history
UNION ALL
SELECT 'ipo_market_features', COUNT(*) FROM raw.ipo_market_features;

-- 2. Date range
SELECT MIN(listing_date), MAX(listing_date) FROM raw.ipo_history;

-- 3. IPOs per year
SELECT EXTRACT(YEAR FROM listing_date)::int AS year, COUNT(*) AS ipos
FROM raw.ipo_history GROUP BY 1 ORDER BY 1;

-- 4. Every IPO should have market features (expect 0)
SELECT COUNT(*) AS ipos_without_features
FROM raw.ipo_history h
LEFT JOIN raw.ipo_market_features f USING (ipo_name, listing_date)
WHERE f.ipo_name IS NULL;

-- 5. Listing gain check: should be about 0 for every row
SELECT COUNT(*) AS bad_gain_rows
FROM raw.ipo_history
WHERE ABS((list_price / offer_price - 1) * 100 - listing_gain_pct) > 1;

-- 6. REIT/InvIT-like rows (no retail category)
SELECT ipo_name, listing_date FROM raw.ipo_history WHERE rii_subscription = 0 ORDER BY listing_date;
