"""AF-20261008-37: scripts/repair/repair_unadjusted_splits.py back-adjusts stock_ohlcv bars left
on the pre-split basis, once, and only where a factor's seam is still visible in the data.
Throwaway schema only (pg_conn); never production."""
import importlib.util
import os
from datetime import date, timedelta

import pytest

from pg_test_support import write_fake_dump

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))


def _load():
    path = os.path.join(REPO, 'scripts', 'repair', 'repair_unadjusted_splits.py')
    spec = importlib.util.spec_from_file_location('repair_unadjusted_splits', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def dump(tmp_path):
    return write_fake_dump(tmp_path, 'stock_ohlcv')


D0 = date(2026, 9, 1)


def _days(n):
    return [D0 + timedelta(days=i) for i in range(n)]


def _seed(conn):
    conn.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE, open FLOAT8, high FLOAT8, "
                 "low FLOAT8, close FLOAT8, volume BIGINT, is_suspect BIGINT DEFAULT 0, "
                 "adjustment_basis TEXT DEFAULT 'nse_bhavcopy_raw')")
    conn.execute("CREATE TABLE ohlcv_adjustment_factors (symbol TEXT, ex_date DATE, factor REAL, source TEXT)")
    conn.execute("CREATE TABLE stock_corporate_action_history (symbol TEXT, action_type TEXT, "
                 "record_date DATE, ratio_factor REAL)")
    d = _days(12)

    def bars(sym, closes, vols=None):
        for i, c in enumerate(closes):
            v = 1000 if vols is None else vols[i]
            conn.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) "
                         "VALUES (?,?,?,?,?,?,?)", (sym, d[i], c, c * 1.01, c * 0.99, c, v))

    # SPLT: 1:2 split on d[6]; every earlier bar is on the old basis.
    bars('SPLT', [100] * 6 + [50] * 6)
    conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('SPLT', ?, 0.5, 'mc')", (d[6],))
    # CRSH: a real -50% crash with no corporate action anywhere.
    bars('CRSH', [100] * 6 + [50] * 6)
    # MISM: -50% two days from a 1:5 factor -- the ratio does not match, leave it.
    bars('MISM', [100] * 6 + [50] * 6)
    conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('MISM', ?, 0.2, 'mc')", (d[6],))
    # SEAM (CHOICEIN 2024-02-19 shape): adjusted history, ONE raw old-basis bar, then the ex-date.
    bars('SEAM', [50] * 5 + [100] + [50] * 6)
    conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('SEAM', ?, 0.5, 'mc')", (d[6],))
    # PHAN (KRISHANA 2026-06-26 shape): a zero-volume bar already on the new basis before the seam.
    bars('PHAN', [100] * 4 + [50] + [100] + [50] * 6, vols=[1000] * 4 + [0] + [1000] * 7)
    conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('PHAN', ?, 0.5, 'mc')", (d[6],))
    conn.commit()
    return d


def _snap(conn):
    return {(r[0], date.fromisoformat(str(r[1])[:10])): (round(r[2], 6), r[3]) for r in conn.execute(
        "SELECT symbol, date, close, volume FROM stock_ohlcv").fetchall()}


def test_split_gap_backward_adjusted_exactly_once(pg_conn, dump):
    m, d = _load(), _seed(pg_conn)
    assert m.main(['--apply', '--dump-path', dump], conn=pg_conn) == 0
    s = _snap(pg_conn)
    assert [s[('SPLT', x)] for x in d] == [(50.0, 2000)] * 6 + [(50.0, 1000)] * 6
    assert m.main(['--apply', '--dump-path', dump], conn=pg_conn) == 0
    assert _snap(pg_conn) == s, 'second run must change nothing'


