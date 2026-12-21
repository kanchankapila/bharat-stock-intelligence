-- AF-20261221-07: one-minute order-flow summaries from the HeatCharting stream (Nifty 50).
-- Writer src/server/orderflowMinutes.ts, reader scripts/orderflow_confirmation_report.py, kept 730 days.
-- buy_qty/sell_qty are a quote-rule estimate, not exchange aggressor flags.
CREATE TABLE IF NOT EXISTS orderflow_minute (
  source           text             NOT NULL DEFAULT 'heatcharting',
  symbol           text             NOT NULL,
  minute           timestamptz      NOT NULL,
  trade_frames     integer          NOT NULL,
  buy_qty          double precision NOT NULL,
  sell_qty         double precision NOT NULL,
  unknown_qty      double precision NOT NULL,
  last_price       double precision,
  depth_frames     integer          NOT NULL,
  spread_bps       double precision,
  top5_imbalance   double precision,
  close_imbalance  double precision,
  depth_levels     integer,
  first_at         timestamptz      NOT NULL,
  last_at          timestamptz      NOT NULL,
  PRIMARY KEY (source, symbol, minute)
);
