"""AF-20261231-03: one list of at most 10 stocks. A stock joins by the rules once per session, stays until its own plan ends, and
nothing already written down about joining or leaving is changed later."""
import copy
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import shortlist as S  # noqa: E402

DAYS = [d.strftime('%Y-%m-%d') for d in pd.bdate_range('2026-11-23', '2027-01-29')]
E = DAYS.index('2027-01-01')
FLAT = (100.0, 101.0, 99.0, 100.0)
SECTORS = ['Banks', 'IT', 'Metals', 'Autos', 'Power', 'Pharma']


def flat(upto=None, **changes):
    """Flat at 100 up to and including E+upto; d1=(o,h,l,c) replaces the bar of E+1."""
    b = {d: FLAT for d in (DAYS if upto is None else DAYS[:E + upto + 1])}
    for k, bar in changes.items():
        b[DAYS[E + int(k[1:])]] = bar
    return b


def buy(sym, score, sector=None, **kw):
    return {'symbol': sym, 'score': score, 'classification': 'Buy', 'timeframe': 'SWING', 'stop': 95.0, 'target': 110.0,
            'sector': sector or SECTORS[int(sym[1:]) % 6], 'cr': 50.0, 'series': 'EQ', **kw}


BUYS = [buy(f'S{i:02d}', 90 - i) for i in range(20)]


def evening(state, rows=BUYS, at=0, bars=None, blocked=(), published=None):
    """The run on the evening before session E+at: prices are known up to E+at-1."""
    sessions = DAYS[:E + at]
    bars = bars or {}
    known = {r['symbol']: {d: v for d, v in bars.get(r['symbol'], flat()).items() if d in sessions} for r in [*rows, *BUYS]}
    ranking = {'session': DAYS[E + at], 'generated_at': published or f'{sessions[-1]} 22:40+05:30', 'rows': rows}
    return S.update(state, ranking, set(blocked), known, sessions)


def names(state):
    return [p['symbol'] for p in S.current(state)]


class TestJoining:
    def test_ten_best_scores(self):
        assert names(evening(S.EMPTY)) == [f'S{i:02d}' for i in range(10)]

    def test_a_fourth_stock_from_one_sector_is_passed_over(self):
        rows = [buy(f'S{i:02d}', 90 - i, 'Banks') for i in range(5)] + [buy(f'S{i:02d}', 90 - i) for i in range(5, 20)]
        got = evening(S.EMPTY, rows)
        assert names(got)[:4] == ['S00', 'S01', 'S02', 'S05']
        assert sum(p['sector'] == 'Banks' for p in S.current(got)) == 3

    @pytest.mark.parametrize('change', [
        {'timeframe': 'INTRADAY'}, {'classification': 'Hold'}, {'cr': 19.9}, {'cr': None}, {'series': 'BE'}, {'stop': None},
        {'target': None}, {'score': None}, {'score': float('nan')}])
    def test_not_eligible(self, change):
        assert 'S00' not in names(evening(S.EMPTY, [{**BUYS[0], **change}, *BUYS[1:]]))

    def test_do_not_enter_does_not_join(self):
        assert 'S00' not in names(evening(S.EMPTY, blocked=['S00']))

    def test_places_stay_empty_when_few_qualify(self):
        assert len(names(evening(S.EMPTY, BUYS[:4]))) == 4

    def test_a_ranking_made_after_the_open_adds_nobody(self):
        got = evening(S.EMPTY, published=f'{DAYS[E]} 09:20+05:30')
        assert names(got) == [] and got['session'] == DAYS[E]

    def test_second_run_for_the_same_session_changes_nothing(self):
        first = evening(S.EMPTY, BUYS[:4])
        assert evening(first) == first

    def test_the_input_is_not_modified(self):
        first = evening(S.EMPTY)
        before = copy.deepcopy(first)
        evening(first, at=6)
        assert first == before


