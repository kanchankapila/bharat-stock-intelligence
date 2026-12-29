"""AF-20261112-12: fix stock_ohlcv bars that the bulk repairs cannot or must not touch.

--bhavcopy-bar SYMBOL:DATE        replace a PARTIAL-DAY SNAPSHOT with the official bhavcopy bar (nse_universe_history,
--sweep-bhavcopy FROM:TO          EQ preferred): high, low, close and volume from the official row, open kept.
                                  A snapshot taken before the session ended has a narrower range, a different close
                                  and about half the volume (2026-06-02: 1,014 bars, GOLDIAM close 434.60 against the
                                  official 424.45). --sweep-bhavcopy does it for every MATERIAL bar in a date range
                                  (close or range off by more than 0.5%, or volume off by more than 20%); Yahoo's
                                  habit of rounding volume (14,800,000 against 14,819,413) is left alone.
                                  --close-floor 0.001 also takes closes off by 0.1-0.5% (AF-20261221-12).
                                  Applied ONLY where the open equals the official open (so the bar is on the raw
                                  basis: a split-adjusted bar's open differs by the factor) and production's range
                                  lies inside the official one. reconcile_stock_ohlcv_from_bhavcopy.py for a past
                                  date would instead overwrite split-adjusted history with raw prices.
--adjusted                        with --sweep-bhavcopy: sweep instead the bars of stocks with a later adjustment
                                  factor, which the raw-basis test above always refuses. The official bar is first
                                  multiplied by the product of the stock's later factors (volume divided), then the same
                                  tests apply, so a bar whose open does not sit on that basis is still left alone
                                  (AF-20261226-06: 110 such bars, nearly all of 2, 15 and 16 June 2026).
--rebase-phantom SYMBOL:FROM:TO:MULT
                                  a QUARANTINED bar (is_suspect=1, absent_from_official_bhavcopy: NSE did not trade
                                  that day) whose open/high/low sit on the old basis while its close is on the new
                                  one (CCAVENUE 2026-10-13..15 after a 10:1 consolidation): open, high, low x MULT and
                                  volume / MULT, close and the quarantine untouched. A bar whose close/open is not
                                  about MULT is left alone, so a second run changes nothing.
--official-bars FILE.csv         a reviewed list (columns symbol,date) of bars Yahoo scaled for a later dividend or
                                  rights issue: the whole official bar replaces ours (AF-20261221-12). A bar is
                                  refused when it is quarantined, more than 15% off, or has a split, bonus or
                                  adjustment factor dated after it, because its raw price is then on another basis.
                                  With --adjusted the official bar is first put on the scale of the stock's later
                                  factors and any size of error is accepted (LICI at twice its scale, MAHLIFE before a
                                  rights issue). The proof is then the first later bar that is not listed: it must
                                  already equal the official one on that scale. Refused too when a rights issue without
                                  a stored factor lies between them, because then the bars are right, not the table.
Quarantined bars are never swept.

    python scripts/repair/repair_single_bars.py --bhavcopy-bar GOLDIAM:2026-06-15 \\
        --sweep-bhavcopy 2026-01-01:2026-11-13 --rebase-phantom CCAVENUE:2026-10-13:2026-10-16:10   # dry-run
    ... --apply --dump-path stock_ohlcv.dump
"""
from __future__ import annotations

import csv
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402
from repair_unadjusted_splits import _d  # noqa: E402

OPEN_TOL = 0.001         # production open must equal the official open within 0.1%: proof of the raw basis
RANGE_TOL = 0.001        # production high/low may not lie outside the official range by more than this
CLOSE_FLOOR = 0.005      # a sweep fixes a close or range off by more than 0.5% ...
VOLUME_FLOOR = 0.20      # ... or a volume off by more than 20%
PHANTOM_REASON = "absent_from_official_bhavcopy"
PHANTOM_BAND = 0.15      # close/open must sit within 15% of MULT to count as the mixed-basis signature


