-- Shadow log: does agreement between Market Lab's logged signals and our canonical call carry information?
-- Research only; changes no score. The our_* columns are frozen at first sight (point-in-time); ml_* outcome columns refresh.
CREATE TABLE IF NOT EXISTS market_lab_agreement_shadow (
  uid text PRIMARY KEY,
  rec_date date NOT NULL,
  symbol text NOT NULL,
  horizon text NOT NULL,
  side text NOT NULL,
  signal_ts timestamptz NOT NULL,
  ml_score double precision,
  ml_entry double precision,
  ml_stop double precision,
  ml_target double precision,
  our_classification text,
  our_unified_score double precision,
  our_generated_at timestamptz,
  agreement text NOT NULL CHECK (agreement IN ('agree', 'disagree', 'neutral', 'unmatched')),
  in_verdict boolean NOT NULL,
  ml_status text,
  ml_exit_reason text,
  ml_r_mult double precision,
  ml_ret_pct double precision,
  first_seen_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS market_lab_agreement_shadow_date_idx ON market_lab_agreement_shadow (rec_date);
