-- Shadow arm for AF-20261210-06: intraday screener score from members observed in the session only.
CREATE TABLE IF NOT EXISTS intraday_session_shadow (
  session_date date NOT NULL,
  symbol text NOT NULL,
  screener_score double precision NOT NULL,
  bull_hits integer NOT NULL DEFAULT 0,
  bear_hits integer NOT NULL DEFAULT 0,
  computed_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (session_date, symbol)
);
