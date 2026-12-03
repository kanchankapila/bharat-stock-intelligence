-- Best-five order book for F&O stocks in the continuous session (AF-20261203-10). Plain table: about 700 rows a day.
CREATE TABLE IF NOT EXISTS nse_orderbook_depth (
  symbol          text NOT NULL,
  observed_at     timestamptz NOT NULL,
  nse_time        timestamptz,
  last_price      double precision,
  bid_price_1 double precision, bid_qty_1 double precision,
  bid_price_2 double precision, bid_qty_2 double precision,
  bid_price_3 double precision, bid_qty_3 double precision,
  bid_price_4 double precision, bid_qty_4 double precision,
  bid_price_5 double precision, bid_qty_5 double precision,
  ask_price_1 double precision, ask_qty_1 double precision,
  ask_price_2 double precision, ask_qty_2 double precision,
  ask_price_3 double precision, ask_qty_3 double precision,
  ask_price_4 double precision, ask_qty_4 double precision,
  ask_price_5 double precision, ask_qty_5 double precision,
  total_buy_qty   double precision,
  total_sell_qty  double precision,
  traded_volume   double precision,
  impact_cost     double precision,
  cas_status      boolean,
  PRIMARY KEY (symbol, observed_at)
);
