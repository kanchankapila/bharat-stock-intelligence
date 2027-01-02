"""AF-20270102-09, second half: correct what was calculated from the quotes repair_frozen_mc_quotes.py removed.

  - technical_signals.mc_*: a value on a removed day is a copy of that quote, or carried forward from one, so it is blanked
  - technical_signals P/E and P/B: value, percentile and distance from the median, ranked again on the cleaned history.
    Blank when the stock's newest figure is more than a week old
  - feature_store.price_to_book: the newest figure of the last five days, as feature_engineering.py takes it

A day inside a range that has a quote again is left alone. The circuit distance has its own repair (AF-20270101-14).

    python scripts/repair/repair_values_from_frozen_mc_quotes.py                 # dry-run
    python scripts/repair/repair_values_from_frozen_mc_quotes.py --apply --dump-path <pg_dump -Fc file>
"""
from __future__ import annotations

import json
import os
import sys
from bisect import bisect_right
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402
from repair_frozen_mc_quotes import COPIES, LAST_DAY  # noqa: E402

REMOVED = {symbol: days for days, symbols in {  # first and last removed day, as the first repair printed them
    ("2026-06-30", "2026-08-11"): "ULTRAMAR", ("2026-06-30", "2026-08-14"): "DPWIRES", ("2026-06-30", "2026-09-01"): "ELANTAS SPIC",
    ("2026-08-19", "2026-09-14"): "MAXIND", ("2026-10-12", "2026-11-06"): "AARTISURF",
    ("2026-10-30", "2026-10-30"): "MAHSCOOTER TVSHLTD", ("2026-10-30", "2026-11-02"): "GFLLIMITED NSIL PILANIINVS",
    ("2026-10-30", "2026-11-04"): "SIKKO", ("2026-10-30", "2026-11-06"): "KICL", ("2026-10-30", "2027-01-01"): "WILLAMAGOR",
    ("2026-12-22", "2027-01-01"): "KRISHNAGVK",
    ("2026-06-30", "2026-11-20"): """APCL ARCHIES ASHIMASYN BAFNAPH BBTCL BOHRAIND BROOKS BYKE CROWN FMNL GANGAFORGE
        KREBSBIO MBLINFRA MMP MTEDUCARE NAGREEKCAP NRL PATINTLOG RMC SAKUMA SHEMAROO
        SHIVATEX SILGO SKMEGGPROD SMLT TCC VASWANI VIPCLOTHNG""",
    ("2026-06-30", "2026-11-19"): "GOODYEAR GRAUWEIL KENNAMET KIRLFER KOVAI SBGLP",
    ("2026-06-30", "2027-01-01"): """DISAQ ELCIDIN GRANDOAK GRAVISSHO LAHOTIOV MADHAVIPL METROGLOBL NEUEON NOVARTIND TECHNVISN
        THACKER""",
    ("2026-11-23", "2027-01-01"): """ABANSENT AERONEU ASTAR BENGALASM BI BLIL BTTL COMFINTE EMPOWER GATECH HBESD INDPRUD INVPRECQ
        KAMAHOLD KOTIC MCCHRLS-B NATIONSTD NEAGI PIONRINV RRIL SHARDUL SHBAJRG SHRIKRISH THAKDEV TINNARUBR ZSARACOM""",
}.items() for symbol in symbols.split()}
LATER = lambda day, n: str(date.fromisoformat(day) + timedelta(days=n))  # noqa: E731
VALUATION = ("pe_ttm", "pe_pct_rank_252d", "pe_vs_median_1yr", "pb_pct_rank_252d")
QUOTE_COPIES = (*COPIES, "mc_del_acceleration")