def bar_fix(prod, raw):
    """prod, raw = (open, high, low, close, volume). (high, low, close, volume) to write, or None."""
    if not prod or not raw or not raw[3] or raw[3] <= 0 or raw[4] is None or not raw[1] or not raw[2]:
        return None
    if not prod[0] or not raw[0] or abs(prod[0] / raw[0] - 1) > OPEN_TOL:
        return None                                  # not provably on the raw basis: never overwrite with raw
    if prod[1] > raw[1] * (1 + RANGE_TOL) or prod[2] < raw[2] * (1 - RANGE_TOL):
        return None                                  # wider than the official range: not a partial snapshot
    new = (float(raw[1]), float(raw[2]), float(raw[3]), int(raw[4]))
    same = (abs(prod[1] / new[0] - 1) < 1e-6 and abs(prod[2] / new[1] - 1) < 1e-6
            and abs(prod[3] / new[2] - 1) < 1e-6 and prod[4] == new[3])
    return None if same else new


def on_basis(raw, k):
    """The official bar on the split-adjusted scale: prices x k, volume / k."""
    if raw[4] is None or not all(raw[:4]):
        return raw
    return (*(float(v) * k for v in raw[:4]), round(raw[4] / k))


def material(prod, raw, close_floor=CLOSE_FLOOR) -> bool:
    off = lambda a, b: abs(a / b - 1) > CLOSE_FLOOR
    return bool(abs(prod[3] / raw[3] - 1) > close_floor or off(prod[1], raw[1]) or off(prod[2], raw[2])
                or (raw[4] and abs(prod[4] / raw[4] - 1) > VOLUME_FLOOR))


def rebase_phantom(row, mult) -> bool:
    """row = (open, high, low, close, volume, is_suspect, suspect_reason)."""
    o, _, _, c, _, sus, reason = row
    return bool(sus == 1 and reason == PHANTOM_REASON and o and c and o > 0 and c > 0
                and abs((c / o) / mult - 1) <= PHANTOM_BAND)


_VIEW = ("(SELECT unnest(CAST(? AS text[])) AS s, unnest(CAST(? AS float8[])) AS h, unnest(CAST(? AS float8[])) AS l, "
         "unnest(CAST(? AS float8[])) AS c, unnest(CAST(? AS bigint[])) AS vol) v")
_REBASE_VIEW = "(SELECT unnest(CAST(? AS date[])) AS d, unnest(CAST(? AS float8[])) AS m) v"
_ROW_RAW = ("SELECT DISTINCT ON (date) open, high, low, close, volume FROM nse_universe_history "
            "WHERE symbol = ? AND date = ? AND close > 0 ORDER BY date, (series = 'EQ') DESC")


def _bars_op(day, fixes):
    syms, hs, ls, cs, vs = ([f[i] for f in fixes] for i in range(5))
    return Op(f"stock_ohlcv[bars {day}]", "update",
              f"SELECT count(*) FROM stock_ohlcv o JOIN {_VIEW} ON o.symbol = v.s WHERE o.date = ?",
              f"UPDATE stock_ohlcv o SET high = v.h, low = v.l, close = v.c, volume = v.vol FROM {_VIEW} "
              "WHERE o.symbol = v.s AND o.date = ?",
              (syms, hs, ls, cs, vs, day))


LISTED_MAX_OFF = 0.15
_FULL_VIEW = _VIEW.replace("(SELECT ", "(SELECT unnest(CAST(? AS float8[])) AS op, ", 1)


def listed_fix(conn, sym, d):
    """((open, high, low, close, volume), None) to write for one reviewed bar, or (None, why it is refused)."""
    prod = conn.execute("SELECT open, high, low, close, volume, COALESCE(is_suspect, 0) FROM stock_ohlcv "
                        "WHERE symbol = ? AND date = ?", (sym, d)).fetchone()
    raw = conn.execute(_ROW_RAW, (sym, d)).fetchone()
    if not prod or not raw or not all(v and v > 0 for v in tuple(raw)[:4]) or raw[4] is None:
        return None, "no stored bar or no complete official bar"
    if prod[5]:
        return None, "quarantined"
    if not prod[3] or abs(prod[3] / raw[3] - 1) > LISTED_MAX_OFF:
        return None, "more than 15% off: not dividend or rights sized"
    if conn.execute("SELECT 1 FROM ohlcv_adjustment_factors WHERE symbol = ? AND CAST(ex_date AS date) > CAST(? AS date) "
                    "LIMIT 1", (sym, d)).fetchone():
        return None, "a later adjustment factor"
    if conn.execute("SELECT 1 FROM corporate_actions WHERE symbol = ? AND CAST(ex_date AS date) > CAST(? AS date) "
                    "AND (action_type ILIKE '%%SPLIT%%' OR action_type ILIKE '%%BONUS%%') LIMIT 1", (sym, d)).fetchone():
        return None, "a later split or bonus"
    new = (*(float(v) for v in tuple(raw)[:4]), int(raw[4]))
    if prod[4] == new[4] and all(a and abs(a / b - 1) < 1e-6 for a, b in zip(tuple(prod)[:4], new)):
        return None, "already equal"
    return new, None


