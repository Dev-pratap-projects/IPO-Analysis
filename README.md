# Indian IPO Analytics: End-to-End Data Project

An end-to-end analytics project on Indian IPOs (2010 to May 2026): data collection through an API, a PostgreSQL
warehouse layer, Python cleaning, Power BI dashboards, and a model that predicts **listing-day gain**.

> Status: **Phases 1 and 2 are complete.** Phases 3 to 7 are in progress (see the roadmap). This README is updated after every step.

## 1. Business problem

An investment advisory firm wants to know which IPOs are likely to list at a gain, and what drives that gain
(issue size, how heavily each investor category subscribed, market mood before listing).
Stakeholder questions are answered in SQL and Python, then summarised in dashboards and a model.

## 2. Project status

| Phase | What | Status |
|---|---|---|
| 1 | Data collection (IPO history file + Yahoo Finance API) | Done |
| 2 | Load raw tables into PostgreSQL and validate | Done |
| 3 | Cleaning in Python (names, REIT/InvIT flag, types) | Next |
| 4 | Power BI dashboards | Planned |
| 5 | Feature engineering (no leakage) | Planned |
| 6 | Predictive model (baseline, classification, regression) | Planned |
| 7 | Final report and findings | Planned |

Stakeholder questions answered so far: Q1 to Q5 done (see section 8 and [docs/stakeholder_qa.md](docs/stakeholder_qa.md)).

## 3. Data sources

| Source | Content | How it is used |
|---|---|---|
| `Initial_Public_Offering_Updated.xlsx` | 652 IPOs, listing dates 2010-01-04 to 2026-05-14: issue size, QIB / HNI / retail (RII) / total subscription, offer price, list price, listing gain, current price snapshot | Main fact table |
| Yahoo Finance API via `yfinance` (`^NSEI` Nifty 50, `^INDIAVIX` India VIX) | Daily index history | "Market mood before listing" features, no account or API key needed |

## 4. Architecture

```
Excel file ──────────────┐
                         ├─> data/raw ─> PostgreSQL (schema raw) ─> Python cleaning ─> Power BI + model
Yahoo Finance (Nifty,VIX)┘      (never edited)   (loaded as collected)    (data/processed)
```

## 5. Key decisions and why

| Decision | Reason |
|---|---|
| Did not use the Upstox IPO API | Upstox support states that API access needs a full trading account (KYC). A personal-data requirement is not worth it for a portfolio project. |
| Used a file for IPO history, API for market data | The file has category-wise subscription (QIB / HNI / retail), which the Upstox API does not provide. Yahoo Finance gives free, key-less market data. |
| Market features use only data from before the listing date | Prevents leakage: every feature could have been known before listing day. |
| Raw layer is loaded as collected | Only column names change (snake_case). All cleaning happens later and is logged. |
| Secrets live in `.env`, which is git-ignored | `.env.example` shows the format without real values. |
| Re-runnable pipeline | Fetch scripts skip saved raw files, the SQL load empties and reloads tables, so re-running never duplicates rows. |

## 6. Data quality findings

- `Listing Gain` equals `(List Price / Offer Price - 1) x 100` in every row (validated in SQL).
- 13 rows have retail subscription = 0. All are REITs / InvITs (no retail category) and need a flag before analysis.
- `CMP` and `Current Gains` are a one-time snapshot of unknown date, so they are not used as model features (leakage, and not comparable across years).
- 69 IPO names are cut off with "..." in the source file (mostly 2025 to 2026 listings). Name plus listing date is still unique.
- No ticker, sector, price band, lot size or exchange columns. SME IPOs appear to be absent.
- IPO counts are uneven by year (for example 2012: 11, 2013: 4, 2014: 6 against 2025: 107), which matters when comparing years.
- Missing values are small: subscription 0.3%, `CMP(NSE)` 1.5%.

## 7. Validation done

- 652 rows in each of the two tables after loading, matching the files.
- Date range 2010-01-04 to 2026-05-14.
- Every IPO has market features (0 orphan rows).
- 0 rows where the listing gain does not match the prices.
- Market feature ranges are plausible: Nifty 4,718 to 26,215, India VIX 9.7 to 51.5.
- Automated tests (pytest) cover the ingestion code with fake APIs and the database load against PostgreSQL.

## 8. Stakeholder questions and answers

