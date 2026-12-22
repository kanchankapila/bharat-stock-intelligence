"""AF-20261211-05: refill the session VWAP that moneycontrol_fetcher's nightly crawl wrote as NULL.

The crawl overwrote computed VWAPs with NULL for its 5-day window (about 70% of 15m bars since
2026-08). `intraday_features` then read `stored.dropna().iloc[-1]`, the LAST NON-NULL stored VWAP,
which on a day whose later bars were nulled is a mid-session value: the day's final VWAP is wrong
by the session's drift. All-NULL days were fine (the feature recomputes them from the bars).

A bar's VWAP is recomputed through `intraday_fetcher.parse_bars`, the writer's own rule: running
sum(typical price x volume) / sum(volume) within the IST session, and only for a day whose 09:15
bar is stored (an honest NULL beats a VWAP that starts mid-session). Only rows whose vwap IS NULL
are written; a stored value is never touched. Idempotent, resumable, keyed per symbol.

    python scripts/repair/repair_intraday_vwap.py                              # dry-run, since 2026-08-01
    python scripts/repair/repair_intraday_vwap.py --apply --dump-path <pg_dump file>
"""
from __future__ import annotations

import csv
import gzip
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import dump_coverage_problem, dump_problem, parser  # noqa: E402  (also puts src/server on sys.path)

import intraday_fetcher as itf  # noqa: E402

DRIFT_TOL = 0.005   # a stored VWAP this far from the recomputed one is reported, never overwritten
BATCH_SYMBOLS = 20  # symbols per transaction

_UPDATE = ("UPDATE intraday_ohlcv o SET vwap = v.vw "
           "FROM (SELECT unnest(CAST(? AS timestamptz[])) AS t, unnest(CAST(? AS float8[])) AS vw) v "
           "WHERE o.symbol = ? AND o.interval = '15m' AND o.datetime = v.t AND o.vwap IS NULL")


def plan_symbol(symbol, rows):
    """rows: [(datetime, open, high, low, close, volume, vwap)] ascending, one symbol, 15m bars.
    Returns (writes [(datetime, vwap)], drift n, effects [|old - new| in vwap_deviation_pct points])."""
    if not rows:
        return [], 0, []
    payload = {"t": [int(r[0].timestamp()) for r in rows], "o": [r[1] for r in rows],
               "h": [r[2] for r in rows], "l": [r[3] for r in rows], "c": [r[4] for r in rows],
               "v": [r[5] for r in rows]}
    fresh = {itf._parse_db_dt(b["datetime"]): b["vwap"] for b in itf.parse_bars(payload, symbol)}
    writes, drift, by_day = [], 0, {}
    for r in rows:
        new, stored = fresh.get(r[0]), r[6]
        if stored is None:
            if new is not None:
                writes.append((r[0], new))
        elif new is not None and abs(new / stored - 1) > DRIFT_TOL:
            drift += 1
        by_day.setdefault(r[0].astimezone(itf._IST).date(), []).append((r, new))
    effects = []
    for bars in by_day.values():
        (last, last_new) = bars[-1]
        old = next((r[6] for r, _ in reversed(bars) if r[6] is not None), None)
        if last[6] is None and old is not None and last_new and last[4]:
            effects.append(abs((last[4] - old) / old - (last[4] - last_new) / last_new) * 100)
    return writes, drift, effects


def _symbols(conn, since, only):
    syms = [r[0] for r in conn.execute(
        "SELECT DISTINCT symbol FROM intraday_ohlcv WHERE interval = '15m' AND datetime >= ? "
        "AND vwap IS NULL ORDER BY symbol", (since,)).fetchall()]
    return [s for s in syms if not only or s in only]


def _rows(conn, symbol, since):
    return [(itf._parse_db_dt(r[0]), r[1], r[2], r[3], r[4], r[5], r[6]) for r in conn.execute(
        "SELECT datetime, open, high, low, close, volume, vwap FROM intraday_ohlcv "
        "WHERE symbol = ? AND interval = '15m' AND datetime >= ? ORDER BY datetime",
        (symbol, since)).fetchall()]


def repair(conn, since, apply=False, only=None, backup_path=None):
    """Returns (symbols, rows to write or written, drift, effects)."""
    syms = _symbols(conn, since, only)
    total = drift = 0
    effects: list = []
    backup = None
    if apply and backup_path:
        os.makedirs(os.path.dirname(backup_path) or ".", exist_ok=True)
        backup = gzip.open(backup_path, "wt", newline="")
        csv.writer(backup).writerow(["symbol", "datetime", "vwap_before"])
    try:
        for i, sym in enumerate(syms, 1):
            writes, d, eff = plan_symbol(sym, _rows(conn, sym, since))
            drift += d
            effects += eff
            if apply and writes:
                if backup:
                    csv.writer(backup).writerows((sym, t.isoformat(), "") for t, _ in writes)
                    backup.flush()
                conn.execute("SET LOCAL timescaledb.max_tuples_decompressed_per_dml_transaction = 0")
                n = conn.execute(_UPDATE, ([t.isoformat() for t, _ in writes],
                                           [v for _, v in writes], sym)).rowcount
                if n != len(writes):
                    conn.rollback()
                    raise RuntimeError(f"{sym}: wrote {n} of {len(writes)} planned rows")
            total += len(writes)
            if apply and (i % BATCH_SYMBOLS == 0 or i == len(syms)):
                conn.commit()
                print(f"  {i}/{len(syms)} symbols, {total} rows", flush=True)
    finally:
        if backup:
            backup.close()
    return len(syms), total, drift, effects


def main(argv=None, conn=None) -> int:
    ap = parser(__doc__)
    ap.add_argument("--since", default="2026-08-01")
    ap.add_argument("--symbols", help="comma-separated; default every symbol with a NULL vwap since --since")
    ap.add_argument("--backup", default="backups/af-20261211-05/vwap_rows_written.csv.gz")
    args = ap.parse_args(argv)
    if args.apply:
        problem = dump_problem(args.dump_path)
        if problem:
            print(f"REFUSED: {problem}")
            return 2
    only = {s.strip().upper() for s in args.symbols.split(",") if s.strip()} if args.symbols else None
    own = conn is None
    if own:
        from db_compat import connect
        conn = connect()
    try:
        problem = dump_coverage_problem(args.dump_path, conn, ["intraday_ohlcv"]) if args.apply else None
        if problem:
            print(f"REFUSED: {problem}")
            return 2
        n_sym, total, drift, eff = repair(conn, args.since, args.apply, only, args.backup)
    except Exception:
        conn.rollback()
        raise
    finally:
        if own:
            conn.close()
    verb = "written" if args.apply else "would write"
    print(f"{n_sym} symbols with a NULL vwap since {args.since}; {verb} {total} bars "
          f"(only rows whose vwap IS NULL, only days with the 09:15 bar)")
    print(f"stored VWAPs more than {DRIFT_TOL:.1%} from the recomputed value (left alone): {drift}")
    if eff:
        eff.sort()
        print(f"vwap_deviation_pct on {len(eff)} mixed days: the last non-NULL stored VWAP was off by "
              f"median {statistics.median(eff):.3f}, p90 {eff[int(len(eff) * .9)]:.3f}, max {eff[-1]:.3f} points")
    if not args.apply:
        print("DRY-RUN: nothing written. Re-run with --apply --dump-path <pg_dump file> to write.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
