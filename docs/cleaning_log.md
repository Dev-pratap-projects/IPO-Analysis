# Cleaning log

This file records every cleaning decision for the two raw tables:

- `raw.ipo_history` (652 rows, from the Excel file)
- `raw.ipo_market_features` (652 rows, Nifty and India VIX features)

Evidence for each decision comes from `notebooks/02_profile_raw.ipynb`.

## Principles

1. **Raw data is never edited.** Cleaned data is written to a separate `clean` schema.
2. **No row is deleted.** All 652 rows appear in the clean tables. Problem rows are marked with flags, and the modelling population is defined from the flags.
3. **Missing values are not imputed.** A missing value stays missing and gets a flag where it matters.
4. **Every rule is testable.** Each rule has a row count that a test or a SQL check must reproduce.

Decision types: **Keep** (leave as is), **Fix** (change the value), **Flag** (add a marker column), **Exclude** (leave out of the modelling population only).

## Table 1: `raw.ipo_history`

| ID | Issue | Evidence | Rows | Decision | Rule |
|----|-------|----------|------|----------|------|
| C01 | `listing_date` stored as text | `info()` shows `object` | 652 | Fix | Convert to a date type |
| C02 | `list_price = 0` is a placeholder, not a real price | `describe()` min = 0.0; the same 2 rows have empty `listing_gain_pct` (Wakefit Innovation 2025-12-15, Wework India 2025-10-10) | 2 | Fix + Flag + Exclude | Set `list_price` to NULL; keep `listing_gain_pct` NULL; add `has_listing_price = FALSE`. Never compute a gain from 0 (it would give a false -100%) |
| C03 | No subscription data | `qib`, `hni`, `rii`, `total` all empty for Mindspace Business Parks REIT (2020-08-07) and Coffee Day Enterprises Ltd (2015-11-02) | 2 | Keep + Flag | Leave NULL; add `has_subscription_data = FALSE` |
| C04 | REIT/InvIT trusts have no retail category (`rii = 0`) | All 13 rows with `rii = 0` are trusts; Mindspace REIT is a 14th trust with `rii` empty | 14 | Flag + Fix + Exclude | `is_trust = (rii_subscription = 0) OR name contains "REIT" or "InvIT"` (case-insensitive). Names are truncated in the data, so a name-only rule would miss trusts such as `Bagmane Prime Offi...`. Set `rii_subscription` to NULL for trusts (the category does not exist, so it is "not applicable", not zero). The raw value stays in `raw` |
| C05 | Nexus Select Trust: all three categories are 0, but `total = 3.61` | Row 264 in the profile | 1 | Fix | The categories were not recorded: set `qib_subscription` and `hni_subscription` to NULL for this row |
| C06 | `qib = 0` in normal companies | 11 non-trust rows (9 of them from 2010-2012; also Juniper Hotels 2024, Salasar Techno Engineering 2017). HNI and retail values are real | 11 | Keep + Flag | Keep 0; add `qib_zero_flag = TRUE`. It is unknown whether the zero is real or unrecorded, so a later model run should test results with and without these rows |
| C07 | `total_subscription < 1` | 26 rows across all years, including large IPOs that did list (for example Star Health 2021, HAL 2018, ICICI Securities 2018) | 26 | Keep + Flag | Do not change the value; add `low_total_subscription = TRUE`. The source probably defines the total differently; this is listed under limitations |
| C08 | Truncated names (end with `...`) | 69 names | 69 | Flag | Add `name_truncated = TRUE`. Do not try to repair names. Joins use the stored name as is |
| C09 | Follow-on offers (FPO), not IPOs | Yes Bank Ltd (2020-07-27, 15,000 cr) and Vodafone Idea Ltd (2024-04-25, 18,000 cr) are listed companies issuing new shares | 2 | Flag + Exclude | Add `is_fpo = TRUE` for these two keys. The file has no IPO/FPO column, so other follow-ons may exist (see limitations) |
| C10 | NMDC (2010-03-29) may be a government offer, type unverified | `nlargest` review | 1 | Keep | Not flagged. Noted for later verification |
| C11 | Snapshot columns `cmp_bse`, `cmp_nse`, `current_gain_pct` | One-time snapshot of unknown date; some very low prices (for example 0.04) look like collapsed stocks; missing: 2, 10 and 3 rows | 652 | Keep + rename | Rename to `snapshot_cmp_bse`, `snapshot_cmp_nse`, `snapshot_current_gain_pct`. **Never use as model features** (they contain information from after the listing) |
| C12 | Extreme values and heavy right tail | issue size max 27,858.8 cr, QIB max 420.6x, HNI max 958.1x, listing gain max 252.8% | - | Keep | Values are plausible. Skew is handled in modelling, not by deleting rows |
| C13 | Duplicates | 0 duplicates on (`ipo_name`, `listing_date`) | 0 | Keep | The key is unique |