class TestStayingAndLeaving:
    def test_stays_when_ranked_lower_thin_blocked_or_dropped_from_the_ranking(self):
        first = evening(S.EMPTY)
        rows = [{**BUYS[0], 'score': 1, 'classification': 'Hold'}, {**BUYS[1], 'cr': 2.0}, *BUYS[3:]]
        assert names(evening(first, rows, at=1, blocked=['S04'])) == names(first)

    def test_keeps_the_plan_it_joined_with(self):
        got = evening(evening(S.EMPTY), [{**r, 'stop': 99.5, 'target': 101.0} for r in BUYS], at=1)
        assert {(p['stop'], p['target']) for p in S.current(got)} == {(95.0, 110.0)}

    def test_target_frees_the_place_for_the_next_name(self):
        first = evening(S.EMPTY)
        got = evening(first, [r for r in BUYS if r['symbol'] != 'S02'], at=2, bars={'S02': flat(d1=(103, 111, 102, 108))})
        gone = next(p for p in got['places'] if p['symbol'] == 'S02')
        assert (gone['left'], gone['reason']) == (DAYS[E + 1], 'TARGET')
        assert [p['symbol'] for p in S.current(got) if p['joined'] == DAYS[E + 2]] == ['S10']

    def test_swing_leaves_after_five_sessions_and_positional_after_fifteen(self):
        first = evening(S.EMPTY, [BUYS[0], {**BUYS[1], 'timeframe': 'POSITIONAL'}])
        assert names(evening(first, [], at=4)) == ['S00', 'S01']
        after = evening(first, [], at=5)
        assert names(after) == ['S01']
        assert after['places'][0]['reason'] == 'TIME'
        assert names(evening(first, [], at=15)) == []

    def test_may_return_with_a_new_plan_even_after_its_stop(self):
        got = evening(evening(S.EMPTY), [{**BUYS[0], 'stop': 80.0}, *BUYS[1:]], at=1, bars={'S00': flat(d0=(99, 100, 94, 96))})
        assert [(p['joined'], p['stop'], p['reason']) for p in got['places'] if p['symbol'] == 'S00'] == [
            (DAYS[E], 95.0, 'STOP'), (DAYS[E + 1], 80.0, None)]

    @pytest.mark.parametrize('bar', [(94, 96, 93, 95), (111, 112, 110.5, 111), (100, 100, 100, 100)])
    def test_not_bought_at_the_open_leaves(self, bar):
        got = evening(evening(S.EMPTY, BUYS[:1]), [], at=1, bars={'S00': flat(d0=bar)})
        assert (got['places'][0]['left'], got['places'][0]['reason']) == (DAYS[E], 'NOT_BOUGHT')

    def test_a_bar_that_has_not_arrived_yet_is_not_an_exit(self):
        late = {k: v for k, v in flat().items() if k != DAYS[E]}
        first = evening(S.EMPTY, BUYS[:1])
        waiting = evening(first, [], at=1, bars={'S00': late})
        assert names(waiting) == ['S00']
        assert evening(waiting, [], at=2, bars={'S00': late})['places'][0]['reason'] == 'NOT_BOUGHT'

    def test_a_late_price_at_the_time_limit_waits_one_evening(self):
        late = {k: v for k, v in flat().items() if k != DAYS[E + 4]}
        first = evening(S.EMPTY, BUYS[:1])
        assert names(evening(first, [], at=5, bars={'S00': late})) == ['S00']
        assert evening(first, [], at=6, bars={'S00': late})['places'][0]['reason'] == 'TIME'

    def test_what_was_written_down_survives_a_price_repair(self):
        got = evening(evening(S.EMPTY), at=2, bars={'S02': flat(d1=(103, 111, 102, 108))})
        later = evening(got, at=6)          # the repaired bars never reached the target
        gone = [p for p in later['places'] if p['symbol'] == 'S02'][0]
        assert (gone['left'], gone['reason']) == (DAYS[E + 1], 'TARGET')

    def test_a_split_moves_the_levels_with_the_prices(self):
        first = evening(S.EMPTY, BUYS[:1])
        halved = {d: tuple(x / 2 for x in v) for d, v in flat().items()}
        got = evening(first, [], at=2, bars={'S00': halved})
        assert names(got) == ['S00']


