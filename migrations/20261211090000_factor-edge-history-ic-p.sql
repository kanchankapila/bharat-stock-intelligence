-- AF-20261210-15: factor_edge's USABLE verdict now needs |IC| >= 0.03 and a calibrated
-- Newey-West p < 0.05 on the daily IC series (signal_eval.calibrated_nw), not hit AUC >= 0.55.
-- Rows written before this column have NULL: their verdicts used the old rule and are not backfilled.
ALTER TABLE factor_edge_history ADD COLUMN IF NOT EXISTS ic_p REAL;