### Derived columns (added in the clean table)

| Column | Definition |
|--------|------------|
| `listing_year` | Year of `listing_date` |
| `gain_positive` | `listing_gain_pct > 0`; NULL when `listing_gain_pct` is NULL |
| `in_model_population` | `NOT is_trust AND NOT is_fpo AND has_listing_price AND has_subscription_data` |

Expected count: `in_model_population = TRUE` for **633** rows (652 - 14 trusts - 2 FPOs - 2 without list price - 1 non-trust without subscription data).

## Table 2: `raw.ipo_market_features`

| ID | Issue | Evidence | Rows | Decision | Rule |
|----|-------|----------|------|----------|------|
| M01 | `listing_date` stored as text | `info()` shows `object` | 652 | Fix | Convert to a date type |
| M02 | Completeness | 0% missing in all 8 columns | 0 | Keep | No action |
| M03 | Match with `raw.ipo_history` | Outer merge on (`ipo_name`, `listing_date`): 652 `both`, 0 `left_only`, 0 `right_only` | 652 | Keep | One-to-one match, so the join cannot duplicate or lose rows |
| M04 | Value ranges | `nifty_ref_close` 4,718 to the 2026 level; VIX min 9.7; `nifty_ret_30d` min -17.8% (March 2020); `vix_change_7d` appears to be a percentage | 652 | Keep | No impossible values found |

## Clean schema outputs

- `clean.ipo_history`: cleaned Table 1 with the flags and derived columns above
- `clean.ipo_market_features`: cleaned Table 2
- `clean.ipo_master`: the two joined on (`ipo_name`, `listing_date`), 652 rows

## Validation (what the tests and SQL checks must prove)

| Check | Expected |
|-------|----------|
| Rows in each clean table | 652 |
| `is_trust = TRUE` | 14 |
| `is_fpo = TRUE` | 2 |
| `has_listing_price = FALSE` | 2 |
| `has_subscription_data = FALSE` | 2 |
| `name_truncated = TRUE` | 69 |
| `low_total_subscription = TRUE` | 26 |
| `qib_zero_flag = TRUE` | 11 |
| `in_model_population = TRUE` | 633 |
| Rows where `listing_gain_pct` differs from `(list_price / offer_price - 1) * 100` (rows with a gain) | 0 |
| Market features use the last close before the listing date | JSW Energy (2010-01-04) uses 5,201.05, the 2009-12-31 Nifty close |

## Known limitations

- The file has no column separating IPOs from follow-on offers. Only two large FPOs were found by manual review, so smaller ones may remain.
- The meaning of `total_subscription` is unknown (26 values are below 1 even for IPOs that listed).
- A QIB value of 0 in small 2010-2012 IPOs may mean "not recorded" rather than "no demand".
- 69 names are truncated in the source. Names cannot be restored from this file.
- Whether the file contains mainboard IPOs only (no SME) was inferred, not verified.
- The snapshot columns have an unknown date and are excluded from modelling.
- IPO counts per year are uneven (for example 4 in 2013, 107 in 2025), which matters for any time-based comparison.