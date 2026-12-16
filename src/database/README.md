# src/database
Status: NOT BUILT YET (Phase 2).
Will hold: connection helper (reads DB credentials from .env) and a loader that reads
data/interim/*.csv and inserts them into the raw SQL tables defined in sql/01_create_raw_tables.sql.
Built after you run the fetch and share the SUMMARY, so the columns match the real data.
