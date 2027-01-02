"""AF-20270102-14: remove MoneyControl quotes that belong to another company.

Wrong codes in nse_stocks.mcsymbol brought in another company's price, P/E and P/B, mostly until they were corrected on
2026-11-20. Two parts:

  - default: rows more than 5% from the exchange's close and from its previous close, and more than 20% outside that day's
    range. The same P/E and P/B in the two history tables and the copies in technical_signals.mc_* go too
  - with --rest: the rows in between, where the other company's price happened to come near or the exchange was closed. A wrong
    stretch ends when the stock's own price was stored five times running. OTHERS never strayed 20%. What was calculated from
    all these rows is ranked again (repair_values_from_frozen_mc_quotes.py), and the codes that are still wrong are corrected

Run both parts in one go: after the default part alone, --rest no longer recognises the stretches.

    python scripts/repair/repair_another_companys_mc_quotes.py [--rest]                 # dry-run
    python scripts/repair/repair_another_companys_mc_quotes.py [--rest] --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import os
import sys
from bisect import bisect_right
from itertools import groupby

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import repair_frozen_mc_quotes as quotes  # noqa: E402
import repair_values_from_frozen_mc_quotes as values  # noqa: E402
from _common import Op, parser, run  # noqa: E402

FIRST, LAST = "2026-06-30", "2026-12-28"
OTHERS = {"ASHIKA", "SABEVENTS", "MOHITIND"}
# MoneyControl's own answer names the company of each code (asked 2027-01-02). The three without a new code are delisted.
CODES = {"SELMC": ("SMC01", "SMC05"), "ASHIKA": ("AHF01", None), "SANGINITA": ("SC56", None), "SABEVENTS": ("SAB02", None)}


def far_rows(conn) -> list[dict]:
    return [{"symbol": r[0], "day": r[1]} for r in conn.execute(
        """SELECT DISTINCT m.symbol, m.date::text FROM mc_pricefeed_daily m
           JOIN nse_universe_history n ON n.symbol = m.symbol AND n.date = m.date::date
           WHERE m.date::date BETWEEN CAST(? AS date) AND CAST(? AS date) AND m.price > 0 AND n.close > 0
             AND abs(m.price / n.close - 1) > 0.05 AND abs(m.price / NULLIF(n.prev_close, 0) - 1) > 0.05
             AND (m.price < 0.8 * n.low OR m.price > 1.2 * n.high) ORDER BY 1, 2""", (FIRST, LAST)).fetchall()]


def stretches(conn, far) -> dict[str, list[tuple]]:
    """Each stock's wrong stretch as (day, pe, pb) rows."""
    symbols = sorted({r["symbol"] for r in far} | OTHERS)
    marks = ",".join("?" * len(symbols))
    closes, out, hit = {}, {}, {(r["symbol"], r["day"]) for r in far}
    for s, day, close in conn.execute(f"SELECT symbol, date::text, close FROM nse_universe_history WHERE close > 0 AND symbol IN ({marks}) "
                                      "AND date >= CAST(? AS date) - 45 ORDER BY symbol, date", (*symbols, FIRST)).fetchall():
        closes.setdefault(s, []).append((day, float(close)))

    def own(row):  # within 1% of one of the stock's last three closes: some days were stored a session late
        known = closes.get(row[0], [])
        at = bisect_right(known, (row[1], float("inf")))
        return any(abs(row[2] / c - 1) <= 0.01 for _, c in known[max(0, at - 3):at])

    rows = conn.execute(f"SELECT symbol, date::text, price, pe, pb FROM mc_pricefeed_daily WHERE price > 0 AND symbol IN ({marks}) "
                        "ORDER BY symbol, date", tuple(symbols)).fetchall()
    for symbol, group in groupby(map(tuple, rows), key=lambda r: r[0]):
        parts = [[]]
        for right, same in groupby(group, key=own):
            same = list(same)
            if right and len(same) >= 5:
                parts.append([])
            else:
                parts[-1] += same
        wrong = [r[1:2] + r[3:] for p in parts if symbol in OTHERS or any((symbol, r[1]) in hit for r in p) for r in p]
        if wrong:
            out[symbol] = wrong
    return out


def plan(conn, rest=False):
    far = far_rows(conn)
    if not rest:
        return quotes.plan(conn, far)
    wrong = stretches(conn, far)
    ops, notes = quotes.plan(conn, [{"symbol": s, "day": r[0]} for s, rows in wrong.items() for r in rows])
    if wrong:
        ops += values.plan(conn, {s: (rows[0][0], rows[-1][0]) for s, rows in wrong.items()},
                           {(s, day): (pe, pb) for s, rows in wrong.items() for day, pe, pb in rows})[0]
    for symbol, (bad, good) in CODES.items():
        at = "FROM nse_stocks WHERE symbol = ? AND mcsymbol = ?"
        ops.append(Op("nse_stocks.mcsymbol", "correct", f"SELECT count(*) {at}",
                      f"UPDATE nse_stocks SET mcsymbol = {'NULL' if good is None else repr(good)} {at[len('FROM nse_stocks '):]}", (symbol, bad)))
    return ops, [*notes, f"{len(far)} quotes far from the exchange's price, {sum(map(len, wrong.values()))} in the whole stretches"]


def main(argv=None, conn=None) -> int:
    ap = parser(__doc__.split("\n")[0])
    ap.add_argument("--rest", action="store_true", help="the whole stretches, the values calculated from them, and the codes")
    args = ap.parse_args(argv)
    return run(args, conn, lambda c: plan(c, args.rest))


if __name__ == "__main__":
    sys.exit(main())
