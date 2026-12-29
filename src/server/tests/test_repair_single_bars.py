"""AF-20261112-12: scripts/repair/repair_single_bars.py fixes stock_ohlcv bars that are partial-day snapshots or
mixed-basis phantoms. The planners are pure; one test runs the real harness on a throwaway schema."""
import importlib.util
import os
import sys
from datetime import date

import pytest

from pg_test_support import write_fake_dump

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))


def _load():
    sys.path.insert(0, os.path.join(REPO, 'scripts', 'repair'))
    path = os.path.join(REPO, 'scripts', 'repair', 'repair_single_bars.py')
    spec = importlib.util.spec_from_file_location('repair_single_bars', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# (open, high, low, close, volume): GOLDIAM 2026-06-15, a snapshot taken before the session ended
RAW = (480.0, 492.0, 464.75, 469.0, 1547840)
SNAP = (480.0, 492.0, 475.20, 483.20, 860800)


def test_bar_fix_replaces_a_partial_snapshot_with_the_official_range_close_and_volume():
    m = _load()
    assert m.bar_fix(SNAP, RAW) == (492.0, 464.75, 469.0, 1547840)
    assert m.bar_fix(RAW, RAW) is None                                              # nothing to fix


def test_bar_fix_refuses_anything_that_is_not_provably_a_raw_basis_snapshot():
    m = _load()
    adjusted = tuple(v * 0.75 for v in SNAP[:4]) + (SNAP[4],)
    assert m.bar_fix(adjusted, RAW) is None                                         # split-adjusted: open differs by the factor
    assert m.bar_fix((480.0, 520.0, 475.2, 483.2, 860800), RAW) is None             # production range wider than official
    assert m.bar_fix((480.0, 492.0, 440.0, 483.2, 860800), RAW) is None
    assert m.bar_fix((470.0, 485.0, 470.0, 483.2, 860800), RAW) is None             # inside the range but another open: not the same session
    assert m.bar_fix(SNAP, (480.0, 492.0, 464.75, None, 5)) is None                 # official row incomplete
    assert m.bar_fix(SNAP, None) is None and m.bar_fix(None, RAW) is None


def test_material_ignores_rounding_but_catches_a_wrong_close_range_or_half_volume():
    m = _load()
    assert m.material((480.0, 492.0, 464.75, 469.0, 1547840), RAW) is False
    assert m.material((480.0, 492.0, 464.75, 469.0, 1546000), RAW) is False         # 0.1% volume rounding (Yahoo vs NSE)
    assert m.material((480.0, 492.0, 464.75, 470.0, 1547840), RAW) is False         # close 0.2% off: below the floor
    assert m.material((480.0, 492.0, 464.75, 474.0, 1547840), RAW) is True          # close 1.1% off
    assert m.material((480.0, 492.0, 475.2, 469.0, 1547840), RAW) is True           # low 2.2% off
    assert m.material((480.0, 492.0, 464.75, 469.0, 860800), RAW) is True           # volume 44% off


def test_rebase_phantom_needs_a_quarantined_mixed_basis_bar():
    m = _load()
    reason = 'absent_from_official_bhavcopy'
    mixed = (14.91, 14.91, 14.91, 138.5, 42600000, 1, reason)                       # CCAVENUE 2026-10-13
    assert m.rebase_phantom(mixed, 10.0) is True
    assert m.rebase_phantom((149.1, 149.1, 149.1, 138.5, 4260000, 1, reason), 10.0) is False   # already rebased
    assert m.rebase_phantom((14.91, 14.91, 14.91, 138.5, 42600000, 0, reason), 10.0) is False  # not quarantined
    assert m.rebase_phantom((14.91, 14.91, 14.91, 138.5, 42600000, 1, 'other'), 10.0) is False
    assert m.rebase_phantom((14.91, 14.91, 14.91, 20.0, 42600000, 1, reason), 10.0) is False   # close not at the new basis


@pytest.fixture
def dump(tmp_path):
    return write_fake_dump(tmp_path, 'stock_ohlcv')


def _seed(conn):
    conn.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE, open FLOAT8, high FLOAT8, low FLOAT8, "
                 "close FLOAT8, volume BIGINT, is_suspect BIGINT DEFAULT 0, suspect_reason TEXT)")
    conn.execute("CREATE TABLE nse_universe_history (symbol TEXT, date DATE, series TEXT, open FLOAT8, "
                 "high FLOAT8, low FLOAT8, close FLOAT8, volume BIGINT)")

    def bar(sym, d, prod, raw=RAW, sus=0):
        conn.execute("INSERT INTO stock_ohlcv VALUES (?,?,?,?,?,?,?,?,NULL)", (sym, d, *prod, sus))
        conn.execute("INSERT INTO nse_universe_history VALUES (?,?,'EQ',?,?,?,?,?)", (sym, d, *raw))

    d1, d2, d3 = date(2026, 6, 15), date(2026, 6, 16), date(2026, 6, 17)
    bar('GOLD', d1, SNAP)                                                            # named bar, partial snapshot
    bar('SWEEP', d2, SNAP)                                                           # found by the sweep
    bar('ROUND', d2, (480.0, 492.0, 464.75, 469.0, 1546000))                         # immaterial: sweep leaves it
    bar('ADJ', d2, tuple(v * 0.75 for v in SNAP[:4]) + (SNAP[4],))                   # adjusted basis: refused
    bar('QUAR', d2, SNAP, sus=1)                                                     # quarantined: sweep skips it
    bar('LATER', d3, SNAP)                                                           # outside the sweep range
    for day in (13, 14):
        conn.execute("INSERT INTO stock_ohlcv VALUES ('CCA',?,?,?,?,?,?,1,'absent_from_official_bhavcopy')",
                     (date(2026, 10, day), 14.91, 14.91, 14.91, 138.5, 42600000))
    conn.execute("INSERT INTO stock_ohlcv VALUES ('CCA',?,?,?,?,?,?,0,NULL)", (date(2026, 10, 16), 138.3, 138.3, 138.3, 138.3, 0))
    conn.commit()
    return d1, d2, d3


