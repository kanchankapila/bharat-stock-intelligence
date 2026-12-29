"""AF-20261229-12: put stored values on the meaning their column claims, as the fixed fetchers now write them.

- shareholdings that add up to more than the company (the vendor summed several quarters): blanked in technical_signals,
  the matching row of stock_mf_holdings removed, so the last good quarter is read again;
- net_npa_pct: the gross ratio stored under the net name, replaced by net_npa_to_advances;
- iv_hv_ratio: implied over realised volatility, both in percent a year, instead of IV rank over volatility (AF-20261225-05);
- vendor "not scored" codes (-99,999 and the like) in the ext_t80_* and ext_mojo_* columns: blanked.

    python scripts/repair/repair_field_meanings.py            # dry-run
    ... --apply --dump-path <file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

BAD = "(COALESCE(ext_fii_holding_pct, 0) + COALESCE(ext_dii_holding_pct, 0) + COALESCE(promoter_pct, 0) > 101 AND date >= '2026-07-01')"
# On 2026-10-22 the vendor's figures were doubled for 190 stocks, not all of them past 100%.
DOUBLED = ("date = '2026-10-22' AND ext_fii_holding_pct > 1.8 * (SELECT p.ext_fii_holding_pct FROM technical_signals p "
           "WHERE p.symbol = technical_signals.symbol AND p.date = '2026-10-21') AND ext_fii_holding_pct > 1")
# The same payload feeds both stores; the tripled row is far above the quarter before it.
MF_BAD = ("date >= '2026-11-01' AND symbol IN (SELECT symbol FROM technical_signals WHERE " + BAD + ") AND mf_holding_pct > 1.5 * COALESCE("
          "(SELECT p.mf_holding_pct FROM stock_mf_holdings p WHERE p.symbol = stock_mf_holdings.symbol AND p.date < '2026-11-01' "
          "ORDER BY p.date DESC LIMIT 1), 0)")
RATIO = "CASE WHEN atm_iv > 0 AND atm_iv <> 'NaN' AND hv_20d > 0 AND hv_20d <> 'NaN' THEN round((atm_iv * 100 / hv_20d)::numeric, 4)::float8 END"
CODES = ("ext_t80_tech_score", "ext_t80_quality_rank", "ext_t80_valuation_rank", "ext_t80_financial_pts",
         "ext_mojo_quality_rank", "ext_mojo_valuation_rank", "ext_mojo_financial_pts")


def plan(conn):
    def op(label, verb, table, where, sets):
        return Op(label, verb, f"SELECT count(*) FROM {table} WHERE {where}", f"UPDATE {table} SET {sets} WHERE {where}")
    ts = "technical_signals"
    mf = f"symbol IN (SELECT symbol FROM stock_mf_holdings WHERE {MF_BAD}) AND date >= '2026-11-20' AND mf_holding_pct IS NOT NULL"
    return [
        op("mutual fund holding", "blank", ts, mf, "mf_holding_pct = NULL, mf_chg_vs_prev = NULL"),
        Op("stock_mf_holdings tripled", "remove", f"SELECT count(*) FROM stock_mf_holdings WHERE {MF_BAD}",
           f"DELETE FROM stock_mf_holdings WHERE {MF_BAD}"),
        op("institution holdings", "blank", ts, f"({BAD} OR ({DOUBLED}))",
           "ext_fii_holding_pct = NULL, ext_dii_holding_pct = NULL, ext_fii_qoq_chg = NULL, ext_dii_qoq_chg = NULL"),
        *[op(f"net NPA in {t}", "correct", t, "net_npa_pct IS DISTINCT FROM net_npa_to_advances", "net_npa_pct = net_npa_to_advances")
          for t in (ts, "tl_financial_quality")],
        op("iv_hv_ratio", "correct", ts, f"iv_hv_ratio IS DISTINCT FROM ({RATIO})", f"iv_hv_ratio = {RATIO}"),
        *[op(c, "blank", ts, f"abs({c}) >= 90000", f"{c} = NULL") for c in CODES],
    ], []


if __name__ == "__main__":
    raise SystemExit(run(parser(__doc__).parse_args(), None, plan))
