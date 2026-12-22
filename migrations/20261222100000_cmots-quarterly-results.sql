-- CMOTS / EquityPandit quarterly results (owner approved 2026-12-22), see cmots_quarterly_fetcher.py.
-- nse_stocks.cocode is the vendor's company code, the key of every CMOTS route (data-sources.md, "EquityPandit / CMOTS").
-- It is NOT derivable from the ticker: cmots_quarterly_fetcher.py --sync-cocodes fills it by ISIN from
-- uapi.equitypandit.com market-scans/stocks, and the data-quality check `nse-stocks-cocode-unique` fails on a shared code.

ALTER TABLE nse_stocks ADD COLUMN IF NOT EXISTS cocode INTEGER;

-- One row per (symbol, statement basis, quarter, content version). basis is C (consolidated) or S (standalone);
-- growth must be computed WITHIN one basis. A restated quarter is a NEW row (different content_hash), and
-- first_seen_at is when WE first saw that version: the 44-quarter backfill stamps every historical quarter with the
-- backfill date, so the history is NOT point-in-time. A reader needs an availability proxy (nse_filing_financials.
-- broadcast_ts where it overlaps, otherwise a filing deadline after period_end), never first_seen_at, for old quarters.
-- Amounts are Rs crore as the vendor sends them. `lines` holds every named line that is not zero in every quarter of
-- its payload (the vendor sends 0.0 for "not applicable", so an all-zero line carries nothing); typed columns are the
-- few lines present in both statement templates.
CREATE TABLE IF NOT EXISTS cmots_quarterly_results (
  symbol        TEXT NOT NULL,
  cocode        INTEGER NOT NULL,
  isin          TEXT,
  basis         TEXT NOT NULL CHECK (basis IN ('C', 'S')),
  period_end    DATE NOT NULL,
  template      TEXT NOT NULL,
  content_hash  TEXT NOT NULL,
  revenue       DOUBLE PRECISION,
  total_income  DOUBLE PRECISION,
  reported_pat  DOUBLE PRECISION,
  pat_owners    DOUBLE PRECISION,
  eps           DOUBLE PRECISION,
  diluted_eps   DOUBLE PRECISION,
  lines         JSONB NOT NULL,
  first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (symbol, basis, period_end, content_hash)
);
CREATE INDEX IF NOT EXISTS cmots_quarterly_results_period_idx ON cmots_quarterly_results (symbol, basis, period_end);
CREATE INDEX IF NOT EXISTS cmots_quarterly_results_seen_idx ON cmots_quarterly_results (first_seen_at);

-- The fetcher's own memory: when each symbol was last asked successfully, and what it answered. Its own table, not the
-- results table, so a company the vendor has no statements for is not asked again every run (empty is cached, errors
-- are not), and so freshness can be read even in a week where no company restated anything.
CREATE TABLE IF NOT EXISTS cmots_fetch_state (
  symbol         TEXT PRIMARY KEY,
  cocode         INTEGER NOT NULL,
  basis          TEXT,
  quarters       INTEGER,
  last_ok_at     TIMESTAMPTZ,
  last_error     TEXT,
  last_error_at  TIMESTAMPTZ
);
