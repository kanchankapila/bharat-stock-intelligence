-- Equisense (equisense.ai) results, filings and concall readings, 2026-12-12 (owner asked for these three families).
-- One row per (vendor id, content version): the AI judgement fields (verdict, impact score, tone, guidance
-- revision) can be revised after first capture, so a revision is a NEW row and first_seen_at is when WE first
-- saw that version. A reader joins as-of on first_seen_at; event_at is the vendor's own timestamp for the event.
-- symbol is OUR nse_stocks symbol resolved from isin (NULL when the ISIN is not in our universe); vendor_symbol is
-- Equisense's own symbol, stale for renamed companies, and is never a join key. Price fields are not stored.

CREATE TABLE IF NOT EXISTS equisense_results (
  id             TEXT NOT NULL,
  content_hash   TEXT NOT NULL,
  isin           TEXT NOT NULL,
  symbol         TEXT,
  vendor_symbol  TEXT,
  company_name   TEXT,
  sector         TEXT,
  quarter        SMALLINT,
  fy             SMALLINT,
  period_type    TEXT,
  unit           TEXT,
  announced_at   TIMESTAMPTZ,
  revenue        DOUBLE PRECISION,
  ebitda         DOUBLE PRECISION,
  profit_after_tax DOUBLE PRECISION,
  opm            DOUBLE PRECISION,
  diluted_eps    DOUBLE PRECISION,
  revenue_yoy    DOUBLE PRECISION,
  ebitda_yoy     DOUBLE PRECISION,
  pat_yoy        DOUBLE PRECISION,
  opm_yoy_bps    DOUBLE PRECISION,
  eps_yoy        DOUBLE PRECISION,
  revenue_seq    DOUBLE PRECISION,
  pat_seq        DOUBLE PRECISION,
  result_verdict TEXT,
  balance_sheet_health TEXT,
  pead_index     DOUBLE PRECISION,
  pead_label     TEXT,
  pead_reason    TEXT,
  drift_confidence DOUBLE PRECISION,
  ecs_score      DOUBLE PRECISION,
  summary_text   TEXT,
  pdf_url        TEXT,
  raw            JSONB,
  first_seen_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (id, content_hash)
);
CREATE INDEX IF NOT EXISTS equisense_results_isin_idx ON equisense_results (isin, fy, quarter);
CREATE INDEX IF NOT EXISTS equisense_results_seen_idx ON equisense_results (first_seen_at);

CREATE TABLE IF NOT EXISTS equisense_filings (
  id             TEXT NOT NULL,
  content_hash   TEXT NOT NULL,
  isin           TEXT NOT NULL,
  symbol         TEXT,
  vendor_symbol  TEXT,
  company_name   TEXT,
  sector         TEXT,
  filed_at       TIMESTAMPTZ,
  label          TEXT,
  info_type      TEXT,
  info_types     TEXT[],
  headline       TEXT,
  reason         TEXT,
  summary        TEXT,
  impact_score   DOUBLE PRECISION,
  impact_direction TEXT,
  desk_judged    BOOLEAN,
  reading_pending BOOLEAN,
  negative       BOOLEAN,
  pdf_url        TEXT,
  raw            JSONB,
  first_seen_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (id, content_hash)
);
CREATE INDEX IF NOT EXISTS equisense_filings_isin_idx ON equisense_filings (isin, filed_at);
CREATE INDEX IF NOT EXISTS equisense_filings_seen_idx ON equisense_filings (first_seen_at);

CREATE TABLE IF NOT EXISTS equisense_concalls (
  id             TEXT NOT NULL,
  content_hash   TEXT NOT NULL,
  isin           TEXT NOT NULL,
  symbol         TEXT,
  vendor_symbol  TEXT,
  company_name   TEXT,
  sector         TEXT,
  event_kind     TEXT,
  quarter        SMALLINT,
  fy             SMALLINT,
  event_at       TIMESTAMPTZ,
  short_summary  TEXT,
  management_guidance TEXT,
  tags           TEXT,
  management_tone TEXT,
  management_tone_reason TEXT,
  guidance_revision TEXT,
  guidance_revision_reason TEXT,
  guidance_source TEXT,
  guidance_delivery TEXT,
  conviction_level TEXT,
  analyst_sentiment TEXT,
  management_candor TEXT,
  recording_link TEXT,
  raw            JSONB,
  first_seen_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (id, content_hash)
);
CREATE INDEX IF NOT EXISTS equisense_concalls_isin_idx ON equisense_concalls (isin, event_at);
CREATE INDEX IF NOT EXISTS equisense_concalls_seen_idx ON equisense_concalls (first_seen_at);