class TestGrading:
    def run(self, bars, n=4):
        """One evening before each of n sessions, then the grade on the prices of those n sessions."""
        state, pools = S.EMPTY, {}
        for at in range(n):
            sessions = DAYS[:E + at]
            known = {s: {d: v for d, v in b.items() if d in sessions} for s, b in bars.items()}
            ranking = {'session': DAYS[E + at], 'generated_at': f'{sessions[-1]} 22:40+05:30', 'rows': BUYS}
            state = S.update(state, ranking, set(), known, sessions)
            pools[DAYS[E + at]] = S.pool(ranking, set(), known, sessions)
        return S.grade(state, pools, bars, DAYS[:E + n], lists=50)

    def test_flat_prices_lose_exactly_the_cost(self):
        g = self.run({r['symbol']: flat() for r in BUYS})
        assert g['session_no'] == 4
        assert g['result'] == pytest.approx(-0.5)          # ten open places, 0.50% each, divided by 10
        assert g['random_middle'] == pytest.approx(-0.5)
        assert g['status'] == 'TOO_EARLY'

    def test_result_is_against_the_average_stock(self):
        # Every stock rises 2% on the second session: the list made money but beat nobody.
        up = flat(d1=(100, 103, 100, 102), d2=(102, 103, 101, 102), d3=(102, 103, 101, 102))
        g = self.run({r['symbol']: up for r in BUYS})
        assert g['own_return'] == pytest.approx(1.5) and g['result'] == pytest.approx(-0.5)
        assert g['random_middle'] == pytest.approx(-0.5)

    def test_a_better_list_beats_the_random_ones(self):
        up = flat(d1=(100, 106, 100, 105), d2=(105, 106, 104, 105), d3=(105, 106, 104, 105))
        g = self.run({r['symbol']: up if i < 10 else flat() for i, r in enumerate(BUYS)})
        assert g['result'] == pytest.approx(5 - 0.5 - 2.5)
        assert g['random_middle'] < g['result']

    def test_not_bought_costs_nothing(self):
        g = self.run({r['symbol']: flat(d0=(120, 121, 119, 120)) for r in BUYS}, n=1)
        assert (g['result'], g['not_bought']) == (0, 10)

    def test_check_dates_and_verdicts(self):
        lists = [float(x) for x in range(100)]
        assert S.verdict(124, 200, 1, 1, lists) == 'TOO_EARLY'
        assert S.verdict(125, 10, 1, 1, lists) == 'REMOVE'
        assert S.verdict(125, 60, 1, 1, lists) == 'TOO_EARLY'
        assert S.verdict(250, 99, 50, 49, lists) == 'PASS'
        assert S.verdict(250, 99, 100, -1, lists) == 'NOT_PROVEN'
        assert S.verdict(250, 90, 45, 45, lists) == 'NOT_PROVEN'
        assert S.verdict(250, -1, 1, -2, [-5.0] * 100) == 'NOT_PROVEN'


def test_rules_match_the_registration():
    p = S.PROTOCOL
    assert (p['places'], p['per_sector'], p['min_median_cr'], p['round_trip_cost_pct']) == (10, 3, 20.0, 0.5)
    assert (p['windows']['SWING'], p['windows']['POSITIONAL']) == (5, 15)
    assert (p['random_lists'], p['halfway_session'], p['final_session']) == (1000, 125, 250)


