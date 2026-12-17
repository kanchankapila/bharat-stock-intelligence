-- AF-20261217-05: the stop that fired, stamped beside stop_alerted_at. trailing_stop keeps ratcheting after the
-- touch, so its later value cannot say whether the exit was at or above entry (a trailing exit) or a stop-loss.
-- Nullable, no default: rows stamped before this column stay NULL and classify as STOP.
ALTER TABLE recommendation_log ADD COLUMN IF NOT EXISTS stop_alerted_level DOUBLE PRECISION;
