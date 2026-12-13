-- market_semantics/semantic_layer.sql
-- Semantic layer over bharat_intel (PostgreSQL + TimescaleDB 2.30). IDEMPOTENT.
-- Shipped as migrations/20261213130000_semantic-layer-views.sql, which must stay byte-identical to this file.
--
-- What this is: views over the existing tables, in a new `semantic` schema, with explicit units, IST dates and
-- the guardrails an agent keeps getting wrong (suspect bars, price basis, series, lots vs shares, ban dates).
-- What it is not: a second copy of data, a ranking or a signal. Ranking stays in unified_recommendations.
--
-- Facts this file rests on (all read from the live catalog 2026-12-13, see data_dictionary.yaml):
--   * No tick, order-book or 1-minute table exists. intraday_ohlcv holds interval='15m' only (~1 year).
--   * stock_ohlcv.date is the IST trading DATE; intraday_ohlcv.datetime is TIMESTAMPTZ (UTC) = bar START.
--   * Prices are rupees. Volumes are shares. OI in so_option_chain / futures tables is SHARES (NSE publishes lots).
--   * market_identifier ticker rows carry NO usable rename order (old and new ticker both valid_to NULL), so a
--     point-in-time symbol timeline is NOT derivable here: see TODO in semantic.symbol_alias.
--   * ohlcv_adjustment_factors contains FUTURE ex_dates (announced, not yet effective): always bound by today.
--
-- Apply: npm run migrate:up. Sections 1-5 are plain views (no storage, no locks on hypertables).
-- Section 6 (continuous aggregates) stays commented out: it creates background refresh work on a compressed
-- hypertable and could not be dry-run.

CREATE SCHEMA IF NOT EXISTS semantic;
COMMENT ON SCHEMA semantic IS 'Agent-facing views over bharat_intel. Read market_semantics/semantic_metrics.yaml first.';

-- ---------------------------------------------------------------------------------------------------------
-- 1. INSTRUMENT MASTER (Company/ISIN -> NSE listing -> F&O attributes)
-- ---------------------------------------------------------------------------------------------------------
-- @view semantic.instrument_master
CREATE OR REPLACE VIEW semantic.instrument_master AS
SELECT i.instrument_id,
       i.isin,
       i.name,
       i.instrument_type,
       i.identity_basis,
       i.confidence                       AS identity_confidence,
       l.symbol                           AS nse_symbol,
       l.status                           AS listing_status,        -- active | inactive | delisted
       (l.status = 'active')              AS is_primary_listing,    -- 21 instruments carry an old+new ticker row: filter this
       l.listed_from,
       l.listed_to,
       s.sector,
       s.industry,
       (s.fno_eligible = 1)               AS is_fno,
       s.lot_size                         AS fno_lot_size,          -- CURRENT lot only; NULL when not F&O
       (s.is_nifty50 = 1)                 AS in_nifty50,
       (s.is_nifty100 = 1)                AS in_nifty100,
       (s.is_nifty200 = 1)                AS in_nifty200,
       (s.is_midcap150 = 1)               AS in_midcap150,
       (s.is_smallcap250 = 1)             AS in_smallcap250,
       (s.is_asm = 1)                     AS under_asm,
       s.gsm_stage,
       bse.identifier_value               AS bse_scrip_code
FROM market_instrument i
JOIN market_listing l
  ON l.instrument_id = i.instrument_id AND l.exchange = 'NSE' AND l.market_segment = 'equity'
LEFT JOIN nse_stocks s ON s.symbol = l.symbol
LEFT JOIN LATERAL (
    SELECT x.identifier_value
    FROM market_identifier x
    WHERE x.instrument_id = i.instrument_id
      AND x.provider = 'bse' AND x.scheme = 'scrip_code'
      AND x.mapping_status = 'verified' AND x.valid_to IS NULL
    ORDER BY x.identifier_id DESC LIMIT 1
) bse ON true
WHERE i.valid_to IS NULL;
COMMENT ON VIEW semantic.instrument_master IS
  'One row per NSE listing (2,610), NOT per instrument: renamed companies have an old inactive/delisted ticker row beside the active one (LARSEN/LT), so filter is_primary_listing for one row per company. Key: instrument_id / isin / nse_symbol. No BSE listing rows and no F&O contract rows exist upstream; bse_scrip_code is a verified vendor mapping only.';

