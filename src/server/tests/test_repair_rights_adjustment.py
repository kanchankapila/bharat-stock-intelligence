"""AF-20261203-07: scripts/repair/repair_rights_adjustment.py back-adjusts stock_ohlcv for NSE-declared
rights issues by the theoretical ex-rights price (TERP) factor, once, and only where the stored series
still carries no basis step at the ex-date. Live 2026-12-03: TIL 2024-03-26 (rights 28:10 at par, a
-72% day), NAGREEKEXP 2024-01-30 and AKG 2022-12-16 read as crashes. Throwaway schema only (pg_conn)."""
import csv
import importlib.util
import os
from datetime import date, timedelta

import pytest

from pg_test_support import write_fake_dump

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))


def _load():
    path = os.path.join(REPO, 'scripts', 'repair', 'repair_rights_adjustment.py')
    spec = importlib.util.spec_from_file_location('repair_rights_adjustment', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize('subject,fv,expected', [
    ('Rights 28:10 @ Premium Rs 0/-', 10, (28, 10, 10.0)),
    ('Rights 3:2 @ Premium Rs 15/-', 2, (3, 2, 17.0)),
    (' Rights 1:5@ Premium Rs 10/-', 10, (1, 5, 20.0)),
    ('Rights Issue 30:37@ Premium Rs 53/-', 1, (30, 37, 54.0)),
    ('Rights 1:11.10 @ Premium Rs 0/-', 10, (1, 11.1, 10.0)),
    ('Rights 2:5 @ Par', 5, (2, 5, 5.0)),
    ('Rights 1:4 @ Discount Rs 2/-', 10, (1, 4, 8.0)),
    ('Rights 2:3', 10, None),                              # no issue price: cannot be computed
    ('Rights - 7 Ccps And 7 Warrants:40', 10, None),       # not equity shares
])
def test_parse_rights_terms(subject, fv, expected):
    got = _load().parse_rights(subject, fv)
    assert got == (pytest.approx(expected) if expected else None)


def test_terp_factor_matches_til_and_is_one_when_out_of_the_money():
    m = _load()
    assert m.terp_factor(28, 10, 10.0, 557.6) == pytest.approx((10 * 557.6 + 28 * 10) / 38 / 557.6)
    assert m.terp_factor(1, 4, 120.0, 100.0) is None     # issue price above the market: nothing to adjust


@pytest.fixture
def dump(tmp_path):
    return write_fake_dump(tmp_path, 'stock_ohlcv', 'ohlcv_adjustment_factors')


D0 = date(2024, 3, 18)
D = [D0 + timedelta(days=i) for i in range(10)]
EX = D[5]
F = (10 * 100.0 + 28 * 10) / 38 / 100.0                 # 28:10 at Rs 10 on a Rs 100 cum close


def _seed(conn, tmp_path):
    conn.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE, open FLOAT8, high FLOAT8, "
                 "low FLOAT8, close FLOAT8, volume BIGINT)")
    conn.execute("CREATE TABLE nse_universe_history (symbol TEXT, series TEXT, date DATE, close FLOAT8)")
    conn.execute("CREATE TABLE ohlcv_adjustment_factors (symbol TEXT, ex_date DATE, factor REAL, source TEXT, "
                 "PRIMARY KEY (symbol, ex_date))")
    raw = [100.0] * 5 + [100.0 * F] * 5

    def put(sym, stored):
        for d, r, s in zip(D, raw, stored):
            conn.execute("INSERT INTO nse_universe_history VALUES (?, 'EQ', ?, ?)", (sym, d, r))
            conn.execute("INSERT INTO stock_ohlcv VALUES (?,?,?,?,?,?,1000)", (sym, d, s, s * 1.01, s * 0.99, s))

    put('RGHT', raw)                                     # stored = raw: never adjusted
    put('DONE', [r * (F if d < EX else 1) for d, r in zip(D, raw)])   # already back-adjusted
    put('ODD', [r * (0.5 if d < EX else 1) for d, r in zip(D, raw)])  # some other basis step: hands off
    conn.commit()
    path = tmp_path / 'actions.csv'
    with open(path, 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['symbol', 'series', 'ex_date', 'record_date', 'subject', 'face_value'])
        for sym in ('RGHT', 'DONE', 'ODD'):
            w.writerow([sym, 'EQ', EX.strftime('%d-%b-%Y'), '', 'Rights 28:10 @ Premium Rs 0/-', 10])
    return str(path)