def test_rewritten_bars_are_relabelled_split_only_and_untouched_bars_keep_their_label(pg_conn, dump):
    # KAPSTON/SPAL 2026-12: the repair rescaled prices but left adjustment_basis at nse_bhavcopy_raw, so a bar
    # that equals raw x factor still claimed to be raw. Bars at or after the ex-date are already on the new basis.
    m, d = _load(), _seed(pg_conn)
    assert m.main(['--apply', '--dump-path', dump], conn=pg_conn) == 0
    got = {date.fromisoformat(str(r[0])[:10]): r[1] for r in pg_conn.execute(
        "SELECT date, adjustment_basis FROM stock_ohlcv WHERE symbol = 'SPLT'").fetchall()}
    assert [got[x] for x in d[:6]] == ['split_only'] * 6
    assert [got[x] for x in d[6:]] == ['nse_bhavcopy_raw'] * 6
    other = {r[0] for r in pg_conn.execute("SELECT adjustment_basis FROM stock_ohlcv WHERE symbol = 'CRSH'").fetchall()}
    assert other == {'nse_bhavcopy_raw'}, 'a symbol the repair did not touch keeps its label'


def test_crash_and_ratio_mismatch_untouched(pg_conn, dump):
    m, d = _load(), _seed(pg_conn)
    before = _snap(pg_conn)
    assert m.main(['--apply', '--dump-path', dump], conn=pg_conn) == 0
    after = _snap(pg_conn)
    for sym in ('CRSH', 'MISM'):
        assert [after[(sym, x)] for x in d] == [before[(sym, x)] for x in d]


def test_single_raw_bar_inside_adjusted_history(pg_conn, dump):
    m, d = _load(), _seed(pg_conn)
    assert m.main(['--apply', '--dump-path', dump], conn=pg_conn) == 0
    s = _snap(pg_conn)
    assert [s[('SEAM', x)][0] for x in d] == [50.0] * 12
    assert s[('SEAM', d[5])][1] == 2000 and s[('SEAM', d[4])][1] == 1000


def test_new_basis_phantom_bar_not_adjusted(pg_conn, dump):
    m, d = _load(), _seed(pg_conn)
    assert m.main(['--apply', '--dump-path', dump], conn=pg_conn) == 0
    s = _snap(pg_conn)
    assert [s[('PHAN', x)][0] for x in d] == [50.0] * 12


def test_dry_run_changes_nothing_and_reports_counts(pg_conn, capsys):
    m, _ = _load(), _seed(pg_conn)
    before = _snap(pg_conn)
    assert m.main([], conn=pg_conn) == 0
    out = capsys.readouterr().out
    assert 'stock_ohlcv[SPLT]: would update 6' in out
    assert 'stock_ohlcv[SEAM]: would update 1' in out
    assert 'ratio_mismatch' in out and 'CRSH' not in out
    assert _snap(pg_conn) == before


@pytest.mark.parametrize('extra', [[], ['--dump-path', 'Z:/no/such/file.dump']])
def test_apply_refuses_without_dump(pg_conn, extra):
    m, _ = _load(), _seed(pg_conn)
    before = _snap(pg_conn)
    assert m.main(['--apply'] + extra, conn=pg_conn) == 2
    assert _snap(pg_conn) == before


def test_moneycontrol_ratio_preferred_over_snapped_heuristic(pg_conn, dump):
    """KAPSTON 2026-03-06: the table holds the heuristic 0.7 (snapped off a day that also moved),
    MoneyControl holds the declared 1:2 bonus, 2/3. The seam is exactly 2/3 -- applying 0.7 would
    leave a -5% step in the history."""
    m, d = _load(), _seed(pg_conn)
    for i, c in enumerate([90.0] * 6 + [60.0] * 6):
        pg_conn.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) "
                        "VALUES ('BONS', ?, ?, ?, ?, ?, 300)", (d[i], c, c * 1.01, c * 0.99, c))
    pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('BONS', ?, 0.7, 'bhavcopy_prev_close')", (d[6],))
    pg_conn.execute("INSERT INTO stock_corporate_action_history VALUES ('BONS', 'bonus', ?, 0.6666667)", (d[6],))
    pg_conn.commit()
    assert m.main(['--apply', '--dump-path', dump], conn=pg_conn) == 0
    s = _snap(pg_conn)
    assert [round(s[('BONS', x)][0], 3) for x in d] == [60.0] * 12