class TestSaving:
    """main() against a throwaway Postgres schema."""

    @pytest.fixture
    def con(self, monkeypatch):
        import db_compat
        from pg_test_support import pg_memory_conn
        c = pg_memory_conn()
        for sql in (
                'CREATE TABLE app_settings (key TEXT PRIMARY KEY, value TEXT, "updatedAt" TIMESTAMPTZ)',
                'CREATE TABLE stock_ohlcv (symbol TEXT, date DATE, open FLOAT8, high FLOAT8, low FLOAT8, close FLOAT8, is_suspect INT)',
                'CREATE TABLE nse_universe_history (symbol TEXT, date DATE, series TEXT, turnover_lacs FLOAT8)',
                'CREATE TABLE unified_recommendations (symbol TEXT, computed_at TEXT, generated_at TIMESTAMPTZ, unified_score FLOAT8, '
                'classification TEXT, timeframe TEXT, stop_loss FLOAT8, target_1 FLOAT8, sector TEXT)'):
            c.execute(sql)
        for d in DAYS[:E]:
            for s in ['NIFTY50', *(r['symbol'] for r in BUYS)]:
                c.execute('INSERT INTO stock_ohlcv VALUES (?, ?, 100, 101, 99, 100, 0)', (s, d))
                c.execute('INSERT INTO nse_universe_history VALUES (?, ?, ?, 5000)', (s, d, 'EQ'))
        self.rank(c, DAYS[E], f'{DAYS[E - 1]} 22:40+05:30')
        c.commit()
        monkeypatch.setattr(db_compat, 'connect', lambda: c)
        monkeypatch.setattr(c, 'close', lambda: None)
        return c

    @staticmethod
    def rank(c, session, generated):
        for r in BUYS:
            c.execute('INSERT INTO unified_recommendations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', (
                r['symbol'], session, generated, r['score'], 'Strong Buy', 'SWING', 95, 110, r['sector']))

    def go(self, monkeypatch, *args):
        monkeypatch.setattr(sys, 'argv', ['shortlist.py', *args])
        return S.main()

    def test_without_persist_nothing_is_written(self, con, monkeypatch):
        assert self.go(monkeypatch) == 0
        assert con.execute('SELECT count(*) FROM app_settings').fetchone()[0] == 0

    def test_saves_once_per_session_and_grades(self, con, monkeypatch):
        assert self.go(monkeypatch, '--persist', '--blocked', 'S00,S03') == 0
        saved = S._read(con, S.KEY, None)
        assert [p['symbol'] for p in saved['places']][:3] == ['S01', 'S02', 'S04'] and len(saved['places']) == 10
        assert 'S00' not in str(S._read(con, S.POOLS_KEY, None))
        assert self.go(monkeypatch, '--persist') == 0
        assert S._read(con, S.KEY, None) == saved
        assert self.go(monkeypatch, '--grade', '--persist') == 0
        assert S._read(con, S.RECORD_KEY, None) is None          # its first session has not traded yet
        for s in ['NIFTY50', *(r['symbol'] for r in BUYS)]:
            con.execute('INSERT INTO stock_ohlcv VALUES (?, ?, 100, 101, 99, 100, 0)', (s, DAYS[E]))
        assert self.go(monkeypatch, '--grade', '--persist') == 0
        record = S._read(con, S.RECORD_KEY, None)
        assert (record['session_no'], record['result'], record['open']) == (1, pytest.approx(-0.5), 10)

    def test_a_ranking_after_the_open_saves_no_pool_for_the_random_lists(self, con, monkeypatch):
        con.execute('UPDATE unified_recommendations SET generated_at = ?', (f'{DAYS[E]} 10:00+05:30',))
        assert self.go(monkeypatch, '--persist') == 0
        assert S._read(con, S.KEY, None)['places'] == [] and S._read(con, S.POOLS_KEY, None) is None

    def test_changed_rules_are_refused(self, con, monkeypatch):
        assert self.go(monkeypatch, '--persist') == 0
        monkeypatch.setattr(S, 'PROTOCOL', {**S.PROTOCOL, 'places': 12})
        assert self.go(monkeypatch, '--persist') == 2