def test_apply_end_to_end_is_exact_guarded_and_idempotent(pg_conn, dump):
    m = _load()
    d1, d2, d3 = _seed(pg_conn)
    args = ['--bhavcopy-bar', 'GOLD:2026-06-15', '--sweep-bhavcopy', '2026-06-16:2026-06-16',
            '--rebase-phantom', 'CCA:2026-10-13:2026-10-16:10', '--apply', '--dump-path', dump]
    assert m.main(args, conn=pg_conn) == 0
    row = lambda s, d: tuple(round(v, 4) for v in pg_conn.execute(
        "SELECT open, high, low, close, volume FROM stock_ohlcv WHERE symbol=? AND date=?", (s, d)).fetchone())
    assert row('GOLD', d1) == RAW and row('SWEEP', d2) == RAW
    assert row('ROUND', d2)[4] == 1546000                                            # immaterial rounding left alone
    assert row('ADJ', d2)[0] == round(480.0 * 0.75, 4)                               # refused
    assert row('QUAR', d2) == tuple(round(v, 4) for v in SNAP)                       # quarantined, skipped
    assert row('LATER', d3) == tuple(round(v, 4) for v in SNAP)                      # outside the range
    for day in (13, 14):
        assert row('CCA', date(2026, 10, day)) == (149.1, 149.1, 149.1, 138.5, 4260000)
    assert row('CCA', date(2026, 10, 16)) == (138.3, 138.3, 138.3, 138.3, 0)         # not quarantined: untouched
    before = pg_conn.execute("SELECT symbol, date, open, high, low, close, volume FROM stock_ohlcv ORDER BY 1, 2").fetchall()
    assert m.main(args, conn=pg_conn) == 0
    assert pg_conn.execute("SELECT symbol, date, open, high, low, close, volume FROM stock_ohlcv ORDER BY 1, 2").fetchall() == before