def test_undeclared_circuit_band_factor_not_applied(pg_conn, dump):
    """AKI 2025-07-07: ohlcv_adjust stored 1.2 for a +20% upper-circuit run. A price-only factor
    inside the circuit band with no declared action is indistinguishable from a circuit day."""
    m, d = _load(), _seed(pg_conn)
    closes = [10.0] * 6 + [12.0, 14.4, 17.28] + [17.28] * 3
    for i, c in enumerate(closes):
        lo = c if i < 6 else c * 0.999
        pg_conn.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) "
                        "VALUES ('CIRC', ?, ?, ?, ?, ?, 500)", (d[i], c, c, lo, c))
    pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('CIRC', ?, 1.2, 'bhavcopy_prev_close')", (d[6],))
    pg_conn.commit()
    before = _snap(pg_conn)
    assert m.main(['--apply', '--dump-path', dump], conn=pg_conn) == 0
    after = _snap(pg_conn)
    assert [after[('CIRC', x)] for x in d] == [before[('CIRC', x)] for x in d]


def test_update_lands_on_compressed_hypertable_chunks(pg_conn, tmp_path):
    """The production path: stock_ohlcv is a hypertable compressed by symbol. The keyed UPDATE must
    reach rows inside compressed chunks, in the one transaction, and a second run change nothing."""
    if not pg_conn.execute("SELECT 1 FROM pg_extension WHERE extname = 'timescaledb'").fetchall():
        pytest.skip('timescaledb not installed in the test database')
    m, d = _load(), _seed(pg_conn)
    pg_conn.execute("SELECT public.create_hypertable('stock_ohlcv', 'date', chunk_time_interval => INTERVAL '3 days', "
                    "migrate_data => true)")
    pg_conn.execute("ALTER TABLE stock_ohlcv SET (timescaledb.compress, timescaledb.compress_segmentby = 'symbol', "
                    "timescaledb.compress_orderby = 'date DESC')")
    n = len(pg_conn.execute("SELECT public.compress_chunk(c) FROM public.show_chunks('stock_ohlcv') c").fetchall())
    pg_conn.commit()
    assert n >= 3
    chunks = [r[0].split('.')[-1] for r in pg_conn.execute(
        "SELECT c::text FROM public.show_chunks('stock_ohlcv') c").fetchall()]
    before = _snap(pg_conn)
    for held in ([], chunks, chunks[:-2] + chunks[-1:] + ['compress_hyper_9_1_chunk']):
        short = write_fake_dump(tmp_path, 'stock_ohlcv', *held)
        assert m.main(['--apply', '--dump-path', short], conn=pg_conn) == 2
    assert _snap(pg_conn) == before
    dump = write_fake_dump(tmp_path, 'stock_ohlcv', 'compress_hyper_9_1_chunk', *chunks)
    assert m.main(['--apply', '--dump-path', dump], conn=pg_conn) == 0
    s = _snap(pg_conn)
    assert [s[('SPLT', x)] for x in d] == [(50.0, 2000)] * 6 + [(50.0, 1000)] * 6
    assert m.main(['--apply', '--dump-path', dump], conn=pg_conn) == 0
    assert _snap(pg_conn) == s


def test_history_already_on_new_basis_far_from_ex_date_is_not_adjusted_twice():
    """AF-20261112-12: TRENT's backfill was already adjusted for its 2026-06-04 bonus (raw 5113,
    stored 3408.67 = raw x 2/3), raw bhavcopy bars were appended from 2025-05-12, and the 10-10
    run multiplied every bar before the ex-date by 2/3 -- the pre-2025-05-12 segment twice. The
    inverse seam is 13 months from the ex-date, outside WINDOW_DAYS, so only the raw close can tell
    an adjusted bar from an unadjusted one."""
    m = _load()
    d = _days(40)
    f = 2 / 3
    raw = {x: (150.0 if i < 30 else 100.0) for i, x in enumerate(d)}
    stored = [100.0] * 10 + [150.0] * 20 + [100.0] * 10      # 0-9 already x f, 10-29 raw, 30+ new basis
    series = [(x, c, c, c, c, 1000) for x, c in zip(d, stored)]
    acts = m.find_actions(series, [(d[30], [f], True)], raw=raw)
    assert acts[0]['dates'] == d[10:30]
    assert m.multipliers(acts) == {x: f for x in d[10:30]}


