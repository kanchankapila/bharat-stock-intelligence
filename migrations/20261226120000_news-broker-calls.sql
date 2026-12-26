-- Up Migration
--
-- AF-20261226-02: broker calls read from news headlines, kept with the time published and the time first seen so that
-- brokers MoneyControl does not cover (Jefferies, Citi, Elara) can be graded later.
CREATE TABLE IF NOT EXISTS news_broker_calls (
  id            TEXT PRIMARY KEY,
  symbol        TEXT,
  stock_name    TEXT,
  broker        TEXT,
  action        TEXT NOT NULL CHECK (action IN ('BUY', 'HOLD', 'SELL', 'UNRATED')),
  target_price  DOUBLE PRECISION,
  upside_pct    DOUBLE PRECISION,
  headline      TEXT NOT NULL,
  publisher     TEXT,
  feed          TEXT NOT NULL,
  url           TEXT NOT NULL,
  published_at  TIMESTAMPTZ NOT NULL,
  first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (symbol IS NOT NULL OR stock_name IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS idx_news_broker_calls_seen ON news_broker_calls (first_seen_at DESC);
CREATE INDEX IF NOT EXISTS idx_news_broker_calls_symbol ON news_broker_calls (symbol, published_at DESC);

-- Down Migration
DROP TABLE IF EXISTS news_broker_calls;
