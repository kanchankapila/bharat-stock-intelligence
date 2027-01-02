"""AF-20270102-09: remove MoneyControl quotes that were stored as the day's quote while the stock traded on.

Three groups, all refused by vendor_check.py since 2027-01-02:

  - the 37 stocks whose quote is frozen today (FROZEN, with the quote's own date): rows after the stock's next session
    that hold the frozen price, or no price at all
  - one unchanged price stored for 20 or more sessions while the exchange closed at three or more different prices.
    Nearly all ended on 2026-11-20, when wrong MoneyControl codes were corrected
  - a price of zero

The copies go too: the same P/E and P/B in trendlyne_pe_history and trendlyne_pb_history, and the same values in
technical_signals.mc_* on that date. A value that differs came from elsewhere and stays.

    python scripts/repair/repair_frozen_mc_quotes.py                 # dry-run
    python scripts/repair/repair_frozen_mc_quotes.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import json
import os
import sys
from bisect import bisect_right
from itertools import groupby

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402

LONG_RUN = 20
LAST_DAY = "2027-01-01"  # the last day a frozen quote was stored; its price is the frozen one
FROZEN = {**dict.fromkeys(
    """ABANSENT ASTAR BENGALASM BI BLIL BTTL COMFINTE DISAQ ELCIDIN EMPOWER GRANDOAK GRAVISSHO HBESD INDPRUD INVPRECQ
    KAMAHOLD KOTIC LAHOTIOV MCCHRLS-B METROGLOBL NATIONSTD NEAGI PIONRINV RRIL SHARDUL SHBAJRG SHRIKRISH TECHNVISN
    THACKER THAKDEV TINNARUBR ZSARACOM""".split(), "2013-12-27"),
    "NOVARTIND": "2018-05-14", "GATECH": "2023-07-10", "NEUEON": "2024-12-02", "AERONEU": "2025-08-21",
    "KRISHNAGVK": "2026-12-16"}
COPIES = {  # technical_signals column: the stored quote's column it was copied from
    "mc_cagr_3y": "cagr_3y", "mc_cagr_5y": "cagr_5y", "mc_cagr_10y": "cagr_10y", "mc_ind_pe": "ind_pe",
    "mc_pe_vs_ind": "pe_vs_ind", "mc_consensus_pe": "consensus_pe", "mc_consensus_pb": "consensus_pb",
    "mc_del_pct_3d": "del_pct_3d", "mc_del_pct_5d": "del_pct_5d", "mc_del_pct_20d": "del_pct_20d",
    "mc_price_cash": "price_cash", "mc_consensus_eps": "consensus_eps", "mc_eps_vs_cons": "eps_vs_cons",
    "mc_pe_fwd_discount": "pe_fwd_discount"}


def wrong_rows(conn) -> list[dict]:
    # read per stock and joined here: the join in SQL took minutes
    closes = {r[0]: list(zip(r[1].split(","), map(float, r[2].split(",")))) for r in conn.execute(
        """SELECT symbol, string_agg(date::text, ',' ORDER BY date), string_agg(close::text, ',' ORDER BY date)
           FROM nse_universe_history WHERE close > 0 AND date >= (SELECT min(date) - 30 FROM mc_pricefeed_daily)
           GROUP BY symbol""").fetchall()}

    def last_session(symbol, day):
        known = closes.get(symbol, [])
        at = bisect_right(known, (day, float("inf")))
        return known[at - 1] if at else (None, None)

    rows = [(r[0], r[1], r[2], *last_session(r[0], r[1])) for r in conn.execute(
        "SELECT symbol, date::text, price FROM mc_pricefeed_daily ORDER BY symbol, date").fetchall()]
    out = []
    for symbol, group in groupby(rows, key=lambda r: r[0]):
        group = list(group)
        stopped = FROZEN.get(symbol)
        frozen_price = [r[2] for r in group if r[1] == LAST_DAY]  # empty once repaired, so a second run takes nothing
        for price, same in groupby(group, key=lambda r: r[2]):
            same = list(same)
            long_run = price is not None and len(same) >= LONG_RUN and len({r[4] for r in same if r[4]}) >= 3
            for _, day, _, traded, _ in same:
                frozen = stopped and frozen_price and traded and traded > stopped and price in (None, *frozen_price)
                if long_run or frozen or (price is not None and price <= 0):
                    out.append({"symbol": symbol, "day": day})
    return out


def plan(conn, keys=None):
    """The writes that remove the quotes `keys` ({symbol, day} each) and their copies; the frozen ones when not given."""
    keys = wrong_rows(conn) if keys is None else keys
    if not keys:
        return [], ["no such quote is stored"]
    p = (json.dumps(keys),)
    wrong = ("(SELECT q.* FROM mc_pricefeed_daily q JOIN jsonb_to_recordset(CAST(? AS jsonb)) AS k(symbol text, day text) "
             "ON k.symbol = q.symbol AND CAST(k.day AS date) = q.date::date) w")
    same = lambda a, b: f"abs(CAST({a} AS numeric) - CAST({b} AS numeric)) < 0.001"  # noqa: E731
    at = "t.symbol = w.symbol AND t.date::date = w.date::date"
    ops = []
    for table, column, source in (("trendlyne_pe_history", "pe_ttm", "pe"), ("trendlyne_pb_history", "pb_ratio", "pb")):
        where = f"{at} AND {same('t.' + column, 'w.' + source)}"
        ops.append(Op(table, "delete", f"SELECT count(*) FROM {table} t, {wrong} WHERE {where}",
                      f"DELETE FROM {table} t USING {wrong} WHERE {where}", p))
    any_copy = " OR ".join(same(f"t.{c}", f"w.{s}") for c, s in COPIES.items())
    sets = ", ".join(f"{c} = CASE WHEN {same(f't.{c}', f'w.{s}')} THEN NULL ELSE t.{c} END" for c, s in COPIES.items())
    sets += f", mc_del_acceleration = CASE WHEN {same('t.mc_del_pct_3d', 'w.del_pct_3d')} THEN NULL ELSE t.mc_del_acceleration END"
    ops.append(Op("technical_signals", "blank mc_* in", f"SELECT count(*) FROM technical_signals t, {wrong} WHERE {at} AND ({any_copy})",
                  f"UPDATE technical_signals t SET {sets} FROM {wrong} WHERE {at} AND ({any_copy})", p))
    # last: the operations above read these rows
    ops.append(Op("mc_pricefeed_daily", "delete", f"SELECT count(*) FROM {wrong}",
                  "DELETE FROM mc_pricefeed_daily q USING jsonb_to_recordset(CAST(? AS jsonb)) AS k(symbol text, day text) "
                  "WHERE k.symbol = q.symbol AND CAST(k.day AS date) = q.date::date", p))
    days = sorted(k["day"] for k in keys)
    return ops, [f"{len({k['symbol'] for k in keys})} stocks, {days[0]} to {days[-1]}"]


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__.split("\n")[0]).parse_args(argv), conn, plan)


if __name__ == "__main__":
    sys.exit(main())
