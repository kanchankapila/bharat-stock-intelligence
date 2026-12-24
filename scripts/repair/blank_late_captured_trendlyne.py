"""AF-20261223-42: blank Trendlyne values on technical_signals that were captured after the row's session.

The fetchers dated a live capture by the newest stock_ohlcv day, so a slice that ran during session T+1 wrote
T+1's figures onto T's row. A stored value is blanked only when it equals the raw row that was captured from
T+1's 09:00 pre-open onwards, so a value written in time, or by another source, is left alone. The raw tables
keep their rows: fetched_at already shows when each was captured.

Not covered: values from the same slices that no raw table holds under the same key (P/E, EPS growth, analyst
and shareholding columns), and copies densify_feature_matrix carried to later rows.

    python scripts/repair/blank_late_captured_trendlyne.py                 # dry-run
    python scripts/repair/blank_late_captured_trendlyne.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

ADV = {"ma_bull_frac": "r.ma_bull::real / NULLIF(r.ma_bull + r.ma_bear, 0)", "osc_bull_frac": "r.osc_bull::real / NULLIF(r.osc_bull + r.osc_bear, 0)",
       "adx_tl": "r.adx", "atr_pct_tl": "r.atr / NULLIF(r.current_price, 0) * 100", "mfi_tl": "r.mfi", "pivot_dist_pct_tl": "r.pivot_dist_pct",
       "delivery_avg_1m_tl": "r.delivery_pct_1m", "beta_1y_tl": "r.beta_1y", "ret_1m_tl": "r.ret_1m", "ret_3m_tl": "r.ret_3m",
       "ret_6m_tl": "r.ret_6m", "ret_1y_tl": "r.ret_1y"}
DVM = {"dvm_durability": "r.d_score", "dvm_valuation": "r.v_score", "dvm_momentum": "r.m_score"}
PRICE = {"tl_vs_nifty_1m": "r.alpha_nifty_1m", "tl_vs_nifty_3m": "r.alpha_nifty_3m", "tl_vs_nifty_6m": "r.alpha_nifty_6m",
         "tl_vs_ind_1m": "r.alpha_ind_1m", "tl_vs_ind_3m": "r.alpha_ind_3m",
         "tl_dist_3m_high_pct": "r.dist_3m_high_pct", "tl_dist_3m_low_pct": "r.dist_3m_low_pct"}

# s: one row per session d with the session after it, nd.
SESSIONS = ("(SELECT d, lead(d) OVER (ORDER BY d) AS nd FROM "
            "(SELECT DISTINCT date::date AS d FROM stock_ohlcv WHERE date >= '2026-06-01') z) s")
CAPTURED = "(r.fetched_at::timestamptz AT TIME ZONE 'Asia/Kolkata')"


def _same(col: str, raw: str) -> str:
    # Stored values were rounded to 4 decimals on the way in, and REAL keeps about 7 digits.
    return f"abs(ts.{col} - ({raw})) <= 0.0002 + 1e-6 * abs({raw})"


def op(label: str, raw_table: str, cols: dict, raw_day: str) -> Op:
    """raw_day 'd': the raw row carries the wrong day itself. 'nd': it is dated correctly, only the copy is wrong."""
    match = {c: _same(c, r) for c, r in cols.items()}
    if raw_day == "nd":  # the key alone does not tie the copy to this capture, so every column must agree
        every = " AND ".join(f"(ts.{c} IS NULL AND ({r}) IS NULL OR COALESCE({match[c]}, false))" for c, r in cols.items())
        some = " OR ".join(f"ts.{c} IS NOT NULL" for c in cols)
        where_match, sets = f"({every}) AND ({some})", ", ".join(f"{c} = NULL" for c in cols)
    else:
        where_match = "(" + " OR ".join(match.values()) + ")"
        sets = ", ".join(f"{c} = CASE WHEN {m} THEN NULL ELSE ts.{c} END" for c, m in match.items())
    body = (f"{raw_table} r JOIN {SESSIONS} ON r.date::date = s.{raw_day} WHERE s.nd IS NOT NULL AND ts.symbol = r.symbol "
            f"AND ts.date = s.d AND {CAPTURED} >= s.nd + interval '9 hours' AND {where_match}")
    return Op(label, "update", f"SELECT count(*) FROM technical_signals ts, {body}",
              f"UPDATE technical_signals ts SET {sets} FROM {body}")


def plan(conn):
    return [op("technicals", "trendlyne_adv_tech_daily", ADV, "d"),
            op("quality scores", "trendlyne_dvm_scores", DVM, "d"),
            op("relative returns", "trendlyne_price_analysis", PRICE, "nd")], []


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__).parse_args(argv), conn, plan)


if __name__ == "__main__":
    raise SystemExit(main())