def test_close_floor_widens_the_sweep_for_the_close_only(pg_conn, dump):
    """AF-20261221-12: part-day closes 0.1-0.5% off were below the sweep's fixed floor."""
    m = _load()
    _seed(pg_conn)
    day = date(2026, 6, 18)
    small_close = (480.0, 492.0, 464.75, 470.0, 1547840)                             # close 0.2% off
    small_range = (480.0, 491.0, 464.75, 469.0, 1547840)                             # high 0.2% off, close right
    adjusted = tuple(v * 0.998 for v in RAW[:4]) + (RAW[4],)                         # every price off by one ratio
    for sym, prod in (('CLOSE', small_close), ('RANGE', small_range), ('RATIO', adjusted)):
        pg_conn.execute("INSERT INTO stock_ohlcv VALUES (?,?,?,?,?,?,?,0,NULL)", (sym, day, *prod))
        pg_conn.execute("INSERT INTO nse_universe_history VALUES (?,?,'EQ',?,?,?,?,?)", (sym, day, *RAW))
    pg_conn.commit()
    row = lambda s: tuple(round(v, 4) for v in pg_conn.execute(
        "SELECT open, high, low, close, volume FROM stock_ohlcv WHERE symbol=? AND date=?", (s, day)).fetchone())
    args = ['--sweep-bhavcopy', '2026-06-18:2026-06-18', '--apply', '--dump-path', dump]
    assert m.main(args, conn=pg_conn) == 0
    assert row('CLOSE') == small_close                                               # default floor unchanged
    assert m.main([*args, '--close-floor', '0.001'], conn=pg_conn) == 0
    assert row('CLOSE') == RAW
    assert row('RANGE') == small_range
    assert row('RATIO') == tuple(round(v, 4) for v in adjusted)                      # not provably raw basis: refused


def test_closes_only_leaves_volume_only_bars_alone(pg_conn, dump):
    m = _load()
    _, d2, _ = _seed(pg_conn)
    half_volume = (480.0, 492.0, 464.75, 469.0, 860800)
    pg_conn.execute("INSERT INTO stock_ohlcv VALUES ('VOL',?,?,?,?,?,?,0,NULL)", (d2, *half_volume))
    pg_conn.execute("INSERT INTO nse_universe_history VALUES ('VOL',?,'EQ',?,?,?,?,?)", (d2, *RAW))
    pg_conn.commit()
    row = lambda s: tuple(pg_conn.execute(
        "SELECT open, high, low, close, volume FROM stock_ohlcv WHERE symbol=? AND date=?", (s, d2)).fetchone())
    args = ['--sweep-bhavcopy', '2026-06-16:2026-06-16', '--apply', '--dump-path', dump]
    assert m.main([*args, '--closes-only'], conn=pg_conn) == 0
    assert row('SWEEP') == RAW and row('VOL') == half_volume
    assert m.main(args, conn=pg_conn) == 0
    assert row('VOL') == RAW


def test_official_bars_replaces_only_reviewed_bars_that_are_on_the_raw_basis(pg_conn, dump, tmp_path):
    """AF-20261221-12: bars Yahoo scaled by one ratio for a later dividend or rights issue."""
    m = _load()
    _seed(pg_conn)
    pg_conn.execute("ALTER TABLE stock_ohlcv ADD COLUMN adjustment_basis TEXT")
    pg_conn.execute("CREATE TABLE ohlcv_adjustment_factors (symbol TEXT, ex_date TEXT, factor FLOAT8)")
    pg_conn.execute("CREATE TABLE corporate_actions (symbol TEXT, ex_date TEXT, action_type TEXT)")
    day = date(2026, 6, 18)
    scaled = tuple(v * 0.97 for v in RAW[:4]) + (RAW[4],)
    halved = tuple(v * 0.5 for v in RAW[:4]) + (RAW[4],)
    for sym, prod, sus in (('RIGHTS', scaled, 0), ('FACTOR', scaled, 0), ('BONUS', scaled, 0), ('HALF', halved, 0),
                           ('QUARANT', scaled, 1), ('UNLISTED', scaled, 0), ('PASTSPLIT', scaled, 0)):
        pg_conn.execute("INSERT INTO stock_ohlcv VALUES (?,?,?,?,?,?,?,?,NULL,'split_only')", (sym, day, *prod, sus))
        pg_conn.execute("INSERT INTO nse_universe_history VALUES (?,?,'BE',?,?,?,?,?)", (sym, day, *RAW))
    pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('FACTOR','2026-07-01',0.95), ('PASTSPLIT','2026-06-18',0.5)")
    pg_conn.execute("INSERT INTO corporate_actions VALUES ('BONUS','2026-07-01','bonus'), ('RIGHTS','2026-07-01','OTHER')")
    pg_conn.commit()
    listed = tmp_path / 'listed.csv'
    listed.write_text('symbol,date\n' + ''.join(
        f'{s},2026-06-18\n' for s in ('RIGHTS', 'FACTOR', 'BONUS', 'HALF', 'QUARANT', 'PASTSPLIT', 'NOBAR')))
    row = lambda s: tuple(round(v, 4) for v in pg_conn.execute(
        "SELECT open, high, low, close, volume FROM stock_ohlcv WHERE symbol=? AND date=?", (s, day)).fetchone())
    untouched = {s: row(s) for s in ('FACTOR', 'BONUS', 'HALF', 'QUARANT', 'UNLISTED')}
    args = ['--official-bars', str(listed)]
    assert m.main(args, conn=pg_conn) == 0
    assert row('RIGHTS') == tuple(round(v, 4) for v in scaled)                       # dry-run writes nothing
    args += ['--apply', '--dump-path', dump]
    assert m.main(args, conn=pg_conn) == 0
    assert row('RIGHTS') == RAW and row('PASTSPLIT') == RAW
    assert {s: row(s) for s in untouched} == untouched
    assert m.listed_ops(pg_conn, [('RIGHTS', '2026-06-18')])[0] == []                # a second run changes nothing


