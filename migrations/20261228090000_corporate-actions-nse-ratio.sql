-- Up Migration
--
-- AF-20261113-28: the exchange's own split/bonus ratio (shares after per share before), written only by
-- mc_corporate_calendar_fetcher.store_nse_ratios. `ratio` is the yfinance ingest's and is overwritten by it.
ALTER TABLE corporate_actions ADD COLUMN IF NOT EXISTS nse_ratio DOUBLE PRECISION;

-- Down Migration
ALTER TABLE corporate_actions DROP COLUMN IF EXISTS nse_ratio;
