-- Up Migration
--
-- AF-20261026-54: NSE's daily short-selling disclosure. One row per (file, session, symbol). published_date is the
-- date in the file's name, the first day the row was public: a test must enter after it, not after trade_date.
CREATE TABLE IF NOT EXISTS nse_short_selling (
  published_date DATE NOT NULL,
  trade_date     DATE NOT NULL,
  symbol         TEXT NOT NULL,
  quantity       DOUBLE PRECISION NOT NULL,
  fetched_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (published_date, trade_date, symbol)
);
CREATE INDEX IF NOT EXISTS idx_nse_short_selling_symbol ON nse_short_selling (symbol, trade_date DESC);

-- Down Migration
DROP TABLE IF EXISTS nse_short_selling;