Each question is answered in SQL on the PostgreSQL `raw` tables. The full log (with caveats) is in
[docs/stakeholder_qa.md](docs/stakeholder_qa.md).

### Q1. Average listing gain of mainboard IPOs, 2023 to 2025 (REITs and InvITs excluded)

**Question (head of an investment advisory firm):** "Over the last three years, what was the average listing gain of
mainboard IPOs, and which year was the best? Please exclude REITs and InvITs."

**SQL:**
```sql
SELECT EXTRACT(YEAR FROM listing_date)::int AS year,
       COUNT(listing_gain_pct)              AS ipos,
       ROUND(AVG(listing_gain_pct), 2)      AS avg_listing_gain_pct,
       ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY listing_gain_pct))::numeric, 2) AS median_listing_gain_pct
FROM raw.ipo_history
WHERE listing_date >= '2023-01-01'
  AND listing_date <  '2026-01-01'
  AND rii_subscription > 0          -- removes REITs / InvITs (no retail category)
GROUP BY 1
ORDER BY 1;
```

**Result:**

| Year | IPOs | Average listing gain % | Median listing gain % |
|---|---|---|---|
| 2023 | 59 | 26.47 | 16.43 |
| 2024 | 81 | 28.72 | 15.94 |
| 2025 | 102 | 9.54 | 5.99 |

**Answer given to the stakeholder:** Mainboard IPOs (excluding REITs and InvITs) listed at an average gain of about 20.1% over
2023 to 2025. 2024 was the best year at 28.7%, closely followed by 2023 at 26.5%, while 2025 cooled sharply to 9.5%.
A few very large winners pull the average up, so the typical IPO gained less: the median was 16.4%, 15.9% and 6.0%.

**Caveats:** listing gain is the listing-day move only; 5 trusts and 2 IPOs without a recorded gain are excluded;
the data does not explain why 2025 was weaker.

### Q2. Does higher QIB subscription go with higher listing gain? (2015 onwards, REITs and InvITs excluded)

**Question (analyst team):** "Our analysts believe that IPOs with strong institutional demand tend to list better. Using the data from 2015
onwards and excluding REITs and InvITs, does a higher QIB subscription go with a higher listing gain? Group IPOs into QIB subscription
buckets and show the number of IPOs, the average and the median listing gain in each bucket. Is the pattern strong enough to use in our screening?"

**SQL:**
```sql
SELECT CASE WHEN qib_subscription < 5  THEN '1. under 5x'
            WHEN qib_subscription < 20 THEN '2. 5x to 20x'
            WHEN qib_subscription < 50 THEN '3. 20x to 50x'
            ELSE                            '4. 50x and above' END AS qib_bucket,
       COUNT(listing_gain_pct)                AS ipos,
       ROUND(AVG(listing_gain_pct), 2)        AS avg_listing_gain_pct,
       ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY listing_gain_pct))::numeric, 2) AS median_listing_gain_pct,
       ROUND(100.0 * COUNT(*) FILTER (WHERE listing_gain_pct > 0) / COUNT(listing_gain_pct), 1) AS pct_listed_at_gain
FROM raw.ipo_history
WHERE listing_date >= '2015-01-01'
  AND rii_subscription > 0              -- removes REITs / InvITs
  AND qib_subscription IS NOT NULL
  AND listing_gain_pct IS NOT NULL
GROUP BY 1
ORDER BY 1;

-- strength of the relationship (about 0.6 = clearly positive, far from perfect)
SELECT ROUND(CORR(qib_subscription, listing_gain_pct)::numeric, 3) AS pearson_corr
FROM raw.ipo_history
WHERE listing_date >= '2015-01-01' AND rii_subscription > 0 AND qib_subscription > 0;
```

**Result:**

| QIB subscription | IPOs | Average listing gain % | Median listing gain % | Listed at a gain |
|---|---|---|---|---|
| under 5x | 153 | 0.29 | -0.05 | 39.2% |
| 5x to 20x | 86 | 3.64 | 2.57 | 57.0% |
| 20x to 50x | 61 | 8.93 | 6.89 | 68.9% |
| 50x and above | 201 | 43.11 | 33.46 | 96.0% |

Correlation between QIB subscription and listing gain: Pearson about 0.61 (0.57 on log QIB), Spearman rank about 0.68.
The rank correlation is similar in each period: 0.73 (2015 to 2019), 0.66 (2020 to 2022), 0.70 (2023 to 2026).

