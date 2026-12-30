"""scripts/repair/regrade_intraday_outcomes.py: a dry run writes nothing, and a pick without a usable signal keeps its grade."""
import os
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "..", "scripts", "repair")]
import regrade_intraday_outcomes as G  # noqa: E402
from pg_test_support import pg_memory_conn  # noqa: E402

DAY = "2026-12-01"
IST = timezone(timedelta(hours=5, minutes=30))
OLD = (100.0, 105.0, 95.0, 106.0, 100.0, 105.0, 105.0, "TARGET", 4.5, "WIN")


def _conn():
    c = pg_memory_conn()
    c.execute("CREATE TEMP TABLE intraday_recommendations_history (symbol TEXT, computed_at TEXT, cycle_at TEXT, "
              "classification TEXT, entry_price FLOAT8, target_1 FLOAT8, stop_loss FLOAT8, intraday_regime TEXT, "
              "intraday_score FLOAT8, breakout_score FLOAT8, reversal_score FLOAT8, bullish_count INTEGER)")
    c.execute("CREATE TEMP TABLE intraday_ohlcv (symbol TEXT, datetime TIMESTAMPTZ, interval TEXT, open FLOAT8, high FLOAT8, "
              "low FLOAT8, close FLOAT8)")
    c.execute("CREATE TEMP TABLE intraday_recommendation_outcomes (symbol TEXT, computed_at TEXT, direction TEXT, "
              "entry_price FLOAT8, target_1 FLOAT8, stop_loss FLOAT8, day_high FLOAT8, day_low FLOAT8, day_close FLOAT8, "
              "exit_price FLOAT8, exit_reason TEXT, pnl_pct FLOAT8, outcome TEXT, resolved_at TIMESTAMP)")
    c.execute("INSERT INTO intraday_recommendations_history VALUES (?,?,?,?,?,?,?,NULL,NULL,NULL,NULL,NULL)",
              ("AAA", DAY, "2026-12-01T04:20:00Z", "Buy", 100.0, 105.0, 95.0))
    for i, (o, h, lo, cl) in enumerate([(100, 101, 99, 100), (100, 100, 94, 96), (96, 97, 95, 96)]):
        c.execute("INSERT INTO intraday_ohlcv VALUES (?,?,?,?,?,?,?)",
                  ("AAA", datetime(2026, 12, 1, 10, 0, tzinfo=IST) + timedelta(minutes=15 * i), "15m", o, h, lo, cl))
    for sym in ("AAA", "NOHISTORY"):
        c.execute(f"INSERT INTO intraday_recommendation_outcomes VALUES ({','.join('?' * 13)}, NULL)", (sym, DAY, "LONG", *OLD))
    c.commit()
    return c


def _stored(c, sym):
    return tuple(c.execute(f"SELECT {', '.join(G.VALS)} FROM intraday_recommendation_outcomes WHERE symbol = ?", (sym,)).fetchone())


def test_dry_run_writes_nothing_and_apply_updates_only_what_can_be_graded(tmp_path):
    c, csv_path = _conn(), tmp_path / "before.csv"
    G.main(["--rollback", str(csv_path)], conn=c)
    assert _stored(c, "AAA") == OLD
    G.main(["--rollback", str(csv_path), "--apply"], conn=c)
    new = _stored(c, "AAA")
    assert new[6:8] == (95.0, "STOP") and new[9] == "LOSS"
    assert _stored(c, "NOHISTORY") == OLD
    saved = csv_path.read_text().splitlines()
    assert len(saved) == 2 and saved[1].startswith("AAA,2026-12-01,LONG,100.0,105.0")
