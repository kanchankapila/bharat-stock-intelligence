"""AF-20261203-07: back-adjust stock_ohlcv for NSE-declared rights issues.

A rights issue below the market price lowers the share price on the ex-date without any loss to a
holder, so an unadjusted history reads it as a crash (TIL 2024-03-26: rights 28:10 at par, -72%).
Nothing adjusted for it: ohlcv_adjust only snaps clean split/bonus ratios, and its declared-seam rule
promotes only days it rejects as `not_a_clean_ratio`.

Factor = TERP / cum-rights close, TERP = (held x cum + new x issue price) / (held + new), issue price =
face value + premium (NSE's "Rights a:b" is a new shares for every b held). The terms come from NSE's own
corporate-action records (`--actions`, the CSV `research/out/af-20261203-07/` saved from
/api/corporates-corporateActions); the cum-rights close is the raw bhavcopy close before the ex-date.

Whether stock_ohlcv already carries it is read from the series itself: the stored/raw ratio is one
constant per share basis, so (stored/raw before the ex-date) / (stored/raw on it) is the basis step the
stored history already has there, exactly, whatever later actions did to both sides.
  step ~= factor  -> already adjusted: only the factor row is recorded
  step ~= 1       -> every earlier bar x factor (volume / factor), and the factor row is recorded
  step ~= our own snapped factor row (ohlcv_adjust's bhavcopy_prev_close)
                  -> every earlier bar x factor / step, and that row becomes the TERP one
  anything else   -> reported, nothing touched
A factor within MIN_STEP of 1 is dividend-sized and skipped (ponytail: the same 5% cut repair_tej_truth
uses; lower it if small rights issues ever matter). Out-of-the-money issues need nothing.

    python scripts/repair/repair_rights_adjustment.py --actions research/out/af-20261203-07/nse_nondividend_actions_2021_2026q3.csv
    ... --apply --dump-path <pg_dump file made within 24h>
"""
from __future__ import annotations

import csv
import math
import os
import re
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import Op, parser, run  # noqa: E402
from repair_unadjusted_splits import RAW_TOL, _COUNT, _UPDATE_FROM, _d  # noqa: E402

MIN_STEP = 0.05
SOURCE = "nse_rights_terp"
SNAPPED = "bhavcopy_prev_close"   # ohlcv_adjust's price-snapped rows: the weekly scan may overwrite them
_NUM = r"(\d+(?:\.\d+)?)"
_RIGHTS = re.compile(rf"rights?(?:\s+issue)?\s*{_NUM}\s*:\s*{_NUM}\s*@\s*(premium|discount|par)\b"
                     rf"\s*(?:of\s*)?(?:rs\.?|re\.?|inr)?\s*{_NUM}?", re.I)


def parse_rights(subject: str, face_value) -> tuple[float, float, float] | None:
    """(new shares, shares held, issue price) from an NSE subject, or None when it gives no price."""
    m = _RIGHTS.search(subject or "")
    try:
        fv = float(face_value)
    except (TypeError, ValueError):
        return None
    if not m or not fv > 0:
        return None
    new, held, kind, amt = float(m.group(1)), float(m.group(2)), m.group(3).lower(), m.group(4)
    if kind == "par":
        price = fv
    elif amt is None:
        return None
    else:
        price = fv + float(amt) if kind == "premium" else fv - float(amt)
    return (new, held, price) if new > 0 and held > 0 and price > 0 else None


def terp_factor(new: float, held: float, price: float, cum: float) -> float | None:
    if not cum > 0 or price >= cum:
        return None
    return (held * cum + new * price) / ((held + new) * cum)


def _actions(path, only):
    out = []
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            sym = (r.get("symbol") or "").strip().upper()
            terms = parse_rights(r.get("subject"), r.get("face_value"))
            if not sym or not terms or (only and sym not in only):
                continue
            try:
                ex = datetime.strptime(r["ex_date"].strip(), "%d-%b-%Y").date()
            except (KeyError, ValueError):
                continue
            out.append((sym, ex, terms))
    return sorted(set(out))


def _pair(conn, sym, ex):
    """((raw, stored) on the last session before ex, (raw, stored) on the first on/after it), or None."""
    q = ("SELECT u.date, u.close, o.close FROM nse_universe_history u JOIN stock_ohlcv o "
         "ON o.symbol = u.symbol AND o.date = u.date WHERE u.symbol = ? AND u.close > 0 AND o.close > 0 "
         "AND u.date {} ? ORDER BY u.date {}, (u.series = 'EQ') DESC LIMIT 1")
    before = conn.execute(q.format("<", "DESC"), (sym, ex.isoformat())).fetchall()
    after = conn.execute(q.format(">=", "ASC"), (sym, ex.isoformat())).fetchall()
    if not before or not after:
        return None
    return (float(before[0][1]), float(before[0][2])), (float(after[0][1]), float(after[0][2]))