-- @view semantic.symbol_alias
-- The EXISTS drops 40 orphan instruments (no listing: provisional or pre-split ISIN) that carry the same ticker and would double every bar.
CREATE OR REPLACE VIEW semantic.symbol_alias AS
SELECT x.instrument_id,
       i.isin,
       x.identifier_value                 AS nse_symbol,
       EXISTS (SELECT 1 FROM market_listing l
               WHERE l.instrument_id = x.instrument_id AND l.exchange = 'NSE'
                 AND l.symbol = x.identifier_value AND l.status = 'active') AS is_current_listing_symbol
FROM market_identifier x
JOIN market_instrument i ON i.instrument_id = x.instrument_id
WHERE x.provider = 'nse' AND x.scheme = 'ticker' AND x.mapping_status = 'verified'
  AND EXISTS (SELECT 1 FROM market_listing l2 WHERE l2.instrument_id = x.instrument_id AND l2.exchange = 'NSE');
COMMENT ON VIEW semantic.symbol_alias IS
  'All NSE tickers ever mapped to an instrument (21 instruments have more than one). TODO: no effective date per ticker is stored (valid_from is the ingest date), so this cannot answer "what was the ticker on date D". Backfill from NSE symbolchange.csv (nsearchives.nseindia.com/content/equities/symbolchange.csv).';

-- ---------------------------------------------------------------------------------------------------------
-- 2. EQUITY DAILY (cash segment, EQ-series semantics, delivery, VWAP, price basis)
-- ---------------------------------------------------------------------------------------------------------
-- Session phase for any timestamp. Rules are NSE cash-equity hours; see ontology.yaml for verification state.
-- ponytail: no F&O-specific 15:15 continuous cutoff (effective 2026-08-03, secondary source only) and no
-- date-effective closing-auction window: add once the NSE circular is confirmed by the owner.
-- @function semantic.session_phase
CREATE OR REPLACE FUNCTION semantic.session_phase(ts timestamptz)
RETURNS text LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT CASE
    WHEN (ts AT TIME ZONE 'Asia/Kolkata')::time <  time '09:00' THEN 'CLOSED'
    WHEN (ts AT TIME ZONE 'Asia/Kolkata')::time <  time '09:15' THEN 'PRE_OPEN'           -- order entry 09:00-09:08, matching to 09:12, buffer to 09:15
    WHEN (ts AT TIME ZONE 'Asia/Kolkata')::time <  time '15:30' THEN 'CONTINUOUS'
    WHEN (ts AT TIME ZONE 'Asia/Kolkata')::time <  time '15:40' THEN 'CLOSING_AUCTION'    -- UNVERIFIED: secondary source, effective 2026-12-07
    ELSE 'CLOSED' END
$$;

-- @view semantic.equity_daily
CREATE OR REPLACE VIEW semantic.equity_daily AS
SELECT o.symbol,
       m.instrument_id,
       m.isin,
       o.date                                         AS session_date,       -- IST trading date
       o.open, o.high, o.low, o.close,                                       -- rupees, as STORED (basis below)
       o.volume                                       AS volume_shares,
       o.adjustment_basis                             AS price_basis_label,  -- label of last write, NOT a guarantee
       u.close                                        AS close_raw_nse,      -- unadjusted NSE bhavcopy, series EQ
       o.close / NULLIF(u.close, 0)                   AS stored_over_raw,    -- 1.0 = unadjusted; <1 = split/bonus applied
       (abs(o.close / NULLIF(u.close, 0) - 1) > 0.001) AS is_price_adjusted,
       u.turnover_lacs * 100000.0 / NULLIF(u.volume, 0) AS vwap_daily,       -- = NSE avg_price; Rs lakh -> Rs
       u.num_trades,
       d.delivery_qty,
       d.traded_qty                                   AS delivery_traded_qty,
       100.0 * d.delivery_qty / NULLIF(d.traded_qty, 0) AS delivery_pct,     -- percent 0-100, T+1 published
       adj.cum_factor                                 AS split_factor_to_today,
       u.close * adj.cum_factor                       AS close_split_adjusted_recomputed
