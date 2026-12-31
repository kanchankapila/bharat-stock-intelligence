-- Up Migration
--
-- AF-20261230-41: dividend yield from the dividends a company paid in the last 12 months, regular and special apart.
-- Yahoo's figure leaves specials out of some stocks and Trendlyne's ignores splits. Amounts are moved to today's share
-- basis with the stored split and bonus factors. A bhavcopy factor above 1 is a listing day, not a consolidation.
-- regular_pct is NULL when our record says over 15% and Yahoo says less than half of it: four small stocks on 2027-01-01,
-- where the recorded amount is not believable. A stock absent from the view has no corporate-action history here.
CREATE OR REPLACE VIEW v_dividend_yield AS
WITH paid AS (
  SELECT DISTINCT h.symbol, h.record_date, h.amount,
         h.detail LIKE '%"dividend_type": "Special"%' AS special
    FROM stock_corporate_action_history h
   WHERE h.action_type = 'dividend' AND h.amount > 0
     AND h.record_date > CURRENT_DATE - 365 AND h.record_date <= CURRENT_DATE
), per_share AS (
  SELECT p.symbol,
         COALESCE(SUM(p.amount * k.factor) FILTER (WHERE p.special IS NOT TRUE), 0) AS regular_rs,
         COALESCE(SUM(p.amount * k.factor) FILTER (WHERE p.special), 0) AS special_rs
    FROM paid p
   CROSS JOIN LATERAL (
     SELECT COALESCE(EXP(SUM(LN(f.factor))), 1) AS factor
       FROM ohlcv_adjustment_factors f
      WHERE f.symbol = p.symbol AND f.ex_date > p.record_date AND f.factor > 0
        AND (f.factor < 1 OR f.source <> 'bhavcopy_prev_close')) k
   GROUP BY p.symbol
), price AS (
  SELECT DISTINCT ON (symbol) symbol, close
    FROM stock_ohlcv
   WHERE date > CURRENT_DATE - 21 AND close > 0
   ORDER BY symbol, date DESC
), pct AS (
  SELECT s.symbol,
         ROUND((COALESCE(d.regular_rs, 0) / price.close * 100)::numeric, 2)::double precision AS regular_pct,
         ROUND((COALESCE(d.special_rs, 0) / price.close * 100)::numeric, 2)::double precision AS special_pct
    FROM (SELECT DISTINCT symbol FROM stock_corporate_action_history) s
    JOIN price ON price.symbol = s.symbol
    LEFT JOIN per_share d ON d.symbol = s.symbol
)
SELECT pct.symbol,
       CASE WHEN pct.regular_pct > 15 AND COALESCE(f.dividend_yield, 0) < pct.regular_pct / 2 THEN NULL ELSE pct.regular_pct END AS regular_pct,
       pct.special_pct
  FROM pct LEFT JOIN stock_fundamentals f ON f.symbol = pct.symbol;

-- AF-20270101-01: how long the published plan was meant to be held, so each Buy is graded over its own plan.
ALTER TABLE call_attribution ADD COLUMN IF NOT EXISTS timeframe TEXT;

-- Down Migration
ALTER TABLE call_attribution DROP COLUMN IF EXISTS timeframe;
DROP VIEW IF EXISTS v_dividend_yield;
