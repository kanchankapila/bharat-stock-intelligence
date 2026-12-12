-- Equisense (equisense.ai) market-wide list feeds, 2026-12-13. The owner widened the 2026-12-12 approval to every route
-- and asked for it as an ALTERNATE source that spreads load off single vendors. These are additional versioned tables,
-- never a replacement for an incumbent table. Same contract as equisense_results: one row per (vendor id, content
-- version), first_seen_at is OUR as-of key, the vendor's own epoch is provenance only, symbol is resolved from isin
-- through nse_stocks (NULL when we do not list it) and vendor_symbol is never a join key.

-- smart-money/recent: bulk and block deals aggregated per (source, trade date, isin, side, person category, mode).
CREATE TABLE IF NOT EXISTS equisense_deals (
  id                 TEXT NOT NULL,
  content_hash       TEXT NOT NULL,
  isin               TEXT NOT NULL,
  symbol             TEXT,
  vendor_symbol      TEXT,
  company_name       TEXT,
  source             TEXT,
  deal_type          TEXT,
  trade_date         DATE,
  disclosure_date    DATE,
  net_quantity       DOUBLE PRECISION,
  net_value_rupees   DOUBLE PRECISION,
  gross_value_rupees DOUBLE PRECISION,
  price              DOUBLE PRECISION,
  num_counterparties INTEGER,
  top_counterparty   TEXT,
  num_legs           INTEGER,
  person_category    TEXT,
  mode               TEXT,
  raw                JSONB NOT NULL,
  first_seen_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (id, content_hash)
);
CREATE INDEX IF NOT EXISTS equisense_deals_isin_idx ON equisense_deals (isin, trade_date DESC);
CREATE INDEX IF NOT EXISTS equisense_deals_seen_idx ON equisense_deals (first_seen_at DESC);

-- big-bulls/changes: a named investor's new, added, trimmed or exited stake, or a bulk/block deal by that investor.
CREATE TABLE IF NOT EXISTS equisense_big_bulls (
  id               TEXT NOT NULL,
  content_hash     TEXT NOT NULL,
  isin             TEXT NOT NULL,
  symbol           TEXT,
  vendor_symbol    TEXT,
  company_name     TEXT,
  bull_id          TEXT,
  bull_name        TEXT,
  kind             TEXT,
  direction        TEXT,
  source           TEXT,
  event_at         TIMESTAMPTZ,
  quarter_label    TEXT,
  percent          DOUBLE PRECISION,
  prev_percent     DOUBLE PRECISION,
  shares           DOUBLE PRECISION,
  shares_now       DOUBLE PRECISION,
  percent_of_equity DOUBLE PRECISION,
  price            DOUBLE PRECISION,
  value_rupees     DOUBLE PRECISION,
  raw              JSONB NOT NULL,
  first_seen_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (id, content_hash)
);
CREATE INDEX IF NOT EXISTS equisense_big_bulls_isin_idx ON equisense_big_bulls (isin, event_at DESC);
CREATE INDEX IF NOT EXISTS equisense_big_bulls_seen_idx ON equisense_big_bulls (first_seen_at DESC);

-- stock/top-gainers: the vendor's end-of-day gainer board, one snapshot per vendor as-of date.
CREATE TABLE IF NOT EXISTS equisense_top_gainers (
  id                    TEXT NOT NULL,
  content_hash          TEXT NOT NULL,
  isin                  TEXT NOT NULL,
  symbol                TEXT,
  vendor_symbol         TEXT,
  company_name          TEXT,
  sector                TEXT,
  as_of_date            DATE,
  rank                  SMALLINT,
  p_change              DOUBLE PRECISION,
  cmp                   DOUBLE PRECISION,
  turnover              DOUBLE PRECISION,
  vol_multiple          DOUBLE PRECISION,
  delivery_pct          DOUBLE PRECISION,
  delivery_multiple     DOUBLE PRECISION,
  pct_from_week_high52  DOUBLE PRECISION,
  reason                TEXT,
  raw                   JSONB NOT NULL,
  first_seen_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (id, content_hash)
);
CREATE INDEX IF NOT EXISTS equisense_top_gainers_isin_idx ON equisense_top_gainers (isin, as_of_date DESC);
CREATE INDEX IF NOT EXISTS equisense_top_gainers_seen_idx ON equisense_top_gainers (first_seen_at DESC);

-- technicals/patterns: one row per detected chart pattern (its stage moves FRESH -> ... so a stage change is a new version).
CREATE TABLE IF NOT EXISTS equisense_patterns (
  id               TEXT NOT NULL,
  content_hash     TEXT NOT NULL,
  isin             TEXT NOT NULL,
  symbol           TEXT,
  vendor_symbol    TEXT,
  company_name     TEXT,
  family           TEXT,
  direction        TEXT,
  stage            TEXT,
  timeframe        TEXT,
  detected_at      TIMESTAMPTZ,
  base_start_at    TIMESTAMPTZ,
  base_end_at      TIMESTAMPTZ,
  as_of_session    TIMESTAMPTZ,
  pivot            DOUBLE PRECISION,
  invalidation     DOUBLE PRECISION,
  base_high        DOUBLE PRECISION,
  base_low         DOUBLE PRECISION,
  trigger_close    DOUBLE PRECISION,
  volume_multiple  DOUBLE PRECISION,
  depth_percent    DOUBLE PRECISION,
  price_basis      TEXT,
  raw              JSONB NOT NULL,
  first_seen_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (id, content_hash)
);
CREATE INDEX IF NOT EXISTS equisense_patterns_isin_idx ON equisense_patterns (isin, detected_at DESC);
CREATE INDEX IF NOT EXISTS equisense_patterns_seen_idx ON equisense_patterns (first_seen_at DESC);

-- events (POST, type=RESULT): upcoming board meetings for results. isin comes from the eventId prefix.
CREATE TABLE IF NOT EXISTS equisense_events (
  id             TEXT NOT NULL,
  content_hash   TEXT NOT NULL,
  isin           TEXT,
  symbol         TEXT,
  vendor_symbol  TEXT,
  company_name   TEXT,
  event_type     TEXT,
  event_status   TEXT,
  event_at       TIMESTAMPTZ,
  announced_at   TIMESTAMPTZ,
  purpose        TEXT,
  details_url    TEXT,
  raw            JSONB NOT NULL,
  first_seen_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (id, content_hash)
);
CREATE INDEX IF NOT EXISTS equisense_events_isin_idx ON equisense_events (isin, event_at DESC);
CREATE INDEX IF NOT EXISTS equisense_events_seen_idx ON equisense_events (first_seen_at DESC);