FROM stock_ohlcv o
LEFT JOIN semantic.symbol_alias m ON m.nse_symbol = o.symbol
LEFT JOIN nse_universe_history u ON u.symbol = o.symbol AND u.date = o.date AND u.series = 'EQ'
LEFT JOIN stock_delivery_data d ON d.symbol = o.symbol AND d.date = o.date
LEFT JOIN LATERAL (
    SELECT COALESCE(exp(sum(ln(GREATEST(f.factor, 1e-9)))), 1.0) AS cum_factor
    FROM ohlcv_adjustment_factors f
    WHERE f.symbol = o.symbol AND f.ex_date > o.date AND f.ex_date <= CURRENT_DATE   -- never future-dated rows
) adj ON true
WHERE o.is_suspect = 0;
COMMENT ON VIEW semantic.equity_daily IS
  'Daily bars, suspect rows removed. ALWAYS filter symbol and a date range (it joins four tables). adjusted_close TODO: dividends are not in ohlcv_adjustment_factors, so close_split_adjusted_recomputed is split/bonus-only and disagrees with stored close where the stored series is dividend-adjusted (rows labelled split_dividend) or where a factor row is wrong (NSE/TEJ are the authority).';

-- ---------------------------------------------------------------------------------------------------------
-- 3. EQUITY INTRADAY 15m (IST, session flag)
-- ---------------------------------------------------------------------------------------------------------
-- @view semantic.equity_intraday_15m
CREATE OR REPLACE VIEW semantic.equity_intraday_15m AS
SELECT b.symbol,
       b.datetime                                     AS bar_start_utc,
       b.datetime AT TIME ZONE 'Asia/Kolkata'         AS bar_start_ist,      -- naive IST wall clock, display only
       (b.datetime AT TIME ZONE 'Asia/Kolkata')::date AS session_date,
       semantic.session_phase(b.datetime)             AS session_phase,
       b.open, b.high, b.low, b.close,
       b.volume                                       AS volume_shares,
       (b.volume = 0)                                 AS is_no_trade_bar,    -- OHLC are the carried close: not a trade
       b.vwap                                         AS session_vwap_at_bar -- SESSION-cumulative, never average it
FROM intraday_ohlcv b
WHERE b."interval" = '15m';
COMMENT ON VIEW semantic.equity_intraday_15m IS
  'Only 15m exists. Bars start 09:15..15:15 IST plus a mostly zero-volume 15:30 bar. Filter symbol and datetime range (compressed hypertable).';

-- ---------------------------------------------------------------------------------------------------------
-- 4. F&O: futures, option chain, PCR, ban
-- ---------------------------------------------------------------------------------------------------------
-- @view semantic.futures_daily
CREATE OR REPLACE VIEW semantic.futures_daily AS
SELECT f.symbol                                       AS underlying,
       f.trade_date,
       f.expiry,
       f.instrument,                                                         -- STK | IDX
       f.expiry_rank,                                                        -- 1 = near month
       f.is_expiry_day,
       f.close, f.settle,
       f.contracts_traded,
       f.open_interest                                AS open_interest_shares,
       f.oi_change                                    AS oi_change_shares,
       f.open_interest - lag(f.open_interest) OVER w  AS oi_change_derived_shares,  -- cross-check of the vendor oi_change
       100.0 * (f.open_interest - lag(f.open_interest) OVER w)
             / NULLIF(lag(f.open_interest) OVER w, 0) AS oi_change_pct
FROM stock_futures_eod_history f
WINDOW w AS (PARTITION BY f.symbol, f.expiry ORDER BY f.trade_date);
COMMENT ON VIEW semantic.futures_daily IS
  'One row per futures contract per session. Filter underlying + trade_date first: the lag() window runs over everything you do not filter. Lots: divide by nse_stocks.lot_size (current lot only).';

-- @view semantic.option_chain
CREATE OR REPLACE VIEW semantic.option_chain AS
SELECT c.symbol                                       AS underlying,
       c.date                                         AS trade_date,
       c.expiry::date                                 AS expiry,
       c.strike,
       c.ce_price, c.ce_volume, c.ce_oi                AS ce_oi_shares, c.ce_iv, c.ce_delta, c.ce_buildup,
       c.pe_price, c.pe_volume, c.pe_oi                AS pe_oi_shares, c.pe_iv, c.pe_delta, c.pe_buildup
FROM so_option_chain c;
COMMENT ON VIEW semantic.option_chain IS
  'Strike grid. OI in SHARES. Greeks/IV are 0 or NULL on fallback-sourced intraday rows: treat 0 as missing.';

-- pcr_oi = total put OI / total call OI (open interest, not volume). Per expiry and across all expiries.
-- @view semantic.pcr_oi_daily
CREATE OR REPLACE VIEW semantic.pcr_oi_daily AS
SELECT c.symbol                                       AS underlying,
       c.date                                         AS trade_date,
       c.expiry::date                                 AS expiry,
       sum(c.pe_oi)                                   AS put_oi_shares,
       sum(c.ce_oi)                                   AS call_oi_shares,
       sum(c.pe_oi) / NULLIF(sum(c.ce_oi), 0)         AS pcr_oi,
       sum(c.pe_volume) / NULLIF(sum(c.ce_volume), 0) AS pcr_volume
