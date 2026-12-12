-- Trendlyne sector / industry / index map, 2026-12-12 (AF-20261212-10, owner asked for the daily capture).
-- Source: trendlyne.com/equity/api/sector-industry-analysis/overall/<period>-changeP/ (one call returns the 127
-- industries, 29 sectors and 204 indices with cap-weighted returns for every period, valuation and earnings growth;
-- the period in the URL only picks which period the advances/declines columns describe) and
-- trendlyne.com/equity/api/market-constituents/<sector|industry>/<id>/ (every member with ISIN and NSE/BSE code).
-- The API is a snapshot with no history, so history starts the first day this is captured.
--
-- tl_sector_snapshots: one row per (snapshot_date, level, tl_id). snapshot_date is the DATE the vendor's own data
-- carries (the index sparkline's last timestamp), not the wall clock, so a Saturday or holiday run rewrites the last
-- session's row with identical values instead of creating a fake day. Returns are percent, cap-weighted by Trendlyne.
-- tl_sector_members: one row per (snapshot_date, level, tl_id, isin), refreshed in slices (the WAF allowance is a
-- request count), so a member list is as old as its own snapshot_date. symbol is OUR nse_stocks symbol resolved from
-- the ISIN (NULL for BSE-only and SME names we do not list); nse_code is Trendlyne's own code and is never a join key.

CREATE TABLE IF NOT EXISTS tl_sector_snapshots (
  snapshot_date DATE NOT NULL,
  level         TEXT NOT NULL CHECK (level IN ('sector', 'industry', 'index')),
  tl_id         BIGINT NOT NULL,
  name          TEXT NOT NULL,
  parent_sector TEXT,
  nse_code      TEXT,
  companies_count INTEGER,
  chg_1d        DOUBLE PRECISION,
  chg_1w        DOUBLE PRECISION,
  chg_1m        DOUBLE PRECISION,
  chg_3m        DOUBLE PRECISION,
  chg_6m        DOUBLE PRECISION,
  chg_1y        DOUBLE PRECISION,
  chg_3y        DOUBLE PRECISION,
  chg_5y        DOUBLE PRECISION,
  chg_10y       DOUBLE PRECISION,
  adv_1d INTEGER, dec_1d INTEGER,
  adv_1w INTEGER, dec_1w INTEGER,
  adv_1m INTEGER, dec_1m INTEGER,
  adv_3m INTEGER, dec_3m INTEGER,
  adv_1y INTEGER, dec_1y INTEGER,
  score         DOUBLE PRECISION,
  pe            DOUBLE PRECISION,
  peg           DOUBLE PRECISION,
  pb            DOUBLE PRECISION,
  roe           DOUBLE PRECISION,
  roa           DOUBLE PRECISION,
  div_yield     DOUBLE PRECISION,
  sales_yoy     DOUBLE PRECISION,
  profit_yoy    DOUBLE PRECISION,
  sales_qoq     DOUBLE PRECISION,
  profit_qoq    DOUBLE PRECISION,
  price         DOUBLE PRECISION,
  eps           DOUBLE PRECISION,
  high_52w      DOUBLE PRECISION,
  low_52w       DOUBLE PRECISION,
  data_asof     TIMESTAMPTZ,
  fetched_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (snapshot_date, level, tl_id)
);
CREATE INDEX IF NOT EXISTS tl_sector_snapshots_level_idx ON tl_sector_snapshots (level, tl_id, snapshot_date);

CREATE TABLE IF NOT EXISTS tl_sector_members (
  snapshot_date DATE NOT NULL,
  level         TEXT NOT NULL CHECK (level IN ('sector', 'industry')),
  tl_id         BIGINT NOT NULL,
  isin          TEXT NOT NULL,
  symbol        TEXT,
  nse_code      TEXT,
  bse_code      TEXT,
  tl_stock_id   BIGINT,
  name          TEXT,
  mcap_cr       DOUBLE PRECISION,
  price         DOUBLE PRECISION,
  pe_ttm        DOUBLE PRECISION,
  peg_ttm       DOUBLE PRECISION,
  roe           DOUBLE PRECISION,
  roa           DOUBLE PRECISION,
  piotroski     DOUBLE PRECISION,
  sales_yoy_q   DOUBLE PRECISION,
  profit_yoy_q  DOUBLE PRECISION,
  profit_yoy_a  DOUBLE PRECISION,
  div_yield     DOUBLE PRECISION,
  durability    DOUBLE PRECISION,
  valuation     DOUBLE PRECISION,
  momentum      DOUBLE PRECISION,
  fetched_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (snapshot_date, level, tl_id, isin)
);
CREATE INDEX IF NOT EXISTS tl_sector_members_symbol_idx ON tl_sector_members (symbol, snapshot_date);
CREATE INDEX IF NOT EXISTS tl_sector_members_group_idx ON tl_sector_members (level, tl_id, snapshot_date);
