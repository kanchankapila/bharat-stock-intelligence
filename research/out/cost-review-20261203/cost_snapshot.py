"""Cost map + cost-penalty size multiplier for the latest ranker run, computed the way unified_ranker does.
Usage: cost_snapshot.py OUT.csv   (run once on the old code, once on the new). Read-only."""
import sys
from pathlib import Path
import pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "src" / "server"))
import inspect
import indian_market_costs as m
from db_compat import connect
from unified_ranker import apply_cost_penalty

c = connect(); c.execute("SET default_transaction_read_only = on"); c.execute("SET statement_timeout = '300s'")
rows = c.execute("""
    WITH u AS (SELECT symbol, timeframe, est_cost_bps, position_size_pct FROM unified_recommendations
               WHERE computed_at = (SELECT MAX(computed_at) FROM unified_recommendations))
    SELECT u.symbol, u.timeframe, u.est_cost_bps, u.position_size_pct, ts.cmp,
           COALESCE((SELECT AVG(close*volume) FROM stock_ohlcv so WHERE so.symbol=u.symbol AND so.date >= CURRENT_DATE-20), 0) adt,
           (SELECT cs.atr FROM confluence_signals cs WHERE cs.symbol=u.symbol AND cs.atr IS NOT NULL
             AND cs.computed_at >= NOW() - INTERVAL '30 days' ORDER BY cs.computed_at DESC LIMIT 1) atr
    FROM u LEFT JOIN technical_signals ts ON ts.symbol=u.symbol
      AND ts.date=(SELECT MAX(date) FROM technical_signals t2 WHERE t2.symbol=u.symbol)""").fetchall()
d = pd.DataFrame([dict(r) for r in rows])
for k in ("cmp", "adt", "atr", "est_cost_bps", "position_size_pct"): d[k] = pd.to_numeric(d[k], errors="coerce")
takes_adt = "adt" in inspect.signature(m.round_trip_cost_bps).parameters
def cost(r):
    cmp = r.cmp if r.cmp == r.cmp and r.cmp else 0.0
    atr = r.atr if r.atr == r.atr and r.atr else cmp * 0.02
    kw = dict(notional=1_000_000.0, asset_class="equity", trade_type=m.equity_trade_type_for_timeframe(r.timeframe),
              participation_rate=m.participation_from_adt(r.adt, 1_000_000.0),
              volatility_pct=(atr / cmp * 100.0) if cmp > 0 else 2.0)
    if takes_adt: kw["adt"] = r.adt
    return m.round_trip_cost_bps(**kw)
d["cost"] = d.apply(cost, axis=1)
d["size_mult"] = d.symbol.map(apply_cost_penalty({s: 1.0 for s in d.symbol}, dict(zip(d.symbol, d.cost))))
d.to_csv(sys.argv[1], index=False)
print(f"{len(d)} rows, adt-aware={takes_adt}; cost bps median {d.cost.median()*1e4:.1f}; "
      f"stored est_cost_bps median {d.est_cost_bps.median():.1f} (recomputation check)")