def plan(conn, path, only=None, rebase=frozenset()):
    conn.execute("SET LOCAL timescaledb.max_tuples_decompressed_per_dml_transaction = 0")
    ops, notes, summary = [], [], {}
    for sym, ex, (new, held, price) in _actions(path, only):
        own = []
        pair = _pair(conn, sym, ex)
        f = terp_factor(new, held, price, pair[0][0]) if pair else None
        if pair is None:
            cls = "no_bars"
        elif f is None:
            cls = "out_of_the_money"
        elif abs(math.log(f)) < MIN_STEP:
            cls = "small"
        else:
            (r0, s0), (r1, s1) = pair
            step = (s0 / r0) / (s1 / r1)
            cls = ("already_adjusted" if abs(step / f - 1) <= RAW_TOL
                   else "apply" if abs(step - 1) <= RAW_TOL else "basis_mismatch")
            if cls == "basis_mismatch":
                own = conn.execute(f"SELECT factor FROM ohlcv_adjustment_factors WHERE symbol = ? AND "
                                   f"ex_date = CAST(? AS date) AND source = '{SNAPPED}'", (sym, ex.isoformat())).fetchall()
                if (own and abs(step / float(own[0][0]) - 1) <= RAW_TOL) or sym in rebase:
                    cls = "rebase"
        summary[cls] = summary.get(cls, 0) + 1
        if cls not in ("apply", "already_adjusted", "basis_mismatch", "rebase"):
            continue
        notes.append(f"{sym:12s} {ex} rights {new:g}:{held:g} @ {price:g}  factor {f:.4f}  {cls}")
        if cls == "basis_mismatch":
            continue
        if cls in ("apply", "rebase"):
            m = f if cls == "apply" else f / step
            ds = [_d(r[0]).isoformat() for r in conn.execute(
                "SELECT date FROM stock_ohlcv WHERE symbol = ? AND date < ? ORDER BY date", (sym, ex.isoformat())).fetchall()]
            ops.append(Op(f"stock_ohlcv[{sym}]", "update", _COUNT,
                          "UPDATE stock_ohlcv o SET open = o.open * v.m, high = o.high * v.m, "  # hypertable-wide-ok: keyed per (symbol, date) by _UPDATE_FROM's join
                          "low = o.low * v.m, close = o.close * v.m, "
                          f"volume = round(o.volume / v.m)::bigint {_UPDATE_FROM}",
                          (ds, [m] * len(ds), sym)))
        if cls == "rebase" and own:
            ops.append(Op("ohlcv_adjustment_factors", "update",
                          f"SELECT count(*) FROM ohlcv_adjustment_factors WHERE symbol = ? AND ex_date = CAST(? AS date) "
                          f"AND source = '{SNAPPED}'",
                          f"UPDATE ohlcv_adjustment_factors SET factor = {f!r}, source = '{SOURCE}' "
                          f"WHERE symbol = ? AND ex_date = CAST(? AS date) AND source = '{SNAPPED}'",
                          (sym, ex.isoformat())))
            continue
        ops.append(Op("ohlcv_adjustment_factors", "insert",
                      "SELECT count(*) FROM (SELECT 1) t WHERE NOT EXISTS "
                      "(SELECT 1 FROM ohlcv_adjustment_factors WHERE symbol = ? AND ex_date = CAST(? AS date))",
                      f"INSERT INTO ohlcv_adjustment_factors (symbol, ex_date, factor, source) VALUES (?, CAST(? AS date), "
                      f"{f!r}, '{SOURCE}') ON CONFLICT (symbol, ex_date) DO NOTHING",
                      (sym, ex.isoformat())))
    notes.append("classes: " + ", ".join(f"{k}={v}" for k, v in sorted(summary.items())))
    return ops, notes


def main(argv=None, conn=None) -> int:
    ap = parser(__doc__)
    ap.add_argument("--actions", required=True, help="NSE corporate-action CSV (symbol, ex_date, subject, face_value)")
    ap.add_argument("--symbols", help="comma-separated: only these")
    ap.add_argument("--rebase", default="", help="comma-separated: rebase these basis mismatches to TERP; only "
                    "after NSE and TEJ show no other action near the ex-date that could explain the step")
    args = ap.parse_args(argv)
    only = {s.strip().upper() for s in args.symbols.split(",") if s.strip()} if args.symbols else None
    rebase = frozenset(s.strip().upper() for s in args.rebase.split(",") if s.strip())
    return run(args, conn, lambda c: plan(c, args.actions, only, rebase))


if __name__ == "__main__":
    raise SystemExit(main())
