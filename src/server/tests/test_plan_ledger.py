"""AF-20261224-95: a published Buy was never recorded as closed when its stop or target was reached, and the published
win rate held every call for a fixed number of sessions. plan_ledger closes each one at the first of stop, target or
deadline, and must not flatter the win rate while doing it."""
import json
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import plan_ledger as L  # noqa: E402

DAYS = [d.strftime('%Y-%m-%d') for d in pd.bdate_range('2026-08-24', '2026-11-13')]
E = DAYS.index('2026-10-06')
FLAT = (100.0, 101.0, 99.0, 100.0)


def flat(**changes):
    """Every session flat at 100; changes: d0=(o,h,l,c) replaces the entry session, d1 the next one..."""
    b = {d: FLAT for d in DAYS}
    for k, bar in changes.items():
        b[DAYS[E + int(k[1:])]] = bar
    return b


def plan(sym='A', at=0, tf='SWING', stop=95.0, target=110.0):
    return {'symbol': sym, 'day': DAYS[E + at], 'timeframe': tf, 'stop': stop, 'target': target}


def one(bars, sessions=DAYS, **kw):
    positions, skipped = L.build_positions([plan(**kw)], {'A': bars}, sessions)
    return positions[0] if positions else skipped


class TestClosing:
    def test_closes_on_the_day_the_target_is_reached(self):
        p = one(flat(d2=(103, 111, 102, 108)))
        assert (p['state'], p['reason'], p['closed'], p['exit']) == ('CLOSED', 'TARGET', DAYS[E + 2], 110.0)
        assert p['net_pct'] == pytest.approx(10 - L.COST_PCT)

    def test_entry_session_counts(self):
        assert one(flat(d0=(100, 101, 94, 96)))['closed'] == DAYS[E]

    def test_stop_first_then_target_is_a_stop(self):
        p = one(flat(d1=(99, 100, 94, 95), d2=(100, 115, 99, 112)))
        assert (p['reason'], p['closed']) == ('STOP', DAYS[E + 1])

    def test_both_levels_in_one_bar_is_a_stop_and_is_counted(self):
        p = one(flat(d1=(100, 112, 94, 100)))
        assert (p['reason'], p['both_touched']) == ('STOP', True)

    def test_gap_through_the_stop_fills_at_the_open(self):
        p = one(flat(d1=(90, 92, 89, 91)))
        assert (p['exit'], p['both_touched']) == (90, False)

    def test_untouched_closes_on_the_last_session_of_the_window(self):
        p = one(flat())
        assert (p['reason'], p['closed']) == ('TIME', DAYS[E + 4])

    def test_untouched_with_the_window_running_stays_open(self):
        p = one(flat(), sessions=DAYS[:E + 3])
        assert (p['state'], p['window_over']) == ('OPEN', False)

    def test_touch_after_an_unknown_day_is_not_graded(self):
        bars = flat(d3=(103, 111, 102, 108))
        del bars[DAYS[E + 1]]
        assert one(bars)['state'] == 'UNGRADED'

    def test_open_outside_the_plan_is_no_position(self):
        assert one(flat(d0=(94, 96, 93, 95))) == {'OUTSIDE_PLAN_AT_OPEN': 1}

    def test_plan_for_a_session_not_traded_yet(self):
        assert one(flat(), sessions=DAYS[:E]) == {'NOT_YET_TRADED': 1}


class TestOnePositionPerStock:
    def test_republished_while_open_is_one_trade(self):
        got, skipped = L.build_positions([plan(at=i) for i in range(5)], {'A': flat()}, DAYS)
        assert len(got) == 1
        assert skipped == {'REPEAT_OF_OPEN_POSITION': 4}

    def test_a_plan_after_the_close_is_a_new_trade(self):
        bars = flat(d1=(99, 100, 94, 100))
        got, _ = L.build_positions([plan(at=0), plan(at=1), plan(at=2)], {'A': bars}, DAYS)
        assert [(p['opened'], p['reason']) for p in got] == [(DAYS[E], 'STOP'), (DAYS[E + 2], 'TIME')]