def test_symbols_filter_limits_the_repair(pg_conn, dump):
    """AF-20261202-11: the 2026-12-02 dry-run proposed a full-history factor for VCL (0.6 on 2021-12-27)
    that neither TEJ nor Yahoo supports, beside three verified ones; without a filter, applying the
    verified three also applied the unverified one."""
    m, d = _load(), _seed(pg_conn)
    pg_conn.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) "
                    "SELECT 'SPL2', date, open, high, low, close, volume FROM stock_ohlcv WHERE symbol = 'SPLT'")
    pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('SPL2', ?, 0.5, 'mc')", (d[6],))
    pg_conn.commit()
    assert m.main(['--apply', '--dump-path', dump, '--symbols', 'SPLT'], conn=pg_conn) == 0
    s = _snap(pg_conn)
    assert s[('SPLT', d[0])] == (50.0, 2000), 'the named symbol is repaired'
    assert s[('SPL2', d[0])] == (100.0, 1000), 'an unnamed symbol is left alone'


@pytest.mark.parametrize("source,adjusted", [("declared_action_seam", True), ("bhavcopy_prev_close", False)])
def test_in_band_demerger_factor_applies_only_when_a_declared_action_made_it(pg_conn, dump, source, adjusted):
    """ALLCARGO 2023-04-18 (0.752), BEML, GFLLIMITED, SCI: demerger seams that ohlcv_adjust promotes only
    beside a declared corporate action sat unapplied, because the circuit-band guard looked for a split or
    bonus declaration and a demerger is neither."""
    m, d = _load(), _seed(pg_conn)
    closes = [100.0] * 6 + [78.0] * 6
    for i, c in enumerate(closes):
        pg_conn.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) "
                        "VALUES ('DMRG', ?, ?, ?, ?, ?, 500)", (d[i], c, c * 1.01, c * 0.99, c))
    pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('DMRG', ?, 0.78, ?)", (d[6], source))
    pg_conn.commit()
    before = _snap(pg_conn)
    assert m.main(['--apply', '--dump-path', dump], conn=pg_conn) == 0
    after = _snap(pg_conn)
    if adjusted:
        assert after[('DMRG', d[0])][0] == pytest.approx(78.0, rel=1e-4)
        assert after[('DMRG', d[8])] == before[('DMRG', d[8])]
    else:
        assert [after[('DMRG', x)] for x in d] == [before[('DMRG', x)] for x in d]


# ── --auto (owner decision 2026-12-12, AF-20261211-03): only what TEJ confirms, nothing else ────────

def _changed(before, after):
    return {k[0] for k in before if before[k] != after[k]}


def test_auto_repairs_only_symbols_whose_actions_tej_confirms(pg_conn, dump):
    m, d = _load(), _seed(pg_conn)
    before = _snap(pg_conn)
    assert m.main(['--auto', '--apply', '--dump-path', dump], conn=pg_conn,
                  confirm=lambda sym, a: sym == 'SPLT') == 0
    assert _changed(before, _snap(pg_conn)) == {'SPLT'}


def test_auto_leaves_everything_manual_when_tej_confirms_nothing(pg_conn, dump, capsys):
    m, d = _load(), _seed(pg_conn)
    before = _snap(pg_conn)
    assert m.main(['--auto', '--apply', '--dump-path', dump], conn=pg_conn,
                  confirm=lambda sym, a: False) == 0
    assert _snap(pg_conn) == before
    assert 'left manual' in capsys.readouterr().out


def test_auto_holds_a_symbol_whose_seam_does_not_match_its_factor(pg_conn, dump):
    m, d = _load(), _seed(pg_conn)
    before = _snap(pg_conn)
    m.main(['--auto', '--apply', '--dump-path', dump], conn=pg_conn, confirm=lambda sym, a: True)
    assert 'MISM' not in _changed(before, _snap(pg_conn))


