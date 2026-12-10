-- Extends screener_bias_overrides (AF-20261210-06) with reviewed horizons and enforces the
-- overrides on screener_master too, which scoring_engine.py reads for stock_scores.
ALTER TABLE screener_bias_overrides ALTER COLUMN previous_bias DROP NOT NULL;
ALTER TABLE screener_bias_overrides ALTER COLUMN corrected_bias DROP NOT NULL;
ALTER TABLE screener_bias_overrides ADD COLUMN IF NOT EXISTS previous_horizon text;
ALTER TABLE screener_bias_overrides ADD COLUMN IF NOT EXISTS corrected_horizon text;
ALTER TABLE screener_bias_overrides ADD COLUMN IF NOT EXISTS previous_master_bias text;
ALTER TABLE screener_bias_overrides ADD COLUMN IF NOT EXISTS previous_master_timeframe text;

CREATE OR REPLACE FUNCTION apply_screener_bias_override() RETURNS trigger AS $$
DECLARE
  o screener_bias_overrides%ROWTYPE;
BEGIN
  SELECT * INTO o FROM screener_bias_overrides
   WHERE source = lower(NEW.source) AND screener_id = NEW.screener_id;
  IF FOUND THEN
    NEW.signal_bias := COALESCE(o.corrected_bias, NEW.signal_bias);
    NEW.investment_horizon := COALESCE(o.corrected_horizon, NEW.investment_horizon);
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION apply_screener_master_override() RETURNS trigger AS $$
DECLARE
  o screener_bias_overrides%ROWTYPE;
BEGIN
  SELECT * INTO o FROM screener_bias_overrides
   WHERE source = lower(NEW.source) AND screener_id = NEW.scan_id;
  IF FOUND THEN
    NEW.inferred_sentiment := COALESCE(o.corrected_bias, NEW.inferred_sentiment);
    NEW.inferred_timeframe := COALESCE(o.corrected_horizon, NEW.inferred_timeframe);
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS screener_master_override ON screener_master;
CREATE TRIGGER screener_master_override
  BEFORE INSERT OR UPDATE ON screener_master
  FOR EACH ROW EXECUTE FUNCTION apply_screener_master_override();
