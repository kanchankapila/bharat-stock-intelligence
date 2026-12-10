"""Apply reviewed bias corrections from config/screener_reference.csv (AF-20261210-06).

    python scripts/apply_screener_bias_overrides.py            # dry run, prints the plan
    python scripts/apply_screener_bias_overrides.py --apply
    python scripts/apply_screener_bias_overrides.py --rollback # restores every previous label

Corrections go into screener_bias_overrides, which a trigger on screener_catalog enforces, so the
writers that re-derive the label cannot revert them. Rebuild the reference afterwards.
"""
import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/server'))
from db_compat import connect  # noqa: E402
from screener_reference import bias_override, load_reference  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--rollback', action='store_true')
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
        src = row['source'].lower()
        sid = row['screener_id']
        m = con.execute("SELECT inferred_sentiment, inferred_timeframe FROM screener_master "
                        "WHERE lower(source) = ? AND scan_id = ?", (src, sid)).fetchone()
        con.execute(
            "INSERT INTO screener_bias_overrides (source, screener_id, previous_bias, corrected_bias, previous_horizon, "
            "corrected_horizon, previous_master_bias, previous_master_timeframe, reason) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT (source, screener_id) DO UPDATE SET corrected_bias = excluded.corrected_bias, "
            "corrected_horizon = excluded.corrected_horizon",
            (src, sid, row['live_bias'], bias, row['live_horizon'], horizon,
             m[0] if m else None, m[1] if m else None, 'name-based review (AF-20261210-06)'))
        con.execute("UPDATE screener_catalog SET signal_bias = COALESCE(?, signal_bias), "
                    "investment_horizon = COALESCE(?, investment_horizon) WHERE lower(source) = ? AND screener_id = ?",
                    (bias, horizon, src, sid))
        con.execute("UPDATE screener_master SET inferred_sentiment = COALESCE(?, inferred_sentiment), "
                    "inferred_timeframe = COALESCE(?, inferred_timeframe) WHERE lower(source) = ? AND scan_id = ?",
                    (bias, horizon, src, sid))
    con.commit()
    print(f"applied {len(plan)}")


if __name__ == '__main__':
    main()
