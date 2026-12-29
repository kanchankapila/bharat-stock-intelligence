-- Up Migration
--
-- AF-20261229-17: whether a row is on consolidated (C) or standalone (S) figures. The fetcher asked for standalone only, so
-- rows already stored stay NULL; its next run replaces them, stock by stock.
ALTER TABLE stock_earnings_beats ADD COLUMN IF NOT EXISTS basis TEXT;

-- Down Migration
ALTER TABLE stock_earnings_beats DROP COLUMN IF EXISTS basis;