def listed_ops(conn, listed):
    by_day, refused = defaultdict(list), defaultdict(list)
    for sym, d in sorted(set(listed)):
        new, why = listed_fix(conn, sym, d)
        if new:
            by_day[d].append((new[0], sym, *new[1:]))
        else:
            refused[why].append(f"{sym}:{d}")
    ops = []
    for d in sorted(by_day):
        cols = tuple([f[i] for f in by_day[d]] for i in range(6))
        ops.append(Op(f"stock_ohlcv[official {d}]", "update",
                      f"SELECT count(*) FROM stock_ohlcv o JOIN {_FULL_VIEW} ON o.symbol = v.s WHERE o.date = ?",
                      "UPDATE stock_ohlcv o SET open = v.op, high = v.h, low = v.l, close = v.c, volume = v.vol, "
                      f"adjustment_basis = 'nse_bhavcopy_raw' FROM {_FULL_VIEW} WHERE o.symbol = v.s AND o.date = ?",
                      (*cols, d)))
    notes = [f"official bars: {sum(map(len, by_day.values()))} of {len(set(listed))} listed bars to replace"]
    return ops, notes + [f"  refused, {why}: {len(v)} ({', '.join(v[:5])})" for why, v in sorted(refused.items())]


_SCALE_TOL = 0.001
# Flags about the price itself (ohlcv_quality.OWNED_REASONS): the official bar settles them. Any other flag stays.
_PRICE_FLAGS = ("impossible_move", "nonpositive_price", "ohlc_inconsistent")
_LISTED_BARS = """
    SELECT o.symbol, o.date, o.open, o.high, o.low, o.close, o.volume, COALESCE(o.is_suspect, 0),
           n.open, n.high, n.low, n.close, n.volume,
           (SELECT exp(sum(ln(f.factor::float8))) FROM ohlcv_adjustment_factors f
             WHERE f.symbol = o.symbol AND f.factor > 0 AND CAST(f.ex_date AS date) > o.date
               AND CAST(f.ex_date AS date) <= (SELECT max(date) FROM nse_universe_history)),
           o.suspect_reason
      FROM stock_ohlcv o
      LEFT JOIN (SELECT DISTINCT ON (symbol, date) * FROM nse_universe_history WHERE close > 0 AND symbol = ANY(?)
                  ORDER BY symbol, date, (series = 'EQ') DESC) n ON n.symbol = o.symbol AND n.date = o.date
     WHERE o.symbol = ANY(?) ORDER BY o.symbol, o.date DESC"""
_UNRECORDED_RIGHTS = """
    SELECT a.symbol, CAST(a.record_date AS date) FROM stock_corporate_action_history a
     WHERE a.symbol = ANY(?) AND a.action_type ILIKE 'rights' AND a.record_date IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM ohlcv_adjustment_factors f WHERE f.symbol = a.symbol
                        AND CAST(f.ex_date AS date) BETWEEN CAST(a.record_date AS date) - 5 AND CAST(a.record_date AS date) + 5)"""
_ADJ_VIEW = _FULL_VIEW.replace("CAST(? AS text[])", "CAST(? AS date[])")