FROM so_option_chain c
GROUP BY c.symbol, c.date, c.expiry;
COMMENT ON VIEW semantic.pcr_oi_daily IS
  'PCR over the STORED strike window only (a vendor window can miss deep strikes): compare with nt_index_pcr_ts for index-level PCR.';

-- @view semantic.fno_ban_current
CREATE OR REPLACE VIEW semantic.fno_ban_current AS
SELECT b.symbol,
       b.trade_date                                   AS ban_effective_session,
       s.mwpl                                         AS mwpl_utilisation_pct_latest
FROM nse_fo_ban_list b
LEFT JOIN LATERAL (
    SELECT mwpl FROM so_stock_oi_summary x WHERE x.symbol = b.symbol ORDER BY x.date DESC LIMIT 1
) s ON true
WHERE b.trade_date = (SELECT max(trade_date) FROM nse_fo_ban_list);
COMMENT ON VIEW semantic.fno_ban_current IS
  'Symbols banned for the latest published session (NO new F&O positions; closing/reducing allowed). trade_date is the effective session, published the prior evening. Ban entry >95% MWPL, exit <=80%.';

-- @function semantic.is_fno_banned
CREATE OR REPLACE FUNCTION semantic.is_fno_banned(sym text, on_date date)
RETURNS boolean LANGUAGE sql STABLE AS $$
  SELECT EXISTS (SELECT 1 FROM nse_fo_ban_list WHERE symbol = sym AND trade_date = on_date)
$$;

-- ---------------------------------------------------------------------------------------------------------
-- 5. TRADING CALENDAR
-- ---------------------------------------------------------------------------------------------------------
-- @view semantic.trading_day
CREATE OR REPLACE VIEW semantic.trading_day AS
SELECT d::date AS session_date
FROM generate_series(DATE '2021-01-01', CURRENT_DATE + 30, INTERVAL '1 day') d
WHERE extract(isodow FROM d) < 6
  AND NOT EXISTS (SELECT 1 FROM market_holidays h WHERE h.date = d::date AND h.exchange = 'NSE');
COMMENT ON VIEW semantic.trading_day IS
  'Mon-Fri minus published holidays. TODO: market_holidays has no 2027 list and special Saturday sessions are not stored; only NSE rows exist (no BSE calendar).';

-- ---------------------------------------------------------------------------------------------------------
-- 6. CONTINUOUS AGGREGATES (PROPOSED, NOT ACTIVE)
-- ---------------------------------------------------------------------------------------------------------
-- Only intraday_ohlcv qualifies (15m). 5m cannot be built: no finer data exists. Uncomment after a dry run on a
-- scratch database; TimescaleDB 2.30 must accept the timezone+origin form of time_bucket in a cagg.
-- The vendor vwap column is session-cumulative, so the bucket VWAP is exposed two ways: the session VWAP at
-- bucket close (exact) and a typical-price proxy (approximation: the table stores no turnover).
--
-- CREATE MATERIALIZED VIEW semantic.intraday_1h_ist
-- WITH (timescaledb.continuous) AS
-- SELECT symbol,
--        time_bucket(INTERVAL '1 hour', datetime, 'Asia/Kolkata', origin => TIMESTAMPTZ '2000-01-03 09:15:00+05:30') AS bucket_start,
--        first(open, datetime)  AS open,
--        max(high)              AS high,
--        min(low)               AS low,
--        last(close, datetime)  AS close,
--        sum(volume)            AS volume_shares,
--        last(vwap, datetime)   AS session_vwap_at_close,
--        sum(((high + low + close) / 3.0) * volume) / NULLIF(sum(volume), 0) AS vwap_typical_proxy
-- FROM intraday_ohlcv
-- WHERE "interval" = '15m'
-- GROUP BY symbol, bucket_start
-- WITH NO DATA;
-- SELECT add_continuous_aggregate_policy('semantic.intraday_1h_ist',
--        start_offset => INTERVAL '3 days', end_offset => INTERVAL '15 minutes', schedule_interval => INTERVAL '1 hour');
--
-- Daily candles already exist as stock_ohlcv (NSE bhavcopy) and are authoritative: do NOT cagg a daily bar from
-- 15m, it would disagree on volume and the opening/closing prices.