**Answer given to the stakeholder:** Yes. Since 2015, listing gain rises steadily with QIB subscription: IPOs under 5x listed flat (median -0.1%), while IPOs at 50x or
more listed at a gain 96% of the time with a median gain of 33.5%. The relationship (correlation about 0.6) held in each of three
periods (2015 to 2019, 2020 to 2022, 2023 to 2026), so it is strong enough to use as a screening filter, as long as it is treated as a
late-stage signal (QIB demand is only known when bidding closes, shortly before listing) and not as proof that QIB demand causes the gain.

**Caveats:**
- Association, not causation: hot IPOs attract demand from every category and in strong markets, so QIB demand may partly reflect the same underlying appetite.
- Most of the gain sits in the top bucket. Below 20x the average gain is under 4%, so QIB demand separates "strong" from "ordinary" IPOs better than it ranks IPOs among the weaker ones.
- The 50x and above bucket is mixed (average 43.1% against median 33.5%) and holds the largest group (201 of 501 IPOs).
- Rows used: 518 IPOs since 2015, minus 13 trusts (`rii_subscription = 0`) and 2 rows with missing retail data (Mindspace REIT and Coffee Day Enterprises, dropped because `rii_subscription > 0` excludes NULL), minus 2 with no listing gain (Wakefit Innovation, Wework India) = 501.
- 2 IPOs report QIB subscription of 0 (Juniper Hotels 2024, Salasar Techno Engineering 2017); they fall in the lowest bucket and were not investigated further.
- Listing gain is the listing-day move only; buckets are my choice of cut-offs, not a statistical result.

### Q3. Which investor category's subscription is most related to listing gain? (2015 onwards, REITs and InvITs excluded)

**Question (analyst team):** "We now know that QIB demand goes with listing gain. But there are three investor categories: QIB (institutions), HNI (wealthy individuals) and RII (retail).
Using IPOs from 2015 onwards, excluding REITs and InvITs, which category's subscription is most strongly related to listing gain? Show the correlation of each
category with listing gain, and the average listing gain for IPOs where each category was subscribed more than 20x. Which category would you trust most for screening, and why?"

**SQL:**
```sql
-- Unpivot: each IPO row becomes 3 rows (QIB, HNI, RII) so one GROUP BY covers all categories
SELECT v.category,
       COUNT(*)                                                      AS ipos_used,
       ROUND(CORR(v.sub, d.listing_gain_pct)::numeric, 3)            AS corr_with_gain,
       COUNT(*) FILTER (WHERE v.sub > 20)                            AS ipos_over_20x,
       ROUND(AVG(d.listing_gain_pct) FILTER (WHERE v.sub > 20), 2)   AS avg_gain_over_20x,
       ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY d.listing_gain_pct)
              FILTER (WHERE v.sub > 20))::numeric, 2)                AS median_gain_over_20x,
       ROUND(AVG(d.listing_gain_pct) FILTER (WHERE v.sub <= 20), 2)  AS avg_gain_20x_or_less
FROM raw.ipo_history d
CROSS JOIN LATERAL (VALUES ('QIB', d.qib_subscription),
                           ('HNI', d.hni_subscription),
                           ('RII', d.rii_subscription)) AS v(category, sub)
WHERE d.listing_date >= '2015-01-01'
  AND d.rii_subscription > 0                    -- removes REITs / InvITs
  AND d.qib_subscription IS NOT NULL
  AND d.hni_subscription IS NOT NULL
  AND d.listing_gain_pct IS NOT NULL
GROUP BY v.category
ORDER BY v.category;
```

**Result:**

Pearson correlation and the 20x split, from the query above (501 IPOs):

| Category | IPOs used | Correlation with gain | IPOs above 20x | Avg gain above 20x | Median gain above 20x | Avg gain otherwise |
|---|---|---|---|---|---|---|
| QIB | 501 | 0.592 | 262 | 35.15 | 23.59 | 1.49 |
| HNI | 501 | 0.604 | 254 | 35.47 | 25.22 | 2.26 |
| RII | 501 | 0.481 | 117 | 45.37 | 35.50 | 11.09 |

Supplementary check in Python (rank correlation, Spearman): QIB 0.68, HNI 0.67, RII 0.58.

