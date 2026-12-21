-- Up Migration
-- The freshness check (MAX(minute)) and the 730-day prune filter on minute alone, which the primary key cannot serve (AF-20261221-07).
CREATE INDEX IF NOT EXISTS idx_orderflow_minute_minute ON orderflow_minute (minute);

-- Down Migration
DROP INDEX IF EXISTS idx_orderflow_minute_minute;