def test_tej_confirms_needs_the_same_factor_inside_the_window(pg_conn):
    m = _load()
    act = {'ex': date(2026, 12, 10), 'factor': 0.2}
    assert m.tej_confirms([(date(2026, 12, 10), 0.2)], act)
    assert m.tej_confirms([(date(2026, 12, 8), 0.2)], act)
    assert not m.tej_confirms([(date(2026, 12, 10), 0.25)], act)
    assert not m.tej_confirms([(date(2026, 11, 20), 0.2)], act)
    assert not m.tej_confirms([], act)


def test_an_unreachable_tej_confirms_nothing_and_fails_the_run(pg_conn, dump, monkeypatch):
    m, d = _load(), _seed(pg_conn)
    import repair_tej_truth as tej

    def boom(sym):
        raise RuntimeError('TEJ answered HTTP 503')
    monkeypatch.setattr(tej, 'fetch_actions', boom)
    before = _snap(pg_conn)
    assert m.main(['--auto', '--apply', '--dump-path', dump], conn=pg_conn) == 1
    assert _snap(pg_conn) == before


def test_auto_takes_the_newest_verified_dump_and_refuses_without_one(pg_conn, tmp_path, monkeypatch):
    import os, time
    m, d = _load(), _seed(pg_conn)
    monkeypatch.setenv('PG_BACKUP_DIR', str(tmp_path))
    before = _snap(pg_conn)
    assert m.main(['--auto', '--apply'], conn=pg_conn, confirm=lambda s, a: True) == 2
    assert _snap(pg_conn) == before
    stale = tmp_path / 'bharat_intel_20261101_231500.dump'
    stale.write_bytes(b'PGDMP\x01\x0e\x00' + b'\x00' * 64)
    os.utime(stale, (time.time() - 40 * 3600,) * 2)
    (tmp_path / 'bharat_intel_20261212_105844.dump.partial').write_bytes(b'PGDMP' + b'\x00' * 64)
    (tmp_path / 'bharat_intel_20261212_000000.dump').write_bytes(b'not a dump')
    assert m.find_recent_dump() is None
    write_fake_dump(tmp_path, 'stock_ohlcv', name='bharat_intel_20261212_110000.dump')
    assert m.find_recent_dump() == str(tmp_path / 'bharat_intel_20261212_110000.dump')
    assert m.main(['--auto', '--apply'], conn=pg_conn, confirm=lambda sym, a: sym == 'SPLT') == 0
    assert _changed(before, _snap(pg_conn)) == {'SPLT'}


def test_auto_holds_a_symbol_that_also_shows_an_unreviewed_seam(pg_conn, dump):
    m = _load()
    pg_conn.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE, open FLOAT8, high FLOAT8, "
                    "low FLOAT8, close FLOAT8, volume BIGINT, is_suspect BIGINT DEFAULT 0, "
                 "adjustment_basis TEXT DEFAULT 'nse_bhavcopy_raw')")
    pg_conn.execute("CREATE TABLE ohlcv_adjustment_factors (symbol TEXT, ex_date DATE, factor REAL, source TEXT)")
    pg_conn.execute("CREATE TABLE stock_corporate_action_history (symbol TEXT, action_type TEXT, "
                    "record_date DATE, ratio_factor REAL)")
    days = [D0 + timedelta(days=i) for i in range(30)]
    closes = [100] * 9 + [50] * 11 + [25] * 10
    for dd, c in zip(days, closes):
        pg_conn.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) "
                        "VALUES ('TWOA',?,?,?,?,?,1000)", (dd, c, c * 1.01, c * 0.99, c))
    pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('TWOA', ?, 0.2, 'mc')", (days[9],))   # 0.5 seen
    pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('TWOA', ?, 0.5, 'mc')", (days[20],))  # clean
    pg_conn.commit()
    before = _snap(pg_conn)
    m.main(['--auto', '--apply', '--dump-path', dump], conn=pg_conn, confirm=lambda sym, a: True)
    assert _snap(pg_conn) == before
    m.main(['--apply', '--dump-path', dump], conn=pg_conn)
    assert _snap(pg_conn) != before, 'the manual run still repairs the clean action'


