"""An unknown factor name is refused before the price panel loads (AF-20261208-01)."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import factor_backtest as fb  # noqa: E402


@pytest.fixture
def no_panel(monkeypatch):
    def refuse(*_a, **_k):
        raise AssertionError('price panel loaded for an unknown factor')
    monkeypatch.setattr(fb, 'load_price_panel', refuse)


def test_json_run_reports_the_failure_in_the_format_the_job_parser_reads(no_panel, monkeypatch, capsys):
    monkeypatch.setattr(sys, 'argv', ['factor_backtest.py', '--factor', 'no_such_factor', '--json'])
    fb.main()
    out = capsys.readouterr()
    assert json.loads(out.out) == []
    assert out.err.strip() == '[FactorBacktest] no_such_factor: FAILED -- unknown factor'


@pytest.mark.parametrize('extra', [[], ['--picks'], ['--persist-picks', '--json']])
def test_other_modes_exit_with_a_usage_error(no_panel, monkeypatch, capsys, extra):
    monkeypatch.setattr(sys, 'argv', ['factor_backtest.py', '--factor', 'no_such_factor', *extra])
    with pytest.raises(SystemExit) as e:
        fb.main()
    assert e.value.code == 2
    assert 'unknown factor' in capsys.readouterr().err