def test_adjusted_sweep_puts_the_official_bar_on_the_split_adjusted_scale(pg_conn, dump):
    """AF-20261226-06: part-day bars of stocks with a later split were refused for not being on the raw scale."""
    m = _load()
    _, d2, _ = _seed(pg_conn)
    pg_conn.execute("CREATE TABLE ohlcv_adjustment_factors (symbol TEXT, ex_date TEXT, factor REAL)")
    pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('ADJ','2026-09-01',0.5), ('ADJ','2026-10-01',1.5), ('ADJ','2026-06-16',0.1)")
    half = tuple(v * 0.5 for v in SNAP[:4]) + (SNAP[4],)                             # its factor says 0.25: not on that scale
    pg_conn.execute("INSERT INTO stock_ohlcv VALUES ('MISFIT',?,?,?,?,?,?,0,NULL)", (d2, *half))
    pg_conn.execute("INSERT INTO nse_universe_history VALUES ('MISFIT',?,'EQ',?,?,?,?,?)", (d2, *RAW))
    pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('MISFIT','2026-09-01',0.25)")
    pg_conn.commit()
    row = lambda s: tuple(round(v, 4) for v in pg_conn.execute(
        "SELECT open, high, low, close, volume FROM stock_ohlcv WHERE symbol=? AND date=?", (s, d2)).fetchone())
    args = ['--sweep-bhavcopy', '2026-06-16:2026-06-16', '--adjusted', '--apply', '--dump-path', dump]
    for _ in range(2):
        assert m.main(args, conn=pg_conn) == 0
        assert row('ADJ') == (*(round(v * 0.75, 4) for v in RAW[:4]), round(RAW[4] / 0.75))   # later factors only: 0.5 x 1.5
        assert row('MISFIT') == half
        assert row('SWEEP') == tuple(round(v, 4) for v in SNAP)                      # no factor: the plain sweep's job


