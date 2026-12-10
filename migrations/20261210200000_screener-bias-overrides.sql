-- Reviewed bias corrections that survive the many writers of screener_catalog.signal_bias
-- (AF-20261210-06). Rows are written by scripts/apply_screener_bias_overrides.py, which records the
-- previous label so a correction can be rolled back by deleting its row and restoring previous_bias.
CREATE TABLE IF NOT EXISTS screener_bias_overrides (
  source text NOT NULL,
  screener_id text NOT NULL,
  previous_bias text NOT NULL,
  corrected_bias text NOT NULL CHECK (corrected_bias IN ('bullish', 'bearish', 'neutral')),
  reason text NOT NULL,
  applied_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (source, screener_id)
);

CREATE OR REPLACE FUNCTION apply_screener_bias_override() RETURNS trigger AS $$
DECLARE
  corrected text;
BEGIN
  SELECT o.corrected_bias INTO corrected
    FROM screener_bias_overrides o
   WHERE o.source = lower(NEW.source) AND o.screener_id = NEW.screener_id;
  IF corrected IS NOT NULL THEN
    NEW.signal_bias := corrected;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS screener_catalog_bias_override ON screener_catalog;
CREATE TRIGGER screener_catalog_bias_override
  BEFORE INSERT OR UPDATE ON screener_catalog
  FOR EACH ROW EXECUTE FUNCTION apply_screener_bias_override();
