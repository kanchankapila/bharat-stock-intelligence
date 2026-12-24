"""AF-20261221-05: Upstox as a source for scripts/repair/repair_intraday_bad_bars.py. No network, no database."""
import csv
import importlib.util
import json
import os

import pytest

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))


@pytest.fixture
def rep():
    path = os.path.join(REPO, 'scripts', 'repair', 'repair_intraday_bad_bars.py')
    spec = importlib.util.spec_from_file_location('repair_intraday_bad_bars', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Resp:
    status_code, text = 200, ''

    def __init__(self, candles):
        self._c = candles

    def raise_for_status(self):
        pass

    def json(self):
        return {'data': {'candles': self._c}}


def _session(day, scale=1.0):
    """25 bars, newest first as Upstox sends them; the day runs 100 to 124 and closes at 124."""
    out = []
    for i in range(25):
        m = 9 * 60 + 15 + 15 * i
        p = (100 + i) * scale
        out.append([f"{day}T{m // 60:02d}:{m % 60:02d}:00+05:30", p, p, p, p, 100, 0])
    return out[::-1]


def _target(day):
    return {'symbol': 'X', 'd': day, 'z': 0, 'fx': 0, 'n_valid': 25, 'uh': 124, 'ul': 100, 'uc': 124, 'uv': 2500}


def test_newest_first_candles_become_an_ordered_session_that_passes(rep, monkeypatch, tmp_path):
    urls = []
    monkeypatch.setattr(rep.F, '_http_get', lambda u: urls.append(u) or _Resp(
        _session('2026-10-05') if '2026-10' in u else _session('2026-11-06')))
    got = rep.fetch('UPSTOX', 'X', ['2026-10-05', '2026-11-06'], str(tmp_path), 'INE000')
    assert len(urls) == 2                       # one request per calendar month
    bars = got['2026-10-05']
    assert (bars[0]['datetime'], bars[-1]['close'], bars[0]['vwap']) == ('2026-10-05T09:15:00+05:30', 124.0, 100.0)
    assert all(rep.passes(got[d], _target(d)) for d in ('2026-10-05', '2026-11-06'))


def test_a_split_adjusted_day_is_rejected(rep, monkeypatch, tmp_path):
    monkeypatch.setattr(rep.F, '_http_get', lambda u: _Resp(_session('2026-10-05', 0.5)))
    got = rep.fetch('UPSTOX', 'X', ['2026-10-05'], str(tmp_path), 'INE000')
    assert got['2026-10-05'] and not rep.passes(got['2026-10-05'], _target('2026-10-05'))


def test_supplied_targets_still_get_a_rollback_export(rep, monkeypatch, tmp_path):
    (tmp_path / 'targets.json').write_text(json.dumps([_target('2026-10-05')]))
    stored = rep.dt.datetime.fromisoformat('2026-10-05T09:15:00+05:30')

    class Conn:
        def rollback(self):
            pass

        def execute(self, sql, params=()):
            rows = [('X', 'INE000')] if 'isin' in sql else [('X', stored, 1, 1, 1, 1, 1, None, '15m')]
            return type('C', (), {'fetchall': lambda self: rows})()

    monkeypatch.setattr(rep.F, '_http_get', lambda u: _Resp(_session('2026-10-05')))
    rep.step_plan(Conn(), str(tmp_path), ['UPSTOX'])
    with open(tmp_path / 'intraday_original.csv', newline='') as f:
        assert len(list(csv.reader(f))) == 2
    assert json.loads((tmp_path / 'chosen.json').read_text()) == {'X|2026-10-05': 'UPSTOX'}


def _bars(swap=False, volume=100):
    """A rising 25-bar session, each bar opening where the last one closed."""
    out = []
    for i in range(25):
        o, c = 100 + i, 101 + i
        out.append({'open': c if swap else o, 'close': o if swap else c, 'high': c, 'low': o, 'volume': volume})
    return out


DAY = {'n_valid': 25, 'uh': 125, 'ul': 100, 'uc': 125, 'uv': 2500}


def test_a_day_with_open_and_close_swapped_is_rejected(rep):
    # ET's 15m history since mid-2026: range and last close pass, so 1,958 such days were accepted on 2026-12-21.
    assert rep.passes(_bars(), DAY)
    assert not rep.passes(_bars(swap=True), DAY)


def test_a_full_day_of_bars_with_a_third_of_the_volume_is_rejected(rep):
    assert not rep.passes(_bars(volume=32), DAY)
    assert rep.passes(_bars(volume=32), {**DAY, 'uv': None})   # no exchange volume to compare with


def test_et_is_not_a_default_source(rep):
    assert 'ET' not in rep.DEFAULT_SOURCES
