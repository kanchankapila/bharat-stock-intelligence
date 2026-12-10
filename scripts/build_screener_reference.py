"""Rebuild src/server/config/screener_reference.csv from the live screener_catalog (read-only).

    python scripts/build_screener_reference.py
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/server'))
from db_compat import connect  # noqa: E402
from screener_reference import REFERENCE_PATH, review_horizon  # noqa: E402
from screener_semantics import analyze_screener  # noqa: E402

FIELDS = ['source', 'screener_id', 'screener_name', 'category', 'live_horizon', 'reviewed_horizon',
          'live_bias', 'reviewed_bias', 'scoring_bias', 'status', 'reason']


def main():
    con = connect()
    rows = con.execute(
        "SELECT source, screener_id, screener_name, category, investment_horizon, signal_bias "
        "FROM screener_catalog ORDER BY source, screener_id").fetchall()
    out = []
    for r in rows:
        source, sid, name, cat, horizon, bias = r[0], r[1], r[2], r[3], r[4], r[5]
        reviewed_h, status, reason = review_horizon(name, horizon)
        sem = analyze_screener(name, source, sid)
        if sem['role'] == 'unresolved':
            reviewed_b = bias
            status = status if status == 'reviewed' else 'bias_unreviewed'
            reason = f"{reason}; bias: no unambiguous policy rule" if status != 'reviewed' else reason
        else:
            reviewed_b = sem['semantic_bias']
        out.append({'source': source, 'screener_id': sid, 'screener_name': name, 'category': cat,
                    'live_horizon': horizon, 'reviewed_horizon': reviewed_h, 'live_bias': bias,
                    'reviewed_bias': reviewed_b, 'scoring_bias': bias, 'status': status, 'reason': reason})
    with open(REFERENCE_PATH, 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(out)
    print(f"wrote {len(out)} rows to {REFERENCE_PATH}")


if __name__ == '__main__':
    main()