class TestWinRate:
    def test_a_quick_win_waits_for_its_window(self):
        """Two plans of the same morning: one hit its target, the other is still open. 100% would be a lie."""
        cut = DAYS[:E + 2]
        got, _ = L.build_positions([plan('A'), plan('B')], {'A': flat(d1=(103, 111, 102, 108)), 'B': flat()}, cut)
        s = L.summarise(got, {}, 5)
        assert (s['closed'], s['closed_window_running'], s['open'], s['trades'], s['win_rate']) == (1, 1, 1, 0, None)

    def test_deadline_exits_count(self):
        got, _ = L.build_positions([plan('A'), plan('B')], {'A': flat(d1=(103, 111, 102, 108)), 'B': flat()}, DAYS)
        s = L.summarise(got, {('A', DAYS[E]): [1.0, -1.0], ('B', DAYS[E]): [-1.0, -1.0]}, 5)
        assert (s['trades'], s['wins'], s['win_rate'], s['target'], s['time']) == (2, 1, 0.5, 1, 1)
        assert (s['base_win_rate'], s['win_rate_lift'], s['low_data']) == (0.25, 0.25, True)

    def test_a_gain_smaller_than_the_cost_is_not_a_win(self):
        got, _ = L.build_positions([plan()], {'A': flat(d4=(100, 101, 99, 100.3))}, DAYS)
        assert L.summarise(got, {}, 5)['wins'] == 0


class TestRandomPick:
    def test_same_path_gets_the_same_result_and_never_picks_itself(self):
        bars = {s: flat(d2=(103, 111, 102, 108)) for s in 'ABCDEFG'}
        p = one(bars['A'])
        got = L.random_picks(p, set('ABCDEFG'), bars, DAYS)
        assert got == pytest.approx([p['net_pct']] * 5)
        assert L.random_picks(p, {'A'}, bars, DAYS) == []


def eligible(day='2026-10-06', generated='2026-10-05T17:00:00Z', stop=95.0, target=110.0, bars=None, volume=1e6, listed=None):
    b = {'A': bars or flat()}
    return L.eligible_plans([('A', day, generated, 'SWING', stop, target)], b, {'A': {d: volume for d in DAYS}}, DAYS,
                            listed or {})


class TestEligible:
    def test_levels_follow_a_later_split(self):
        """Published at 1000 before a 1:10 split: the stored bars now read 100, so a raw stop of 950 looks breached."""
        plans, _ = eligible(stop=950.0, target=1100.0, listed={('A', DAYS[E - 1]): ('EQ', 1000.0)})
        assert (plans[0]['stop'], plans[0]['target']) == pytest.approx((95.0, 110.0))

    def test_published_after_the_open_is_left_out(self):
        assert eligible(generated='2026-10-06T04:00:00Z') == ([], {'PUBLISHED_AFTER_THE_OPEN': 1})
        assert len(eligible(generated='2026-10-06T01:03:00Z')[0]) == 1

    def test_illiquid_and_trade_to_trade_are_left_out(self):
        assert eligible(volume=1000) == ([], {'ILLIQUID': 1})
        assert eligible(listed={('A', DAYS[E - 1]): ('BE', 100.0)}) == ([], {'NOT_EQ_SERIES': 1})


def test_report_from_the_database(pg_conn):
    c = pg_conn
    c.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE, open FLOAT8, high FLOAT8, low FLOAT8, close FLOAT8, volume BIGINT, is_suspect INT)")
    c.execute("CREATE TABLE unified_recommendations (symbol TEXT, computed_at TEXT, generated_at TIMESTAMPTZ, timeframe TEXT, classification TEXT, stop_loss FLOAT8, target_1 FLOAT8)")
    c.execute("CREATE TABLE unified_recommendations_history (symbol TEXT, computed_at TEXT, unified_score FLOAT8)")
    c.execute("CREATE TABLE nse_universe_history (symbol TEXT, date DATE, series TEXT, close FLOAT8)")
    bars = {'NIFTY50': flat(), 'WIN': flat(d2=(103, 111, 102, 108)), 'LOSE': flat(d1=(99, 100, 94, 95)),
            **{f'R{i}': flat() for i in range(6)}}
    c.executemany("INSERT INTO stock_ohlcv VALUES (?,?,?,?,?,?,1000000,0)",
                  [(s, d, *bar) for s, b in bars.items() for d, bar in b.items()])
    day = DAYS[E]
    for s in bars:
        if s == 'NIFTY50':
            continue
        c.execute("INSERT INTO unified_recommendations_history VALUES (?,?,50)", (s, day))
        c.execute("INSERT INTO unified_recommendations VALUES (?,?,'2026-10-05T17:00:00Z','SWING',?,95,110)",
                  (s, day, 'Hold' if s.startswith('R') else 'Buy'))
        c.execute("INSERT INTO nse_universe_history VALUES (?,?,'EQ',100)", (s, DAYS[E - 1]))
    c.commit()
    out = L.report(c, '2026-10-06')
    s = out['summary']['ALL']
    assert (s['trades'], s['win_rate'], s['target'], s['stop']) == (2, 0.5, 1, 1)
    assert s['base_win_rate'] is not None
    assert [(p['symbol'], p['reason']) for p in out['recent_closed']] == [('WIN', 'TARGET'), ('LOSE', 'STOP')]
    assert out['not_opened'] == {}
    json.dumps(out, allow_nan=False)
    assert 'win 50.0%' in L.render(out)
