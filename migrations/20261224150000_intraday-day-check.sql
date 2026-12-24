-- Up Migration
-- AF-20261224-92: one verdict per stock and session for the 15-minute bars, written by intraday_day_check.py.
-- verified = the stored bars match the exchange's own daily row; bad = no source matched it, so the bars were taken
-- out of intraday_ohlcv (rejected_bars keeps them) and every reader sees a missing day instead of a wrong one.
CREATE TABLE IF NOT EXISTS intraday_day_check (
  symbol        TEXT NOT NULL,
  trade_date    DATE NOT NULL,
  status        TEXT NOT NULL CHECK (status IN ('verified', 'bad')),
  source        TEXT CHECK (source IN ('UPSTOX', 'MC', 'live')),
  reason        TEXT,
  rejected_bars JSONB,
  checked_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (symbol, trade_date)
);
CREATE INDEX IF NOT EXISTS intraday_day_check_date_idx ON intraday_day_check (trade_date, status);

-- Down Migration
DROP TABLE IF EXISTS intraday_day_check;
