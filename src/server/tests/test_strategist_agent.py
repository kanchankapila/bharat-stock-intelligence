"""agents/strategist_agent.py candidate selection, against real Postgres with the production DDL."""
import datetime
import pathlib
import sys

from sqlalchemy import text

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'agents'))
import strategist_agent  # noqa: E402

RUN_DATE = datetime.date.today().isoformat()


def _seed(conn, symbol, rank, snapshots, date=RUN_DATE):
    """snapshots: (hours ago, confluence score, bullish count, bearish count)."""
    conn.execute(text("INSERT INTO quant_scores (symbol, rank_composite) VALUES (:s, :r)"), {"s": symbol, "r": rank})
    conn.execute(text("INSERT INTO technical_signals (symbol, date, signals_json, signal_score, cmp, time_horizon) "
                      "VALUES (:s, :d, '[]', 50, 100, 'swing')"), {"s": symbol, "d": date})
    for hours, score, bull, bear in snapshots:
        conn.execute(text(
            "INSERT INTO confluence_signals (symbol, computed_at, confluence_score, conviction_level, "
            "bullish_screener_count, bearish_screener_count, current_price) "
            "VALUES (:s, now() - make_interval(hours => :h), :c, 'LOW', :bu, :be, 60)"),
            {"s": symbol, "h": hours, "c": score, "bu": bull, "be": bear})


def _candidates(tf, seed, run_date=RUN_DATE):
    from db_compat import get_engine
    with get_engine().connect() as conn:
        tx = conn.begin()
        try:
            for args in seed:
                _seed(conn, *args)
            return strategist_agent._get_candidates_for_tf(conn, tf, run_date)
        finally:
            tx.rollback()


def test_each_stock_is_one_candidate_with_its_newest_confluence(pg_db):
    """AF-20261224-01: the join had no newest-row rule, so a stock came back once per stored
    snapshot. In production one stock filled all five places, at a price from weeks before."""
    seed = [('AAA', 90, [(1, 20, 0, 3), (24, 95, 5, 0), (48, 90, 5, 0)]),
            ('BBB', 80, [(1, 60, 4, 0)]),
            ('CCC', 70, [])]
    for tf in ('swing', 'investment'):
        got = _candidates(tf, seed)
        assert sorted(c['symbol'] for c in got) == ['AAA', 'BBB', 'CCC'], tf
        by = {c['symbol']: c for c in got}
        assert (by['AAA']['confluence_score'], by['AAA']['sentiment']) == (20, 'bearish')
        assert by['AAA']['cmp'] == 100  # the day's close, not the price in a snapshot
        assert (by['CCC']['confluence_score'], by['CCC']['sentiment']) == (0, 'neutral')


def test_candidates_come_from_the_run_date_not_the_calendar_date(pg_db):
    """A run before 04:00 is for the day before; it worked only because the database session is in UTC."""
    day_before = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
    got = _candidates('swing', [('DDD', 90, [(5, 50, 2, 0)], day_before)], run_date=day_before)
    assert [c['symbol'] for c in got] == ['DDD']