def figure(history, day, max_age):
    """(value, percentile, distance from median) as trendlyne_fundamentals_fetcher.py would have stored them on `day`."""
    at = bisect_right(history, (day, float("inf")))
    if not at or history[at - 1][0] < LATER(day, -max_age):
        return None, None, None
    values = [v for _, v in history[max(0, at - 253):at]][::-1]
    now = values[0]
    if len(values) < 5:
        return now, None, None
    median = sorted(values)[len(values) // 2]
    return (now, round(sum(now > v for v in values[1:]) / (len(values) - 1) * 100, 1),
            round((now / median - 1) * 100, 2) if median else None)


def _update(label, table, columns, rows):
    """Set `columns` of each (symbol, date) in `rows`, counting only the rows that change. One statement per stock, naming it
    and its dates: feature_store is compressed by stock, and a join alone makes the database unpack every stock's history."""
    by_symbol = {}
    for row in rows:
        by_symbol.setdefault(row["symbol"], []).append(row)
    match = (f"FROM jsonb_to_recordset(CAST(? AS jsonb)) AS v(symbol text, day date, {', '.join(c + ' real' for c in columns)}) "
             "WHERE t.symbol = ? AND t.date BETWEEN CAST(? AS date) AND CAST(? AS date) AND t.date = v.day AND ("
             + " OR ".join(f"CAST(t.{c} AS real) IS DISTINCT FROM v.{c}" for c in columns) + ")")
    return [Op(label, "correct", "SELECT count(*) " + match.replace("FROM ", f"FROM {table} t, ", 1),
               f"UPDATE {table} t SET {', '.join(f'{c} = v.{c}' for c in columns)} {match}",
               (json.dumps(own), symbol, min(r["day"] for r in own), max(r["day"] for r in own)))
            for symbol, own in by_symbol.items()]


def plan(conn, removed=REMOVED, gone={}):
    """`removed`: first and last removed day per stock. `gone`: {(symbol, day): (pe, pb)} of quotes the same run removes."""
    symbols = sorted(removed)
    marks = ",".join("?" * len(symbols))

    def history(table, column, at):
        out = {s: [] for s in symbols}
        for s, day, v in conn.execute(f"SELECT symbol, date, {column} FROM {table} WHERE symbol IN ({marks}) "
                                      f"AND {column} IS NOT NULL ORDER BY symbol, date", tuple(symbols)).fetchall():
            copied = gone.get((s, str(day)[:10]), (None, None))[at]
            if copied is None or abs(float(v) - float(copied)) >= 0.001:
                out[s].append((str(day)[:10], v))
        return out

    pe, pb = history("trendlyne_pe_history", "pe_ttm", 0), history("trendlyne_pb_history", "pb_ratio", 1)
    quoted = {(r[0], str(r[1])[:10]) for r in conn.execute(
        f"SELECT symbol, date FROM mc_pricefeed_daily WHERE symbol IN ({marks})", tuple(symbols)).fetchall()} - set(gone)

    def stored(table, columns):
        rows = conn.execute(f"SELECT symbol, date FROM {table} WHERE symbol IN ({marks}) AND date BETWEEN ? AND ? "
                            f"AND ({' OR '.join(c + ' IS NOT NULL' for c in columns)})",
                            (*symbols, min(first for first, _ in removed.values()), LAST_DAY)).fetchall()
        return [(s, d) for s, d in ((r[0], str(r[1])[:10]) for r in rows) if d >= removed[s][0]]

    copies = [{"symbol": s, "day": d} for s, d in stored("technical_signals", QUOTE_COPIES)
              if d <= removed[s][1] and (s, d) not in quoted]
    ranks = []
    for s, d in stored("technical_signals", VALUATION):
        first, last = removed[s]
        if d > last and last < LATER(first, 21):
            continue  # a few bad days hardly move a rank over 253
        value, rank, distance = figure(pe[s], d, 7)
        ranks.append({"symbol": s, "day": d, "pe_ttm": value if value is None else round(value, 2), "pe_pct_rank_252d": rank,
                      "pe_vs_median_1yr": distance, "pb_pct_rank_252d": figure(pb[s], d, 7)[1]})
    books = [{"symbol": s, "day": d, "price_to_book": figure(pb[s], d, 5)[0]}
             for s, d in stored("feature_store", ("price_to_book",)) if d <= LATER(removed[s][1], 5)]
    return [*_update("technical_signals mc_* copies", "technical_signals", QUOTE_COPIES, copies),
            *_update("technical_signals P/E and P/B", "technical_signals", VALUATION, ranks),
            *_update("feature_store.price_to_book", "feature_store", ("price_to_book",), books)], []


def main(argv=None, conn=None) -> int:
    return run(parser(__doc__.split("\n")[0]).parse_args(argv), conn, plan)


if __name__ == "__main__":
    sys.exit(main())
