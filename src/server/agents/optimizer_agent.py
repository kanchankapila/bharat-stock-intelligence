"""
Optimizer Agent
Reads the 30-day audit trail and reports which screener weights it would nudge. Report only: it
never writes screener_master.weight_override and never starts strategy_optimizer.py. Until
2026-12-22 it did both without a forward test, against measurement.md's no-auto-reweight rule.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text
from as_of import logical_trading_date
from db_compat import get_engine, translate
from narrative_client import get_narrative

ENGINE = get_engine()
WEIGHT_MIN, WEIGHT_MAX = 0.3, 2.0


def _clamp(v: float) -> float:
    return round(max(WEIGHT_MIN, min(WEIGHT_MAX, v)), 3)


def run() -> dict:
    # Runs at 00:45-02:10 IST, after the evening chain: "today" is the trading day whose close
    # was just processed, not the calendar date the clock has already rolled to (AF-20261217-11).
    today = logical_trading_date()

    with ENGINE.connect() as conn:
        # 30-day audit rows
        rows = conn.execute(text(translate("""
            SELECT timeframe, hit_rate, avg_return_pct,
                   signal_attribution_json, run_date
            FROM agent_audit_reports
            ORDER BY run_date DESC LIMIT 120
        """))).fetchall()

        if not rows:
            print("[OPTIMIZER] No audit data yet — skipping")
            return {"skipped": True}

        # Rolling win rates per timeframe
        tf_rates: dict[str, list[float]] = defaultdict(list)
        signal_wins: dict[str, list[float]] = defaultdict(list)
        for row in rows:
            tf, hit_rate, _, attr_json, _ = row
            tf_rates[tf].append(float(hit_rate or 0))
            try:
                attr = json.loads(attr_json or "{}")
                for sig_type, wr in attr.items():
                    signal_wins[sig_type].append(float(wr))
            except Exception:
                pass

        avg_rates = {tf: sum(rates) / len(rates) for tf, rates in tf_rates.items()}
        overall_rate = sum(avg_rates.values()) / max(len(avg_rates), 1)

        # Check consecutive underperformance — fetch last 7 calendar days (covers 5 trading days)
        recent_days = conn.execute(text(translate("""
            SELECT AVG(hit_rate) FROM agent_audit_reports
            WHERE date(run_date) >= date('now', '-7 days')
            GROUP BY run_date ORDER BY run_date
        """))).fetchall()
        consecutive_bad = sum(1 for r in recent_days if r[0] and float(r[0]) < 50)

        sustained_weak = len(recent_days) >= 5 and consecutive_bad >= 5

        # Determine underperforming signal types
        changes: dict[str, dict] = {}
        for sig_type, rates in signal_wins.items():
            avg = sum(rates) / len(rates)
            cur_row = conn.execute(text(translate("""
                SELECT weight_override FROM screener_master
                WHERE name LIKE :pattern LIMIT 1
            """)), {"pattern": f"%{sig_type}%"}).fetchone()
            if cur_row and cur_row[0] is not None:
                before = float(cur_row[0])
                if avg < 45:
                    after = _clamp(before * 0.88)
                elif avg > 65:
                    after = _clamp(before * 1.10)
                else:
                    continue
                if abs(after - before) >= 0.01:
                    changes[sig_type] = {"before": before, "after": after}

    # The connection is closed here: the narrative call below can take minutes, and a connection
    # held idle that long is dropped by the server before the final INSERT.
    underperforming = {tf: r for tf, r in avg_rates.items() if r < 55}

    tf_table = "\n".join(
        f"  {tf}: {r:.1f}% win rate" for tf, r in avg_rates.items()
    )
    prompt = (
        f"You are a quantitative portfolio optimizer for Indian equities.\n"
        f"30-day performance by timeframe:\n{tf_table}\n\n"
        f"Weight adjustments proposed for review, NOT applied: {json.dumps(changes)}\n"
        f"Win rate below 50% on 5 or more recent days: {'yes' if sustained_weak else 'no'}\n\n"
        f"Write a 4-sentence optimization report: performance trend assessment, "
        f"which adjustments are proposed and why, what a forward test would need to show, "
        f"and one metric to monitor over the next 5 trading days."
    )
    narrative = get_narrative(prompt)

    with ENGINE.connect() as conn:
        conn.execute(text(translate("""
            INSERT INTO agent_optimizer_reports
              (run_date, trigger, baseline_win_rate, new_win_rate,
               improvement_pct, weights_changed, full_optimizer_triggered,
               changes_json, underperforming_segments_json, narrative)
            VALUES
              (:rd, :trig, :base, :new, :imp,
               :wc, :fo, :changes, :under, :narr)
        """)), {
            "rd": today,
            "trig": "performance_drop" if sustained_weak else "scheduled",
            "base": round(overall_rate, 2),
            "new": round(overall_rate, 2),
            "imp": 0.0,
            "wc": 0,
            "fo": 0,
            "changes": json.dumps(changes),
            "under": json.dumps(underperforming),
            "narr": narrative,
        })
        conn.commit()

    print(f"[OPTIMIZER] {today} | Overall win rate: {overall_rate:.1f}% | "
          f"Weight changes proposed: {len(changes)} (none applied)")
    return {"overall_rate": overall_rate, "proposed": len(changes)}


if __name__ == "__main__":
    run()