Supplementary checks (Python, not SQL): the three categories move together (rank correlation QIB-HNI 0.82, HNI-RII 0.82, QIB-RII 0.69);
QIB's rank correlation with listing gain was 0.73, 0.66 and 0.70 in 2015 to 2019, 2020 to 2022 and 2023 to 2026 (HNI 0.72, 0.70, 0.61; RII 0.56, 0.63, 0.56);
in a rank regression with all three together, QIB carried the most weight and RII almost none.

**Answer given to the stakeholder:** QIB and HNI subscription are about equally strongly related to listing gain (correlation about 0.6 for both; retail is weaker at 0.48),
and the tiny gap between QIB and HNI is not enough to rank them on correlation alone. I would trust QIB most for screening: its rank
relationship with listing gain is the strongest (0.68) and the most stable across 2015 to 2019, 2020 to 2022 and 2023 to 2026, and because
the three categories move together (QIB and HNI rank-correlate at 0.82), retail adds little once QIB is known. IPOs with QIB subscription
above 20x averaged a 35.2% listing gain against 1.5% for the rest.

**Caveats:**
- The categories overlap heavily, so the correlations are not independent evidence; this is association, not causation.
- QIB (0.592) and HNI (0.604) differ by less than the noise in 501 IPOs. Ranking QIB first rests on stability and on the rank-based checks, not on the Pearson numbers.
- Retail above 20x is rarer (117 IPOs) and shows the highest average gain (45.4%). It is a strong but narrow "hype" signal, not a broad screen. Even IPOs at 20x or below in retail averaged 11.1%, so the gap between groups (about 34 points) is similar across categories.
- The 20x threshold is a convenient cut-off, not a statistical result. Averages are pulled up by big winners (medians are lower).
- Same filters as Q2 (2015 onwards, trusts removed, 501 IPOs). The QIB Pearson correlation here (0.592) differs from Q2 (0.606) because this query keeps 2 IPOs that report a QIB subscription of 0, which Q2's correlation excluded.
- All three subscription figures are only known when bidding closes, shortly before listing, so this is a late-stage screen.

### Q4. Does the size of the IPO matter? (2015 onwards, REITs and InvITs excluded)

**Question (analyst team):** "Does the size of the IPO matter? Group mainboard IPOs since 2015 (excluding REITs and InvITs) by issue size (for example under 500 crore, 500 to 2,000 crore,
above 2,000 crore) and compare the number of IPOs, average and median listing gain, and the share of IPOs that listed below their offer price in each group.
Should we treat very large IPOs differently?"

**SQL:**
```sql
SELECT CASE WHEN issue_size_cr < 500  THEN '1. under 500 cr'
            WHEN issue_size_cr < 2000 THEN '2. 500 to 2,000 cr'
            ELSE                           '3. 2,000 cr and above' END AS size_bucket,
       COUNT(listing_gain_pct)                                          AS ipos,
       ROUND(AVG(listing_gain_pct), 2)                                  AS avg_listing_gain_pct,
       ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY listing_gain_pct))::numeric, 2) AS median_listing_gain_pct,
       ROUND(100.0 * COUNT(*) FILTER (WHERE listing_gain_pct < 0) / COUNT(listing_gain_pct), 1) AS pct_below_offer_price
FROM raw.ipo_history
WHERE listing_date >= '2015-01-01'
  AND rii_subscription > 0              -- removes REITs / InvITs
  AND issue_size_cr IS NOT NULL
  AND listing_gain_pct IS NOT NULL
GROUP BY 1
ORDER BY 1;
```

**Result:**

| Issue size | IPOs | Average listing gain % | Median listing gain % | Listed below offer price |
|---|---|---|---|---|
| under 500 crore | 169 | 20.83 | 7.84 | 21.9% |
| 500 to 2,000 crore | 245 | 19.47 | 9.05 | 26.1% |
| 2,000 crore and above | 87 | 14.68 | 4.76 | 32.2% |

Supplementary checks (Python, not SQL), same 501 IPOs:
- Size and listing gain are almost unrelated overall (rank correlation -0.07); size and QIB subscription are also unrelated (-0.01).
- Large IPOs (2,000 crore and above) had much weaker institutional demand on the median (median QIB subscription 9.1x, against 20.8x for under 500 crore and 43.0x for 500 to 2,000 crore).
- Within the same QIB subscription band, average listing gain is similar across size groups. For large IPOs: QIB under 5x averaged -1.7% (31 IPOs) and QIB 50x and above averaged 45.6% (22 IPOs); for the 500 to 2,000 crore group the same bands averaged -1.5% and 39.9%.
- The size effect is not stable over time: in 2020 to 2022 the median gain of large IPOs was 0.6% against 14.6% and 10.8% for the smaller groups, while in 2023 to 2026 it was 9.4% against 10.1% and 7.7%.

