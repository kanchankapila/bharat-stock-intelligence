"""AF-20261226-31: scripts/repair/regrade_unified_outcomes.py re-grades stored rows with the resolver's own rule, in a
read-only grading step and a separate guarded write."""
import csv
import importlib.util
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.dirname(__file__))
import outcome_resolver  # noqa: E402
from pg_test_support import write_fake_dump  # noqa: E402
from test_regrade_outcomes_after_sweep import EXIT_DATE, REPO, SIGNAL_DATE, _bars, _db  # noqa: E402

GAP_BAR = (85.0, 88.0, 84.0, 86.0, 100000)       # opens at 85, below the 90 stop


def _load():
    folder = os.path.join(REPO, 'scripts', 'repair')
    sys.path.insert(0, folder)
    spec = importlib.util.spec_from_file_location('regrade_unified_outcomes', os.path.join(folder, 'regrade_unified_outcomes.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _row(conn, sym):
    return tuple(conn.execute("SELECT outcome, exit_price, return_pct, computed_at FROM unified_signal_outcomes WHERE symbol = ?",
                              (sym,)).fetchone())


@pytest.fixture
def world(tmp_path, monkeypatch):
    """OLDRULE was graded by the old rule (a gain at a stop the open had passed); PEND has never been resolved."""
    # These two reads open their own connection to POSTGRES_URL, which is production on a developer's machine.
    monkeypatch.setattr(outcome_resolver, '_intraday_bars', lambda *a, **k: [])
    monkeypatch.setattr(outcome_resolver, 'query_one', lambda *a, **k: None)
    conn = _db()
    for s in ('OLDRULE', 'PEND'):
        _bars(conn, s, GAP_BAR)
        conn.execute("INSERT INTO unified_signals (symbol,signal_date,entry_price,target_price,stop_loss,signal_source,confidence_score) "
                     "VALUES (?,?,NULL,110,90,'TECHNICAL',75)", (s, SIGNAL_DATE))
        conn.execute("INSERT INTO unified_signal_outcomes (unified_signal_id,signal_source,symbol,signal_date,horizon_days,entry_price,"
                     "check_date,exit_price,outcome,return_pct,exit_reason,computed_at) "
                     "SELECT id,'TECHNICAL',symbol,?,1,85.0,?,?,?,?,?,'then' FROM unified_signals WHERE symbol = ?",
                     (SIGNAL_DATE, EXIT_DATE) + ((90.0, 'WIN', 5.58, 'STOP_LOSS') if s == 'OLDRULE' else (None, 'PENDING', None, None)) + (s,))
    conn.commit()
    return conn, str(tmp_path / 'graded.jsonl'), str(tmp_path / 'rb'), write_fake_dump(tmp_path, 'unified_signal_outcomes')


def test_grading_step_writes_nothing_and_resumes(world, capsys):
    m = _load()
    conn, res, _, _ = world
    assert m.main(['--grade-to', res], conn=conn) == 0
    assert _row(conn, 'OLDRULE')[:3] == ('WIN', 90.0, 5.58)
    with open(res, 'a') as f:
        f.write('{"h": 1, "ids": [9')                                          # a crash in the middle of a line
    capsys.readouterr()
    assert m.main(['--grade-to', res], conn=conn) == 0
    assert 'h=1: 0 of 1 left to grade' in capsys.readouterr().out               # done rows are not graded again
    assert sum(len(ids) for _, ids, _ in m.read_results(res)) == 1             # and PEND was never asked for


def test_apply_corrects_the_row_and_keeps_the_old_one(world, capsys):
    m = _load()
    conn, res, rb, dump = world
    m.main(['--grade-to', res], conn=conn)
    assert m.main(['--results', res], conn=conn) == 0
    assert _row(conn, 'OLDRULE')[0] == 'WIN'                                    # dry-run
    assert m.main(['--results', res, '--apply', '--dump-path', dump, '--rollback-prefix', rb], conn=conn) == 0
    outcome, px, ret, computed = _row(conn, 'OLDRULE')
    assert (outcome, px, computed) == ('STOP_LOSS', 85.0, 'then') and ret < 0
    assert _row(conn, 'PEND')[0] == 'PENDING'
    saved = list(csv.DictReader(open(f'{rb}_unified_signal_outcomes.csv')))
    assert [(r['symbol'], r['outcome'], float(r['exit_price'])) for r in saved] == [('OLDRULE', 'WIN', 90.0)]
    capsys.readouterr()
    m.main(['--results', res], conn=conn)
    assert 'h1: unchanged: 1' in capsys.readouterr().out                        # a second run has nothing left


def test_row_changed_after_the_plan_is_left_alone(world):
    m = _load()
    conn, res, _, _ = world
    m.main(['--grade-to', res], conn=conn)
    ops, _ = m.plan(conn, res)
    conn.execute("UPDATE unified_signal_outcomes SET return_pct = 9.9 WHERE symbol = 'OLDRULE'")
    assert conn.execute(ops[0].apply_sql, ops[0].params).rowcount == 0


def test_pending_result_and_exit_time(world):
    m = _load()
    conn, res, _, _ = world
    uid = conn.execute("SELECT id FROM unified_signals WHERE symbol = 'OLDRULE'").fetchone()[0]
    base = [uid, 'TECHNICAL', 'OLDRULE', SIGNAL_DATE, 1, 85.0, EXIT_DATE + ' 03:45:00+00:00', 85.0, 'STOP_LOSS', -0.3,
            'STOP_LOSS', 75, 1.0, -1.0, EXIT_DATE + ' 03:45:00+00:00', 0.0, 0.0, 'long']
    for outcome, n in (('PENDING', 0), ('STOP_LOSS', 1)):
        base[8] = outcome
        with open(res, 'w') as f:
            f.write(json.dumps({'h': 1, 'ids': [uid], 'rows': [base]}))
        ops, _ = m.plan(conn, res)
        assert len(ops) == n
    assert conn.execute(ops[0].apply_sql, ops[0].params).rowcount == 1
    assert str(conn.execute("SELECT CAST(check_date AS text) FROM unified_signal_outcomes WHERE symbol='OLDRULE'").fetchone()[0]) == EXIT_DATE
    assert m.plan(conn, res)[0] == []                                           # the stored exit time reads back as the same instant


def test_a_failed_read_stops_the_chunk_instead_of_grading_without_it(world, monkeypatch):
    m = _load()
    conn, res, _, _ = world

    def down(*a, **k):
        raise OSError('connection lost')
    monkeypatch.setattr(m.R, '_intraday_bars', down)
    with pytest.raises(RuntimeError, match='connection lost'):
        m.main(['--grade-to', res], conn=conn)
    assert list(m.read_results(res)) == []
    assert m.R._intraday_bars is down                                           # the wrappers are taken off again


def test_report_separates_the_rule_from_changed_prices(world):
    m = _load()
    conn, res, _, _ = world
    m.main(['--grade-to', res], conn=conn)
    (_, _, rows), = m.read_results(res)
    new_gross, old_gross, side = rows[0][15:]
    assert (new_gross, round(old_gross, 2), side) == (0.0, 5.88, 'long')
    _, notes = m.plan(conn, res)
    assert 'h1: to update, stop rule changes the result: 1' in notes
    assert any(n.startswith("h1 long: 1 rows") and '100.00% -> 100.00% -> 0.00%' in n for n in notes)


def test_row_that_would_lose_its_15_minute_grade_is_held_back(world):
    m = _load()
    conn, res, _, _ = world
    m.main(['--grade-to', res], conn=conn)
    conn.execute("UPDATE unified_signal_outcomes SET exit_time = ? WHERE symbol = 'OLDRULE'", (EXIT_DATE + ' 03:45:00+00:00',))
    ops, notes = m.plan(conn, res)
    assert ops == [] and 'h1: graded on 15-minute bars, now only daily bars, left alone: 1' in notes


def test_a_listed_wrong_scale_grade_is_corrected_to_the_daily_one(world, tmp_path):
    """AF-20261227-24: 15-minute bars on the pre-rights price scale gave the stored grade, so the daily one replaces it."""
    m = _load()
    conn, res, rb, dump = world
    m.main(['--grade-to', res], conn=conn)
    conn.execute("UPDATE unified_signal_outcomes SET exit_time = ? WHERE symbol = 'OLDRULE'", (EXIT_DATE + ' 03:45:00+00:00',))
    uid = conn.execute("SELECT id FROM unified_signals WHERE symbol = 'OLDRULE'").fetchone()[0]
    listed = tmp_path / 'wrong.json'
    listed.write_text(json.dumps([[1, uid]]))
    assert m.main(['--results', res, '--wrong-scale', str(listed), '--apply', '--dump-path', dump, '--rollback-prefix', rb], conn=conn) == 0
    assert _row(conn, 'OLDRULE')[:2] == ('STOP_LOSS', 85.0)
    assert conn.execute("SELECT exit_time FROM unified_signal_outcomes WHERE symbol = 'OLDRULE'").fetchone()[0] is None


def test_a_listed_grade_with_no_usable_price_goes_back_to_pending(world, tmp_path):
    """AF-20261227-24: the exit day's bar was quarantined after grading; only a listed row loses its grade."""
    m = _load()
    conn, res, rb, dump = world
    uid = conn.execute("SELECT id FROM unified_signals WHERE symbol = 'OLDRULE'").fetchone()[0]
    row = [uid, 'TECHNICAL', 'OLDRULE', SIGNAL_DATE, 1, 85.0, None, None, 'PENDING', None, None, 75, None, None, None, None, None, 'long']
    with open(res, 'w') as f:
        f.write(json.dumps({'h': 1, 'ids': [uid], 'rows': [row]}))
    assert m.plan(conn, res)[0] == []
    listed = tmp_path / 'wrong.json'
    listed.write_text(json.dumps([[1, uid]]))
    assert m.main(['--results', res, '--wrong-scale', str(listed), '--apply', '--dump-path', dump, '--rollback-prefix', rb], conn=conn) == 0
    assert _row(conn, 'OLDRULE')[:3] == ('PENDING', None, None)


def test_recommendation_log_is_regraded_with_a_rollback_file(world, tmp_path, capsys):
    """Same steps for recommendation_log; the day a plan closed (resolved_at) is not touched, open plans are left alone."""
    m = _load()
    conn, _, rb, _ = world
    res, dump = str(tmp_path / 'rec.jsonl'), write_fake_dump(tmp_path, 'recommendation_log')
    conn.executescript("CREATE TABLE recommendation_log (id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT, signal_date DATE, entry_price REAL, "
                       "stop_loss REAL, target_1 REAL, horizon_days INTEGER, outcome TEXT, actual_exit_price REAL, actual_return_pct REAL, "
                       "status TEXT, resolved_at TEXT);")
    for sym, outcome, px, ret in (('OLDRULE', 'WIN', 90.0, 5.58), ('PEND', None, None, None)):
        conn.execute("INSERT INTO recommendation_log (symbol,signal_date,entry_price,stop_loss,target_1,horizon_days,outcome,"
                     "actual_exit_price,actual_return_pct,resolved_at) VALUES (?,?,100,90,110,1,?,?,?,'then')", (sym, SIGNAL_DATE, outcome, px, ret))
    conn.commit()
    table = ['--table', 'recommendation_log']
    row = lambda s: tuple(conn.execute("SELECT outcome, actual_exit_price, actual_return_pct, resolved_at FROM recommendation_log "
                                       "WHERE symbol = ?", (s,)).fetchone())
    assert m.main(table + ['--grade-to', res], conn=conn) == 0
    assert row('OLDRULE') == ('WIN', 90.0, 5.58, 'then')
    assert sum(len(ids) for _, ids, _ in m.read_results(res)) == 1
    apply = table + ['--results', res, '--apply', '--dump-path', dump, '--rollback-prefix', rb]
    assert m.main(apply, conn=conn) == 0
    outcome, px, ret, closed = row('OLDRULE')
    assert (outcome, px, closed) == ('LOSS', 85.0, 'then') and ret < 0
    assert row('PEND')[0] is None
    assert _row(conn, 'OLDRULE')[0] == 'WIN'                                    # the other table is not touched
    with open(f"{rb}_recommendation_log.csv", newline='') as f:
        assert [(r['outcome'], float(r['actual_return_pct'])) for r in csv.DictReader(f)] == [('WIN', 5.58)]
    capsys.readouterr()
    m.main(table + ['--results', res], conn=conn)
    assert 'to update' not in capsys.readouterr().out                           # nothing left to change