def _closes(conn, sym):
    return [round(r[0], 6) for r in conn.execute(
        "SELECT close FROM stock_ohlcv WHERE symbol = ? ORDER BY date", (sym,)).fetchall()]


def test_unadjusted_rights_back_adjusted_once_and_recorded(pg_conn, dump, tmp_path):
    m, path = _load(), _seed(pg_conn, tmp_path)
    before = {s: _closes(pg_conn, s) for s in ('RGHT', 'DONE', 'ODD')}
    assert m.main(['--actions', path, '--apply', '--dump-path', dump], conn=pg_conn) == 0
    got = _closes(pg_conn, 'RGHT')
    assert got == [round(100.0 * F, 6)] * 10                              # no step left at the ex-date
    assert _closes(pg_conn, 'DONE') == before['DONE'] and _closes(pg_conn, 'ODD') == before['ODD']
    rows = {(r[0], r[2]) for r in pg_conn.execute(
        "SELECT symbol, ex_date, source FROM ohlcv_adjustment_factors").fetchall()}
    assert rows == {('RGHT', 'nse_rights_terp'), ('DONE', 'nse_rights_terp')}   # ODD's basis is unexplained
    vol = pg_conn.execute("SELECT volume FROM stock_ohlcv WHERE symbol='RGHT' AND date = ?", (D[0],)).fetchone()[0]
    assert vol == round(1000 / F)
    assert m.main(['--actions', path, '--apply', '--dump-path', dump], conn=pg_conn) == 0
    assert _closes(pg_conn, 'RGHT') == got, 'second run must change nothing'


def test_dry_run_writes_nothing(pg_conn, tmp_path, capsys):
    m, path = _load(), _seed(pg_conn, tmp_path)
    before = _closes(pg_conn, 'RGHT')
    assert m.main(['--actions', path], conn=pg_conn) == 0
    out = capsys.readouterr().out
    assert 'stock_ohlcv[RGHT]: would update 5' in out and 'basis_mismatch' in out
    assert _closes(pg_conn, 'RGHT') == before


def test_history_adjusted_by_our_own_snapped_factor_is_rebased_to_terp(pg_conn, dump, tmp_path):
    """BALKRISHNA 2024-03-15, CALSOFT, GENESYS, RSWM: ohlcv_adjust snapped the rights gap to a clean ratio
    (2/3, 3/5, 5/8) and wrote it as bhavcopy_prev_close; the history carries that step, not the TERP one.
    A step with no factor row of ours behind it (ODD) stays unexplained and untouched."""
    m, path = _load(), _seed(pg_conn, tmp_path)
    snap = 0.5
    pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('ODD', ?, ?, 'bhavcopy_prev_close')", (EX, snap))
    pg_conn.commit()
    assert m.main(['--actions', path, '--apply', '--dump-path', dump], conn=pg_conn) == 0
    assert _closes(pg_conn, 'ODD') == [round(100.0 * F, 6)] * 10          # no step left at the ex-date
    row = pg_conn.execute("SELECT factor, source FROM ohlcv_adjustment_factors WHERE symbol='ODD'").fetchone()
    assert row[0] == pytest.approx(F, rel=1e-6) and row[1] == 'nse_rights_terp'
    vol = pg_conn.execute("SELECT volume FROM stock_ohlcv WHERE symbol='ODD' AND date = ?", (D[0],)).fetchone()[0]
    assert vol == round(1000 / (F / snap))
    again = _closes(pg_conn, 'ODD')
    assert m.main(['--actions', path, '--apply', '--dump-path', dump], conn=pg_conn) == 0
    assert _closes(pg_conn, 'ODD') == again, 'second run must change nothing'


def test_a_named_unexplained_step_is_rebased_to_terp_and_recorded(pg_conn, dump, tmp_path):
    """ASIANTILES 2022-04-11, KESORAMIND 2021-09-16, VIKASECO 2021-06-09: a provider's own rights step,
    with no factor row of ours and nothing else declared near the date (NSE and TEJ). Only when named."""
    m, path = _load(), _seed(pg_conn, tmp_path)
    assert m.main(['--actions', path, '--rebase', 'ODD', '--apply', '--dump-path', dump], conn=pg_conn) == 0
    assert _closes(pg_conn, 'ODD') == [round(100.0 * F, 6)] * 10
    row = pg_conn.execute("SELECT factor, source FROM ohlcv_adjustment_factors WHERE symbol='ODD'").fetchone()
    assert row[0] == pytest.approx(F, rel=1e-6) and row[1] == 'nse_rights_terp'
