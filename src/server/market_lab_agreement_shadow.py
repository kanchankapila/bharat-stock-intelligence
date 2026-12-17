#!/usr/bin/env python3
"""Market Lab agreement shadow log (research only; changes no score, no ranking, no entry).

Every signal Market Lab (D:\\Github\\market-lab-main, its own SQLite ledger) logs is stored next to the canonical call
`unified_recommendations_history` held for that symbol when the signal was logged, and labelled agree / disagree /
neutral / unmatched. Grading against forward returns is a separate, later step; the pass rule is fixed in
docs/audits/2026-12-17-market-lab-agreement-shadow-preregistration.md.

    python market_lab_agreement_shadow.py [--ledger PATH] [--persist]
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sqlite3
import sys
from collections import Counter

LEDGER = os.environ.get("MARKET_LAB_LEDGER", r"D:\Github\market-lab-main\data\rec_ledger.sqlite")
START_DATE = dt.date(2026, 12, 18)  # signals dated earlier are logged but outside the pre-registered verdict
LONG_CLASSES = ("Buy", "Strong Buy")
SHORT_CLASSES = ("Sell", "Strong Sell")
LOOKBACK = dt.timedelta(days=10)  # history calls older than this before a signal are not "the call it faced"


def agreement(side: str, classification: str | None) -> str:
    if classification in LONG_CLASSES:
        return "agree" if side == "LONG" else "disagree"
    if classification in SHORT_CLASSES:
        return "agree" if side == "SHORT" else "disagree"
    return "neutral" if classification == "Hold" else "unmatched"


def pick_call(calls, ts):
    """calls: (generated_at, classification, unified_score) tuples. The newest one generated at or before ts."""
    seen = [c for c in calls if c[0] <= ts]
    return max(seen, key=lambda c: c[0]) if seen else None


def read_ledger(path: str) -> list[tuple]:
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    con = sqlite3.connect("file:" + path.replace("\\", "/") + "?mode=ro", uri=True)
    try:
        return con.execute("SELECT uid, rec_date, ts_iso, sym, horizon, side, entry, stop, target, score, status, "
                           "exit_reason, r_mult, ret_pct FROM rec_signals").fetchall()
    finally:
        con.close()


_UPSERT = (
    "INSERT INTO market_lab_agreement_shadow (uid, rec_date, symbol, horizon, side, signal_ts, ml_score, ml_entry, "
    "ml_stop, ml_target, our_classification, our_unified_score, our_generated_at, agreement, in_verdict, ml_status, "
    "ml_exit_reason, ml_r_mult, ml_ret_pct) "
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
    "ON CONFLICT (uid) DO UPDATE SET ml_status = EXCLUDED.ml_status, ml_exit_reason = EXCLUDED.ml_exit_reason, "
    "ml_r_mult = EXCLUDED.ml_r_mult, ml_ret_pct = EXCLUDED.ml_ret_pct, updated_at = now()"
)


def run(con, ledger: str = LEDGER, persist: bool = False) -> Counter:
    rows = read_ledger(ledger)
    if not rows:
        return Counter()
    stamps = {r[0]: dt.datetime.fromisoformat(r[2]) for r in rows}
    symbols = sorted({r[3] for r in rows})
    floor = min(stamps.values()) - LOOKBACK
    calls: dict[str, list] = {}
    for i in range(0, len(symbols), 200):
        chunk = symbols[i:i + 200]
        for sym, gen, cls, score in con.execute(
                f"SELECT symbol, generated_at, classification, unified_score FROM unified_recommendations_history "
                f"WHERE generated_at >= ? AND symbol IN ({','.join('?' * len(chunk))})", [floor, *chunk]).fetchall():
            calls.setdefault(sym, []).append((gen, cls, score))
    out, counts = [], Counter()
    for uid, rec_date, _, sym, horizon, side, entry, stop, target, score, status, reason, r_mult, ret in rows:
        ts = stamps[uid]
        call = pick_call(calls.get(sym, []), ts)
        label = agreement(side, call[1] if call else None)
        counts[label] += 1
        out.append((uid, rec_date, sym, horizon, side, ts, score, entry, stop, target,
                    call[1] if call else None, call[2] if call else None, call[0] if call else None, label,
                    dt.date.fromisoformat(rec_date) >= START_DATE, status, reason, r_mult, ret))
    if persist:
        con.executemany(_UPSERT, out)
        con.commit()
    return counts


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ledger", default=LEDGER)
    ap.add_argument("--persist", action="store_true")
    a = ap.parse_args(argv)
    from db_compat import connect
    try:
        con = connect()
        try:
            counts = run(con, a.ledger, a.persist)
        finally:
            con.close()
    except FileNotFoundError as e:
        print(f"[ml-agreement] Market Lab ledger not found: {e}", file=sys.stderr)
        return 2
    print(f"[ml-agreement] {'persisted' if a.persist else 'read-only'}: {dict(counts)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
