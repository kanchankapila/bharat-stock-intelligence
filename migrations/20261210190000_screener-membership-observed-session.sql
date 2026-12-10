-- Screener membership gets the IST session it was last observed in, so intraday scoring can ignore
-- rows a failed or skipped sync left behind (AF-20261210-06). Nullable ADD COLUMN is catalog-only.
SET LOCAL lock_timeout = '5s';
ALTER TABLE trendlyne_screener_stocks ADD COLUMN IF NOT EXISTS observed_session date;
ALTER TABLE moneycontrol_screener_stocks ADD COLUMN IF NOT EXISTS observed_session date;
ALTER TABLE etnow_screener_stocks ADD COLUMN IF NOT EXISTS observed_session date;
ALTER TABLE et_marketstats_screener_stocks ADD COLUMN IF NOT EXISTS observed_session date;