def test_scheduled_entry_runs_the_repair_in_auto_apply_mode(monkeypatch):
    import runpy, sys
    _load()
    sys.path.insert(0, os.path.join(REPO, 'scripts', 'repair'))
    import repair_unadjusted_splits as rus
    seen = []
    monkeypatch.setattr(sys, 'argv', ['auto_split_repair.py'])
    monkeypatch.setattr(rus, 'main', lambda argv=None, conn=None, confirm=None: seen.append(argv) or 0)
    monkeypatch.setattr('db_compat.connect', lambda: (_ for _ in ()).throw(RuntimeError('no database')))
    with pytest.raises(SystemExit) as e:
        runpy.run_path(os.path.join(REPO, 'src', 'server', 'auto_split_repair.py'), run_name='__main__')
    assert e.value.code == 0 and seen == [['--auto', '--apply']]


def test_a_declared_bonus_without_a_factor_triggers_the_factor_scan(pg_conn, monkeypatch):
    """AF-20261220-10: factors were stored weekly, so CHOICEIN's 18 Dec bonus read as a -49% day in the ranking."""
    import auto_split_repair as asr
    import ohlcv_adjust
    calls = []
    monkeypatch.setattr(ohlcv_adjust, 'scan', lambda conn, persist=False: calls.append(persist))
    mc = []
    monkeypatch.setattr(ohlcv_adjust, 'cross_validate_with_mc_actions', lambda conn, persist=False: mc.append(persist))
    pg_conn.execute("CREATE TABLE corporate_actions (symbol TEXT, ex_date TEXT, action_type TEXT)")
    pg_conn.execute("CREATE TABLE ohlcv_adjustment_factors (symbol TEXT, ex_date TEXT, factor REAL)")
    pg_conn.execute("CREATE TABLE nse_universe_history (symbol TEXT, date DATE)")
    pg_conn.execute("INSERT INTO nse_universe_history VALUES ('X', '2026-12-18')")
    pg_conn.execute("INSERT INTO corporate_actions VALUES ('DIV', '2026-12-18', 'DIVIDEND'), ('OLD', '2026-10-01', 'SPLIT'), "
                    "('FUTURE', '2026-12-23', 'BONUS'), ('DONE', '2026-12-17', 'SPLIT')")
    pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('DONE', '2026-12-17', 0.5)")
    assert asr.refresh_factors(pg_conn) == [] and calls == []
    pg_conn.execute("INSERT INTO corporate_actions VALUES ('CHOICEIN', '2026-12-18', 'BONUS')")
    assert asr.refresh_factors(pg_conn) == ['CHOICEIN'] and calls == [True]
    assert mc == [True, True]      # every evening: an action during a trading pause is only visible once trading resumes


def test_auto_run_without_a_dump_passes_when_nothing_needs_repair_and_refuses_when_something_does(monkeypatch, capsys):
    """2026-12-21: a missed nightly backup failed ml-daily-ops although no split was waiting for repair."""
    m = _load()
    writes = []
    class Con:
        def rollback(self): pass
        def commit(self): pass
        def execute(self, sql, params=()):
            writes.append(sql)
            class R:
                rowcount = 0
                def fetchall(self): return [[3]]
            return R()
    monkeypatch.setattr(m, 'find_recent_dump', lambda: None)
    monkeypatch.setattr(m, 'plan', lambda *a: ([], []))
    assert m.main(['--auto', '--apply'], conn=Con(), confirm=lambda s, a: True) == 0
    monkeypatch.setattr(m, 'plan', lambda *a: ([m.Op('x', 'adjust', 'SELECT 3', 'UPDATE x')], []))
    assert m.main(['--auto', '--apply'], conn=Con(), confirm=lambda s, a: True) == 2 and writes == []
    assert 'REFUSED' in capsys.readouterr().out