**Answer given to the stakeholder:** Size matters a little, but much less than demand. Larger IPOs listed worse on average (average gain 14.7% for IPOs of 2,000 crore and above against 20.8% for under 500 crore) and
were more likely to list below their offer price (32% against 22%, roughly one in three). However, once institutional demand is taken into account the size effect mostly disappears:
large IPOs with QIB subscription above 50x averaged about 46%, while those under 5x averaged about -2%. I would not penalise large IPOs by size alone, but I would not expect a large IPO
to list at a gain without clear QIB demand, so they should only pass our screen when QIB subscription is strong.

**Caveats:**
- The group of large IPOs is small (87), and the QIB-band cells for it are smaller still (22 IPOs at 50x and above, 31 under 5x), so those averages are indicative only.
- The size cut-offs (500 and 2,000 crore) are my choice, not a statistical result; the gaps between groups are modest, especially on the median.
- The supplementary checks were run in Python on the same 501 IPOs and are not part of the SQL above.
- Large IPOs did clearly worse in 2020 to 2022 but not in 2023 to 2026, so the conclusion depends on the period.
- Listing gain is the listing-day move only. Same filters as before (2015 onwards, trusts removed); 1 large IPO without a recorded gain (Wework India) is excluded.
- This shows association, not causation: weak demand for big issues (large supply to absorb) may be the underlying reason, but the data does not test that.

### Q5. Does market mood before listing matter? (2015 onwards, REITs and InvITs excluded)

**Question (analyst team):** "Does market mood before listing matter? Join IPO history with the market features. For mainboard IPOs since 2015 (excluding REITs and InvITs), compare average and median
listing gain when the Nifty 50 had risen more than 3% in the 30 days before listing, between -3% and +3%, and fell more than 3%. Also compare IPOs listed when India VIX was
above 20 with those below 20. Is market mood a useful addition to our screening?"

**SQL:**
```sql
-- Q5a: Does market mood matter? Listing gain by Nifty 50 move in the 30 days before listing
SELECT CASE WHEN f.nifty_ret_30d >  3 THEN '1. Nifty up more than 3%'
            WHEN f.nifty_ret_30d >= -3 THEN '2. Nifty between -3% and +3%'
            ELSE                            '3. Nifty down more than 3%' END AS nifty_30d_move,
       COUNT(h.listing_gain_pct)                                  AS ipos,
       ROUND(AVG(h.listing_gain_pct), 2)                          AS avg_gain,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY h.listing_gain_pct)::numeric, 2) AS median_gain,
       ROUND(100.0 * COUNT(*) FILTER (WHERE h.listing_gain_pct < 0)
             / COUNT(h.listing_gain_pct), 1)                      AS pct_below_offer_price   -- downside risk
FROM raw.ipo_history h
JOIN raw.ipo_market_features f USING (ipo_name, listing_date)
WHERE h.listing_date >= '2015-01-01'
  AND h.rii_subscription > 0              -- removes REITs / InvITs
  AND f.nifty_ret_30d IS NOT NULL         -- a NULL would otherwise fall into the ELSE bucket
GROUP BY 1 ORDER BY 1;

-- Q5b: Same question using India VIX (market fear) the day before listing
SELECT CASE WHEN f.vix_level > 20 THEN '1. VIX above 20'
            ELSE                       '2. VIX 20 or below' END AS vix_group,
       COUNT(h.listing_gain_pct)                                  AS ipos,
       ROUND(AVG(h.listing_gain_pct), 2)                          AS avg_gain,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY h.listing_gain_pct)::numeric, 2) AS median_gain,
       ROUND(100.0 * COUNT(*) FILTER (WHERE h.listing_gain_pct < 0)
             / COUNT(h.listing_gain_pct), 1)                      AS pct_below_offer_price   -- downside risk
FROM raw.ipo_history h
JOIN raw.ipo_market_features f USING (ipo_name, listing_date)
WHERE h.listing_date >= '2015-01-01'
  AND h.rii_subscription > 0              -- removes REITs / InvITs
  AND f.vix_level IS NOT NULL             -- a NULL would otherwise fall into the ELSE bucket
GROUP BY 1 ORDER BY 1;
```

