-- Up Migration
-- AF-20261208-13: DEFAULT 1.0 stored "put OI equals call OI" on every row whose writer had no ratio.
-- Stored rows are not touched: they are model training history, rewritten only as a separate decision.
ALTER TABLE technical_signals ALTER COLUMN pcr_oi  DROP DEFAULT;
ALTER TABLE technical_signals ALTER COLUMN pcr_vol DROP DEFAULT;

-- Down Migration
ALTER TABLE technical_signals ALTER COLUMN pcr_oi  SET DEFAULT 1.0;
ALTER TABLE technical_signals ALTER COLUMN pcr_vol SET DEFAULT 1.0;
