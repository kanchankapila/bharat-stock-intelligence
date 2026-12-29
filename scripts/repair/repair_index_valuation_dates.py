"""AF-20261229-14: index_valuation rows that MoneyControl's fetch dated to a holiday or a day late.

NSE's own daily figures (alpha.index_daily, from 2021) replace the NSE indices' P/E, P/B and dividend yield, and fill the
dividend yield that was never stored; 19 indices MoneyControl has no ratios for get their rows. On weekdays without a session, the ratios are blanked for every index: they repeat
the session before, with P/B cut to one decimal. BSE dividend yields stay as stored (no official copy here).

    python scripts/repair/repair_index_valuation_dates.py            # dry-run
    ... --apply --dump-path <file>
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402  (also puts src/server on the path)
from db_compat import executemany_batched  # noqa: E402

SOURCE = "SELECT index_name, trade_date, pe, pb, div_yield FROM alpha.index_daily WHERE pe IS NOT NULL"
DIFFERS = "(v.pe, v.pb, v.div_yield) IS DISTINCT FROM (o.pe, coalesce(o.pb, v.pb), coalesce(o.dy, v.div_yield))"
JOIN = f"o.index_name = v.index_name AND o.d = v.date AND {DIFFERS}"
# A date without a session: no index of the official file has it, between the file's first and last date.
NO_SESSION = ("v.date BETWEEN (SELECT min(d) FROM _official) AND (SELECT max(d) FROM _official) "
              "AND v.date NOT IN (SELECT d FROM _official) "
              "AND v.date NOT IN (SELECT date FROM stock_ohlcv WHERE symbol = 'RELIANCE' AND date >= '2021-01-01') "
              "AND coalesce(v.pe, v.pb, v.div_yield, v.eps) IS NOT NULL")


def official_rows():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    from datamap_extract import connect
    from nifty_pe_fetcher import nse_index_name
    cur = connect(50, "bharat_alpha").cursor()
    cur.execute(SOURCE)
    return [(nse_index_name(r[0]), r[1], *(float(x) if x is not None else None for x in r[2:])) for r in cur.fetchall()]


def plan(conn, rows=None):
    conn.execute("CREATE TEMP TABLE _official (index_name text, d date, pe real, pb real, dy real, PRIMARY KEY (index_name, d))")
    ours = {r[0] for r in conn.execute("SELECT DISTINCT index_name FROM index_provider_map WHERE provider = 'mc_pe'").fetchall()}
    executemany_batched(conn, "INSERT INTO _official VALUES (?, ?, ?, ?, ?) ON CONFLICT DO NOTHING",
                        [r for r in rows or official_rows() if r[0] in ours])
    conn.execute("ANALYZE _official")
    missing = ("FROM _official o WHERE NOT EXISTS (SELECT 1 FROM index_valuation v WHERE v.index_name = o.index_name AND v.date = o.d)")
    return [
        Op("index_valuation, official figures", "correct", f"SELECT count(*) FROM index_valuation v JOIN _official o ON {JOIN}",
           "UPDATE index_valuation v SET pe = o.pe, pb = coalesce(o.pb, v.pb), div_yield = coalesce(o.dy, v.div_yield) "
           f"FROM _official o WHERE {JOIN}"),
        Op("index_valuation, days never stored", "insert", f"SELECT count(*) {missing}",
           "INSERT INTO index_valuation (index_name, date, pe, pb, div_yield, fetched_at) "
           f"SELECT o.index_name, o.d, o.pe, o.pb, o.dy, now()::text {missing}"),
        Op("index_valuation, no session that day", "blank", f"SELECT count(*) FROM index_valuation v WHERE {NO_SESSION}",
           f"UPDATE index_valuation v SET pe = NULL, pb = NULL, div_yield = NULL, eps = NULL WHERE {NO_SESSION}"),
    ], []


if __name__ == "__main__":
    raise SystemExit(run(parser(__doc__).parse_args(), None, plan))
