-- MoneyControl latest-quarter consensus vs actual (revenue, net profit), 2026-12-12 (AF-20261212-08).
-- Fills the gap left by mc_estimates_hits_misses, whose estimates/surprise columns are 100% NULL upstream.
-- The endpoint returns only the newest reported quarter per call, so history builds one results season at a
-- time: first_seen_at is when WE first saw the row and is the only availability stamp a point-in-time reader
-- may join on; period_end is the quarter's own end date and says nothing about when it was knowable.
-- basis is C (consolidated) or S (standalone, only when C returned nothing); the two are never mixed.
-- actual/estimate are INR crore for revenue and net_profit; surprise_pct is MoneyControl's own, in percent.

CREATE TABLE IF NOT EXISTS mc_quarterly_estimates (
  symbol        TEXT NOT NULL,
  quarter       TEXT NOT NULL,
  metric        TEXT NOT NULL,
  basis         TEXT NOT NULL,
  period_end    DATE,
  actual        DOUBLE PRECISION,
  estimate      DOUBLE PRECISION,
  surprise_pct  DOUBLE PRECISION,
  label         TEXT,
  first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  fetched_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (symbol, quarter, metric, basis)
);

CREATE INDEX IF NOT EXISTS mc_quarterly_estimates_period_idx ON mc_quarterly_estimates (period_end, metric);