**Result:**

Results from the project's PostgreSQL database (501 IPOs in each query). Market values are measured on the last trading day before the listing date.

**Nifty 50 move in the 30 days before listing**

| Nifty 50, previous 30 days | IPOs | Average listing gain % | Median listing gain % | Listed below offer price |
|---|---|---|---|---|
| up more than 3% | 126 | 26.23 | 17.99 | 17.5% |
| between -3% and +3% | 296 | 18.94 | 7.02 | 25.3% |
| down more than 3% | 79 | 8.30 | 2.22 | 40.5% |

**India VIX level before listing**

| India VIX | IPOs | Average listing gain % | Median listing gain % | Listed below offer price |
|---|---|---|---|---|
| above 20 | 62 | 13.25 | 3.04 | 40.3% |
| 20 or below | 439 | 19.92 | 9.09 | 23.7% |

**Answer given to the stakeholder:** Yes, market mood is clearly related to listing gain. IPOs that listed after the Nifty 50 had risen more than 3% in the previous 30 days averaged a 26.2% gain (median 18.0%) and only
17.5% listed below their offer price, against an average of 8.3% (median 2.2%) and 40.5% below offer price after a fall of more than 3%. Likewise, when India VIX was above 20 the average gain
was 13.3% (median 3.0%) against 19.9% (median 9.1%) when it was 20 or below. Market mood is a useful addition to our screening, mainly as a caution flag in falling or high-fear markets. Because
strong markets also tend to bring stronger institutional demand, we should check that it adds information beyond QIB subscription before relying on it alone.

**Caveats:**
- The pattern is clear and consistent across both measures, but it is not yet shown to be independent of QIB demand. Strong markets probably also bring heavier QIB subscription, so part of this effect may already be captured by QIB. This needs a follow-up check (for example, the market effect within each QIB band).
- IPOs that list in the same weeks share the same market conditions, so the 501 observations are not fully independent; the effective sample is smaller than it looks.
- The cut-offs (3% for Nifty, 20 for India VIX) are my choice, not a statistical result. The "VIX above 20" group is small (62 IPOs) and the "Nifty down more than 3%" group is 79 IPOs.
- Market data comes from Yahoo Finance (unofficial). Listing gain is the listing-day move only.
- Same filters as before: 2015 onwards, REITs and InvITs removed, IPOs without a recorded listing gain excluded.
- The numbers above were produced by the analyst in pgAdmin from the project database; they could not be re-run independently because the market data is not available outside that database.

## 9. Project structure

```
config/        settings (paths, column names)
data/          raw (never edited), interim, processed  (git-ignored)
sql/           01_create_raw_tables.sql, 02_sanity_checks.sql
src/ingestion/ load_kaggle.py (reads the IPO file), fetch_market.py (Nifty + VIX features)
src/database/  connection.py, load_raw.py
src/cleaning/  features/  models/   (next phases)
notebooks/     exploration only
tests/         pytest
docs/          data_sources.md, project_plan.md, stakeholder_qa.md
```

## 10. How to reproduce

```bash
python -m venv .venv
.venv\Scripts\activate                 # Windows
pip install -r requirements.txt
python -m pytest -q
```

1. Put the IPO Excel file in `data/raw/kaggle/` (already referenced in `config/config.yaml`).
2. Collect market features: `python -m src.ingestion.fetch_market`
3. Create an empty PostgreSQL database named `ipo_analytics`.
4. Copy `.env.example` to `.env` and fill the `PG*` lines (never commit `.env`).
5. Load the raw layer: `python -m src.database.load_raw`
6. Validate: run `sql/02_sanity_checks.sql` in pgAdmin (expected: 652 / 652, 0, 0, 13 rows).

## 11. Roadmap

- Phase 3: cleaning (REIT/InvIT flag, name fixes, types) with every decision logged.
- Phase 4: Power BI dashboards (listing gain by year, size, subscription).
- Phase 5 and 6: features without leakage; time-based train/test split; baseline first, then classification (gain yes/no) and regression (gain %).
- Phase 7: findings, limitations and recommendations.

## 12. Known limitations

- The IPO file's origin and refresh date are not documented, and the snapshot columns have an unknown date.
- Yahoo Finance data is unofficial and can change or be rate-limited.
- Results will describe the period and sample available here; they are not investment advice.