def adjusted_ops(conn, listed):
    """--official-bars with --adjusted: whole official bars on the stock's adjusted scale, one UPDATE per stock."""
    want, syms = set(listed), sorted({s for s, _ in listed})
    rights = defaultdict(list)
    for s, d in conn.execute(_UNRECORDED_RIGHTS, (syms,)).fetchall():
        rights[s].append(_d(d))
    fixes, refused, seen = defaultdict(list), defaultdict(list), set()
    sym = anchor = None                              # anchor = (date, is it on the scale) of the last unlisted bar
    for r in map(tuple, conn.execute(_LISTED_BARS, (syms, syms)).fetchall()):
        if r[0] != sym:
            sym, anchor = r[0], None
        d, prod, raw = _d(r[1]), tuple(r[2:7]), tuple(r[8:13])
        whole = all(v and v > 0 for v in raw[:4]) and raw[4] is not None
        new = on_basis(raw, r[13] or 1.0) if whole else None
        if (sym, d.isoformat()) not in want:
            if new and prod[3] and not r[7]:
                anchor = (d, abs(prod[3] / new[3] - 1) <= _SCALE_TOL)
            continue
        seen.add((sym, d.isoformat()))
        why = ("no complete official bar" if not new else "quarantined" if r[7] and r[14] not in _PRICE_FLAGS
               else "no later bar to confirm the scale" if anchor is None
               else "the next bar is not on that scale" if not anchor[1]
               else "a rights issue without a stored factor"
               if any(d < x and (x - anchor[0]).days <= 5 for x in rights[sym]) else None)
        if why is None and prod[4] == new[4] and all(a and abs(a / b - 1) < 1e-6 for a, b in zip(prod[:4], new)):
            why = "already equal"
        if why:
            refused[why].append(f"{sym}:{d}")
        else:
            fixes[sym].append((new[0], d.isoformat(), *new[1:]))
    if want - seen:
        refused["no stored bar"] = [f"{s}:{d}" for s, d in sorted(want - seen)]
    ops = []
    for s in sorted(fixes):
        cols, days = tuple([f[i] for f in fixes[s]] for i in range(6)), [f[1] for f in fixes[s]]
        where = "o.symbol = ? AND o.date = v.s AND o.date BETWEEN ? AND ?"
        ops.append(Op(f"stock_ohlcv[{s}]", "update", f"SELECT count(*) FROM stock_ohlcv o JOIN {_ADJ_VIEW} ON {where}",
                      "UPDATE stock_ohlcv o SET open = v.op, high = v.h, low = v.l, close = v.c, volume = v.vol, "
                      f"adjustment_basis = 'split_only', is_suspect = 0, suspect_reason = NULL FROM {_ADJ_VIEW} WHERE {where}",
                      (*cols, s, min(days), max(days))))
    notes = [f"official bars on the adjusted scale: {sum(map(len, fixes.values()))} of {len(want)} listed bars to replace"]
    return ops, notes + [f"  refused, {why}: {len(v)} ({', '.join(v[:5])})" for why, v in sorted(refused.items())]


_LATER_FACTORS = ("(SELECT exp(sum(ln(f.factor::float8))) FROM ohlcv_adjustment_factors f WHERE f.symbol = o.symbol "
                  "AND CAST(f.ex_date AS date) > CAST(o.date AS date) AND f.factor > 0)")


