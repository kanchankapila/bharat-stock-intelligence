"""Apply reviewed bias corrections from config/screener_reference.csv (AF-20261210-06).

    python scripts/apply_screener_bias_overrides.py            # dry run, prints the plan
    python scripts/apply_screener_bias_overrides.py --apply
    python scripts/apply_screener_bias_overrides.py --rollback # restores every previous label
    ... --corrections [--apply]   # the hand-checked opposite labels in config/screener_bias_corrections.csv
                                  # (owner-approved 2026-12-27) instead of the rule-based plan

Corrections go into screener_bias_overrides, which a trigger on screener_catalog enforces, so the
writers that re-derive the label cannot revert them. Rebuild the reference afterwards.
"""
import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/server'))
from db_compat import connect  # noqa: E402
from screener_reference import bias_override, load_reference  # noqa: E402


CORRECTIONS = Path(__file__).resolve().parents[1] / 'src/server/config/screener_bias_corrections.csv'


def apply_override(con, src, sid, bias, horizon, reason):
    """Record the correction, then write it. The override triggers on screener_catalog and screener_master
    put the corrected label back on every later insert or update, whichever writer makes it."""
    c = con.execute("SELECT signal_bias, investment_horizon FROM screener_catalog "
                    "WHERE lower(source) = ? AND screener_id = ?", (src, sid)).fetchone()
    m = con.execute("SELECT inferred_sentiment, inferred_timeframe FROM screener_master "
                    "WHERE lower(source) = ? AND scan_id = ?", (src, sid)).fetchone()
    con.execute(
        "INSERT INTO screener_bias_overrides (source, screener_id, previous_bias, corrected_bias, previous_horizon, "
        "corrected_horizon, previous_master_bias, previous_master_timeframe, reason) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT (source, screener_id) DO UPDATE SET corrected_bias = excluded.corrected_bias, "
        "corrected_horizon = excluded.corrected_horizon, reason = excluded.reason",
        (src, sid, c[0] if c else None, bias, c[1] if c else None, horizon,
         m[0] if m else None, m[1] if m else None, reason))
    con.execute("UPDATE screener_catalog SET signal_bias = COALESCE(?, signal_bias), "
                "investment_horizon = COALESCE(?, investment_horizon) WHERE lower(source) = ? AND screener_id = ?",
                (bias, horizon, src, sid))
    con.execute("UPDATE screener_master SET inferred_sentiment = COALESCE(?, inferred_sentiment), "
                "inferred_timeframe = COALESCE(?, inferred_timeframe) WHERE lower(source) = ? AND scan_id = ?",
                (bias, horizon, src, sid))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--rollback', action='store_true')
    ap.add_argument('--corrections', action='store_true')
    args = ap.parse_args()
    con = connect()
    if args.rollback:
        rows = con.execute("SELECT source, screener_id, previous_bias, previous_horizon, "
                           "previous_master_bias, previous_master_timeframe FROM screener_bias_overrides").fetchall()
        for r in rows:
            con.execute("DELETE FROM screener_bias_overrides WHERE source = ? AND screener_id = ?", (r[0], r[1]))
            con.execute("UPDATE screener_catalog SET signal_bias = COALESCE(?, signal_bias), "
                        "investment_horizon = COALESCE(?, investment_horizon) WHERE lower(source) = ? AND screener_id = ?",
                        (r[2], r[3], r[0], r[1]))
            con.execute("UPDATE screener_master SET inferred_sentiment = COALESCE(?, inferred_sentiment), "
                        "inferred_timeframe = COALESCE(?, inferred_timeframe) WHERE lower(source) = ? AND scan_id = ?",
                        (r[4], r[5], r[0], r[1]))
        con.commit()
        print(f"rolled back {len(rows)} overrides")
        return
    if args.corrections:
        with open(CORRECTIONS, newline='', encoding='utf-8') as fh:
            rows = list(csv.DictReader(fh))
        print(f"{len(rows)} corrections:", dict(Counter(r['corrected_bias'] for r in rows)))
        if args.apply:
            for r in rows:
                apply_override(con, r['source'], r['screener_id'], r['corrected_bias'], None, r['reason'])
            con.commit()
            print(f"applied {len(rows)}")
        return
    plan = []
    for row in load_reference().values():
        bias = bias_override(row)
        # Single-session events were stored as swing/medium_term; the reviewed horizon is intraday.
        horizon = 'intraday' if row['reviewed_horizon'] == 'intraday' and row['live_horizon'] != 'intraday' else None
        if bias or horizon:
            plan.append((row, bias, horizon))
    print(f"{len(plan)} corrections:", dict(Counter(f"{r['live_bias']}->{b}" for r, b, _ in plan if b)),
          f"horizon->intraday: {sum(1 for *_, h in plan if h)}")
    if not args.apply:
        return
    for row, bias, horizon in plan:
        apply_override(con, row['source'].lower(), row['screener_id'], bias, horizon, 'name-based review (AF-20261210-06)')
    con.commit()
    print(f"applied {len(plan)}")


if __name__ == '__main__':
    main()
