"""AF-20261224-97: ohlcv_adjustment_factors rows that hold only one of two actions on one ex-date.

MoneyControl lists a split and a bonus of the same day as two events. Until 2026-12-26 each was stored under the same
(symbol, ex_date), so one overwrote the other: BOSCHLTD 2026-12-23 holds 0.2 where the price moved by 0.05. Such a row
becomes the product. Only the factor table is written: the daily bars of these stocks were adjusted elsewhere, and
re-adjusting them from a corrected factor would scale them twice.

A row is changed only when its source is mc_corporate_action, it equals one of the day's actions, and the exchange's
raw prices do not speak against the product: with raw bars around the date, one must move by the product (PRICE_SUPPORT_TOL)
and by nothing closer to the stored value. Without raw bars (before 2021) the two declared ratios decide, except when
they are equal, which may be one action listed under both types; those are printed and left alone.

--set SYMBOL:YYYY-MM-DD:OLD:NEW[:SOURCE] corrects one reviewed row, only while it still holds OLD. OLD `none` adds a
row, only while there is none. Give a SOURCE when setting a false factor to 1: ohlcv_adjust.py's weekly scan rewrites
every row whose source is still its own `bhavcopy_prev_close`.

    python scripts/repair/repair_same_day_action_factors.py                                    # dry-run
    python scripts/repair/repair_same_day_action_factors.py --set TEMBO:2026-08-05:0.10398:0.1 --apply --dump-path <dump>
"""
from __future__ import annotations

import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402
from ohlcv_adjust import DATE_WINDOW_DAYS, PRICE_SUPPORT_TOL, mc_ratio_events  # noqa: E402

SAME = 1e-3
SOURCE = "mc_corporate_action"


def _off(a: float, b: float) -> float:
    return abs(a / b - 1)


def raw_moves(conn, sym: str, ex_date: str) -> list[float]:
    ex = date.fromisoformat(ex_date)
    return [r[0] / r[1] for r in conn.execute(
        "SELECT close, prev_close FROM nse_universe_history WHERE symbol = ? AND date BETWEEN ? AND ? "
        "AND prev_close > 0 AND close > 0",
        (sym, (ex - timedelta(days=DATE_WINDOW_DAYS)).isoformat(), (ex + timedelta(days=DATE_WINDOW_DAYS)).isoformat())).fetchall()]


def judge(stored: float, product: float, parts: tuple, moves: list[float]) -> str | None:
    """None when the row should become `product`, else why it is left alone."""
    if not moves:
        return "two equal ratios and no exchange prices to tell them from one action listed twice" if _off(parts[0], parts[1]) <= SAME else None
    supports = min(_off(m, product) for m in moves)
    if supports > PRICE_SUPPORT_TOL:
        return "exchange prices show no move by the product"
    if min(_off(m, stored) for m in moves) < supports:
        return "exchange prices fit the stored factor better"
    return None


def plan(conn, sets=()):
    stored = {(r[0], str(r[1])[:10]): (float(r[2]), r[3]) for r in conn.execute(
        "SELECT symbol, ex_date, factor, source FROM ohlcv_adjustment_factors").fetchall()}
    events = mc_ratio_events(conn.execute(
        "SELECT symbol, record_date, ratio_factor, ratio_text, action_type FROM stock_corporate_action_history "
        "WHERE action_type IN ('bonus','split') AND ratio_factor IS NOT NULL AND record_date IS NOT NULL").fetchall())
    updates, notes, added = [], [], []
    for sym, d, product, text, _, parts in sorted(events, key=lambda e: (e[1], e[0])):
        key = (sym, d[:10])
        if len(parts) < 2 or key not in stored:
            continue
        old, source = stored[key]
        if source != SOURCE or not any(_off(old, p) <= SAME for p in parts) or _off(old, product) <= SAME:
            continue
        why = judge(old, product, parts, raw_moves(conn, *key))
        notes.append(f"{sym} {key[1]} {old:.6g} -> {product:.6g} ({text})" + (f" LEFT ALONE: {why}" if why else ""))
        if not why:
            updates.append((*key, old, product, source))
    for sym, d, old, new, source in sets:
        if old is None and (sym, d) not in stored:
            added.append((sym, d, new, source))
            notes.append(f"{sym} {d} add {new:.6g} {source} (--set)")
        elif old is not None and (sym, d) in stored and _off(stored[(sym, d)][0], old) <= SAME:
            updates.append((sym, d, stored[(sym, d)][0], new, source or stored[(sym, d)][1]))
            notes.append(f"{sym} {d} {old:.6g} -> {new:.6g} {source or ''} (--set)")
        else:
            notes.append(f"{sym} {d} --set skipped: the stored factor is {stored.get((sym, d), ('missing',))[0]}")
    ops = [Op("ohlcv_adjustment_factors", "add",
              "SELECT count(*) FROM (SELECT 1 WHERE NOT EXISTS (SELECT 1 FROM ohlcv_adjustment_factors WHERE symbol = ? AND ex_date::text = ?)) n "
              "WHERE CAST(? AS float8) > 0 AND CAST(? AS text) IS NOT NULL",
              "INSERT INTO ohlcv_adjustment_factors (symbol, ex_date, factor, source) VALUES (?, ?, ?, ?)", a) for a in added]
    if not updates:
        return ops, notes + ([] if ops else ["nothing to correct"])
    v = ("(SELECT unnest(CAST(? AS text[])) AS s, unnest(CAST(? AS text[])) AS d, unnest(CAST(? AS float8[])) AS old, "
         "unnest(CAST(? AS float8[])) AS x, unnest(CAST(? AS text[])) AS src) v")
    where = "f.symbol = v.s AND f.ex_date::text = v.d AND abs(f.factor / v.old - 1) < 1e-4"
    return ops + [Op("ohlcv_adjustment_factors", "correct",
                     f"SELECT count(*) FROM ohlcv_adjustment_factors f JOIN {v} ON {where}",
                     f"UPDATE ohlcv_adjustment_factors f SET factor = v.x, source = v.src FROM {v} WHERE {where}",
                     tuple(list(c) for c in zip(*updates)))], notes


def _parse_set(text: str) -> tuple:
    sym, d, old, new, *source = text.split(":")
    old = None if old == "none" else float(old)
    if old is None and not source:
        raise ValueError(f"{text}: a new row needs a SOURCE")
    return sym.upper(), date.fromisoformat(d).isoformat(), old, float(new), source[0] if source else None


def main(argv=None, conn=None) -> int:
    ap = parser(__doc__)
    ap.add_argument("--set", action="append", default=[], metavar="SYMBOL:DATE:OLD:NEW[:SOURCE]")
    args = ap.parse_args(argv)
    sets = [_parse_set(a) for a in args.set]
    return run(args, conn, lambda c: plan(c, sets))


if __name__ == "__main__":
    raise SystemExit(main())