def plan(conn, bars, sweeps, phantoms, close_floor=CLOSE_FLOOR, closes_only=False, listed=(), adjusted=False):
    conn.execute("SET LOCAL timescaledb.max_tuples_decompressed_per_dml_transaction = 0")
    ops, notes, fixes = [], [], defaultdict(dict)
    for sym, d in bars:
        prod = conn.execute("SELECT open, high, low, close, volume FROM stock_ohlcv WHERE symbol = ? AND date = ?",
                            (sym, d)).fetchone()
        raw = conn.execute(_ROW_RAW, (sym, d)).fetchone()
        new = bar_fix(tuple(prod) if prod else None, tuple(raw) if raw else None)
        why = ("no stock_ohlcv bar" if not prod else "no official bar" if not raw else
               "already equal, or not provably a raw-basis partial snapshot")
        notes.append(f"{sym:10s} {d}  bar: " + (f"close {prod[3]} -> {new[2]}, volume {prod[4]} -> {new[3]}" if new
                                                  else f"nothing to do ({why})"))
        if new:
            fixes[d][sym] = (sym, *new)
    for d1, d2 in sweeps:
        rows = conn.execute(
            "SELECT o.date, o.symbol, o.open, o.high, o.low, o.close, o.volume, n.open, n.high, n.low, n.close, n.volume, "
            + (_LATER_FACTORS if adjusted else "NULL") + " "
            "FROM stock_ohlcv o JOIN (SELECT DISTINCT ON (symbol, date) * FROM nse_universe_history WHERE close > 0 "
            "AND date BETWEEN ? AND ? ORDER BY symbol, date, (series = 'EQ') DESC) n ON n.symbol = o.symbol AND n.date = o.date "
            "WHERE o.date BETWEEN ? AND ? AND COALESCE(o.is_suspect, 0) = 0 AND o.close > 0 AND o.open > 0",
            (d1, d2, d1, d2)).fetchall()
        found = refused = 0
        for r in rows:
            if adjusted and r[12] is None:
                continue
            prod, raw = (r[2], r[3], r[4], r[5], r[6]), (r[7], r[8], r[9], r[10], r[11])
            if adjusted:
                raw = on_basis(raw, r[12])
            if not material(prod, raw, close_floor):
                continue
            if closes_only and abs(prod[3] / raw[3] - 1) <= close_floor:
                continue
            new = bar_fix(prod, raw)
            if new is None:
                refused += 1
            else:
                fixes[_d(r[0]).isoformat()][r[1]] = (r[1], *new)
                found += 1
        notes.append(f"sweep {d1}..{d2}: {found} material partial-snapshot bars to fix, {refused} material bars "
                     "refused (not provably raw basis, or wider than the official range)")
    for day in sorted(fixes):
        ops.append(_bars_op(day, list(fixes[day].values())))
    for sym, d1, d2, mult in phantoms:
        rows = conn.execute("SELECT date, open, high, low, close, volume, is_suspect, suspect_reason FROM stock_ohlcv "
                            "WHERE symbol = ? AND date BETWEEN ? AND ? ORDER BY date", (sym, d1, d2)).fetchall()
        hit = [_d(r[0]) for r in rows if rebase_phantom((r[1], r[2], r[3], r[4], r[5], r[6], r[7]), mult)]
        notes.append(f"{sym:10s} {d1}..{d2}  rebase phantom bars x{mult:g}: {[str(x) for x in hit] or 'none'}")
        if hit:
            ops.append(Op(f"stock_ohlcv[{sym} phantom]", "update",
                          f"SELECT count(*) FROM stock_ohlcv o JOIN {_REBASE_VIEW} ON o.date = v.d WHERE o.symbol = ?",
                          "UPDATE stock_ohlcv o SET open = o.open * v.m, high = o.high * v.m, low = o.low * v.m, "
                          f"volume = round(o.volume / v.m)::bigint FROM {_REBASE_VIEW} WHERE o.symbol = ? AND o.date = v.d",
                          ([x.isoformat() for x in hit], [mult] * len(hit), sym)))
    if listed:
        more, said = (adjusted_ops if adjusted else listed_ops)(conn, listed)
        ops, notes = ops + more, notes + said
    return ops, notes


def main(argv=None, conn=None) -> int:
    ap = parser(__doc__)
    ap.add_argument("--bhavcopy-bar", action="append", default=[], metavar="SYMBOL:YYYY-MM-DD")
    ap.add_argument("--sweep-bhavcopy", action="append", default=[], metavar="FROM:TO")
    ap.add_argument("--rebase-phantom", action="append", default=[], metavar="SYMBOL:FROM:TO:MULT")
    ap.add_argument("--official-bars", metavar="FILE.csv", help="reviewed list of bars (symbol,date) to set to the official bar")
    ap.add_argument("--close-floor", type=float, default=CLOSE_FLOOR,
                    help="sweep a close off by more than this fraction (range and volume floors stay fixed)")
    ap.add_argument("--closes-only", action="store_true",
                    help="sweep only bars whose close is wrong, not those with only a wrong range or volume")
    ap.add_argument("--adjusted", action="store_true", 
                    help="put the official bar on the scale of the stock's later adjustment factors first")
    args = ap.parse_args(argv)
    bars = [(a.split(":")[0].upper(), a.split(":")[1]) for a in args.bhavcopy_bar]
    sweeps = [tuple(a.split(":")) for a in args.sweep_bhavcopy]
    phantoms = []
    for a in args.rebase_phantom:
        s, d1, d2, m = a.split(":")
        phantoms.append((s.upper(), d1, d2, float(m)))
    listed = []
    if args.official_bars:
        with open(args.official_bars, newline="", encoding="utf-8") as f:
            listed = [(r["symbol"].strip().upper(), r["date"].strip()[:10]) for r in csv.DictReader(f)]
    if not (bars or sweeps or phantoms or listed):
        ap.error("give at least one of --bhavcopy-bar, --sweep-bhavcopy, --rebase-phantom, --official-bars")
    return run(args, conn, lambda c: plan(c, bars, sweeps, phantoms, args.close_floor, args.closes_only, listed, args.adjusted))


if __name__ == "__main__":
    sys.exit(main())