def test_adjusted_official_bars_need_a_confirmed_later_bar_and_no_unrecorded_rights_issue(pg_conn, dump, tmp_path):
    """Whole stretches on a wrong scale (LICI May 2025 at twice it, MAHLIFE before its 2025 rights issue) were refused
    for having a later factor. BHARTIARTL's bars before its 2021 rights issue are right and only the factor is missing."""
    m = _load()
    _seed(pg_conn)
    pg_conn.execute("ALTER TABLE stock_ohlcv ADD COLUMN adjustment_basis TEXT")
    pg_conn.execute("CREATE TABLE ohlcv_adjustment_factors (symbol TEXT, ex_date DATE, factor REAL)")
    pg_conn.execute("CREATE TABLE stock_corporate_action_history (symbol TEXT, action_type TEXT, record_date DATE)")
    days = [date(2026, 6, d) for d in (18, 19, 22)]
    at = lambda k: tuple(v * k for v in RAW[:4]) + (round(RAW[4] / k),)
    #            two listed bars, then the bar that anchors them, all as a multiple of the official bar
    stored = {'SPLIT': (1.0, 0.98, 0.5), 'BADFACTOR': (1.0, 1.0, 0.7), 'RIGHTS': (0.98, 0.98, 1.0), 'QUARANT': (1.0, 1.0, 0.5)}
    for sym, ks in stored.items():
        for day, k in zip(days, ks):
            pg_conn.execute("INSERT INTO stock_ohlcv VALUES (?,?,?,?,?,?,?,?,NULL,NULL)",
                            (sym, day, *at(k), int(sym == 'QUARANT' and day != days[2])))
            pg_conn.execute("INSERT INTO nse_universe_history VALUES (?,?,'SM',?,?,?,?,?)", (sym, day, *RAW))
    pg_conn.execute("INSERT INTO nse_universe_history VALUES ('OTHER','2026-12-24','EQ',?,?,?,?,?)", RAW)   # NSE's newest session
    pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('SPLIT','2026-07-01',0.5), ('SPLIT','2027-01-08',0.2), "
                    "('BADFACTOR','2026-07-01',0.5), ('QUARANT','2026-07-01',0.5)")
    pg_conn.execute("INSERT INTO stock_corporate_action_history VALUES ('RIGHTS','rights','2026-06-23'), ('SPLIT','rights','2026-07-01')")
    pg_conn.commit()
    listed = tmp_path / 'listed.csv'
    listed.write_text('symbol,date\n' + ''.join(f'{s},{d}\n' for s in stored for d in days[:2]))
    rows = lambda s: [tuple(round(v, 4) for v in r) for r in pg_conn.execute(
        "SELECT open, high, low, close, volume FROM stock_ohlcv WHERE symbol=? ORDER BY date", (s,)).fetchall()]
    before = {s: rows(s) for s in stored}
    args = ['--official-bars', str(listed), '--adjusted']
    assert m.main(args, conn=pg_conn) == 0
    assert {s: rows(s) for s in stored} == before                                    # dry-run writes nothing
    for _ in range(2):
        assert m.main(args + ['--apply', '--dump-path', dump], conn=pg_conn) == 0
        assert rows('SPLIT') == [tuple(round(v, 4) for v in at(0.5))] * 3            # the split of 2027 has not happened yet
        assert {s: rows(s) for s in stored if s != 'SPLIT'} == {s: v for s, v in before.items() if s != 'SPLIT'}
    assert m.adjusted_ops(pg_conn, [('SPLIT', str(days[0]))])[0] == []               # a second run changes nothing


def test_adjusted_official_bars_correct_a_bar_flagged_for_its_price_and_clear_the_flag(pg_conn, dump, tmp_path):
    """AF-20261229-02: SETCO 2026-06-01 stood at 15.62 against 28.62 at NSE, flagged ohlc_inconsistent. The nightly scan
    re-judges such a flag and cleared IRISDOREME's with the wrong price still in place. Other flags are not about the price."""
    m = _load()
    _seed(pg_conn)
    pg_conn.execute("ALTER TABLE stock_ohlcv ADD COLUMN adjustment_basis TEXT")
    pg_conn.execute("CREATE TABLE ohlcv_adjustment_factors (symbol TEXT, ex_date DATE, factor REAL)")
    pg_conn.execute("CREATE TABLE stock_corporate_action_history (symbol TEXT, action_type TEXT, record_date DATE)")
    reasons = {'BADPRICE': 'ohlc_inconsistent', 'CLOSEDDAY': 'closed session: universe-wide flat zero-volume bar'}
    for sym, reason in reasons.items():
        for day, k, flag in (('2026-06-19', 0.55, 1), ('2026-06-22', 1.0, 0)):
            pg_conn.execute("INSERT INTO stock_ohlcv VALUES (?,?,?,?,?,?,?,?,?,NULL)",
                            (sym, day, *(v * k for v in RAW[:4]), RAW[4], flag, reason if flag else None))
            pg_conn.execute("INSERT INTO nse_universe_history VALUES (?,?,'EQ',?,?,?,?,?)", (sym, day, *RAW))
    pg_conn.commit()
    listed = tmp_path / 'listed.csv'
    listed.write_text('symbol,date\n' + ''.join(f'{s},2026-06-19\n' for s in reasons))
    assert m.main(['--official-bars', str(listed), '--adjusted', '--apply', '--dump-path', dump], conn=pg_conn) == 0
    got = {r[0]: (round(r[1], 4), r[2], r[3]) for r in pg_conn.execute(
        "SELECT symbol, close, is_suspect, suspect_reason FROM stock_ohlcv WHERE date = '2026-06-19' AND symbol IN ('BADPRICE', 'CLOSEDDAY')").fetchall()}
    assert got == {'BADPRICE': (round(RAW[3], 4), 0, None),
                   'CLOSEDDAY': (round(RAW[3] * 0.55, 4), 1, reasons['CLOSEDDAY'])}
