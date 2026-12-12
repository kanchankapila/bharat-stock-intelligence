"""AF-20261211-05: scripts/repair/repair_intraday_vwap.py refills NULL session VWAPs from the stored
bars, by the writer's own rule, and never touches a stored value or a day without its 09:15 bar.
Throwaway schema only (pg_conn); never production."""
import importlib.util
import os
from datetime import datetime, timedelta, timezone

import pytest

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
IST = timezone(timedelta(hours=5, minutes=30))


def _load():
    path = os.path.join(REPO, 'scripts', 'repair', 'repair_intraday_vwap.py')
    spec = importlib.util.spec_from_file_location('repair_intraday_vwap', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def dump(tmp_path):
    p = tmp_path / 'x.dump'
    p.write_bytes(b'PGDMP\x01\x0e\x00' + b'\x00' * 64)
    return str(p)


def _bar(h, m, px, vol):
    return (datetime(2026, 12, 8, h, m, tzinfo=IST), px, px + 1, px - 1, px, vol)


def _cum(bars):
    pv = sum((b[2] + b[3] + b[4]) / 3 * b[5] for b in bars)
    return round(pv / sum(b[5] for b in bars), 4)


MIXD = [_bar(9, 15, 100, 10), _bar(9, 30, 102, 20), _bar(9, 45, 104, 30), _bar(10, 0, 110, 40)]
NOOPEN = [_bar(9, 30, 50, 10), _bar(9, 45, 51, 10)]


def _seed(conn):
    conn.execute("CREATE TABLE intraday_ohlcv (symbol TEXT, datetime TIMESTAMPTZ, open FLOAT8, high FLOAT8, "
                 "low FLOAT8, close FLOAT8, volume BIGINT, vwap FLOAT8, interval TEXT)")

    def put(sym, bars, vwaps):
        for b, v in zip(bars, vwaps):
            conn.execute("INSERT INTO intraday_ohlcv VALUES (?,?,?,?,?,?,?,?,'15m')",
                         (sym, b[0], b[1], b[2], b[3], b[4], b[5], v))

    put('MIXD', MIXD, [_cum(MIXD[:1]), _cum(MIXD[:2]), None, None])
    put('FULL', MIXD, [None] * 4)
    put('NOOPEN', NOOPEN, [None] * 2)
    conn.commit()


def _vwaps(conn):
    out = {}
    for s, t, v in conn.execute("SELECT symbol, datetime, vwap FROM intraday_ohlcv ORDER BY symbol, datetime").fetchall():
        out.setdefault(s, []).append(v)
    return out


def test_null_vwaps_are_refilled_by_the_writers_rule_and_stored_ones_are_untouched(pg_conn, dump, tmp_path):
    m = _load()
    _seed(pg_conn)
    args = ['--since', '2026-12-01', '--apply', '--dump-path', dump, '--backup', str(tmp_path / 'b.csv.gz')]
    assert m.main(args, conn=pg_conn) == 0
    v = _vwaps(pg_conn)
    want = [_cum(MIXD[:i]) for i in range(1, 5)]
    assert v['MIXD'] == pytest.approx(want)
    assert v['FULL'] == pytest.approx(want)
    assert v['MIXD'][:2] == [_cum(MIXD[:1]), _cum(MIXD[:2])]
    assert v['NOOPEN'] == [None, None]


def test_second_run_writes_nothing(pg_conn, dump, tmp_path):
    m = _load()
    _seed(pg_conn)
    args = ['--since', '2026-12-01', '--apply', '--dump-path', dump, '--backup', str(tmp_path / 'b.csv.gz')]
    m.main(args, conn=pg_conn)
    before = _vwaps(pg_conn)
    n_syms, total, drift, _ = m.repair(pg_conn, '2026-12-01')
    assert total == 0 and _vwaps(pg_conn) == before


def test_dry_run_and_missing_dump_write_nothing(pg_conn, dump, tmp_path):
    m = _load()
    _seed(pg_conn)
    before = _vwaps(pg_conn)
    assert m.main(['--since', '2026-12-01'], conn=pg_conn) == 0
    assert m.main(['--since', '2026-12-01', '--apply'], conn=pg_conn) == 2
    assert _vwaps(pg_conn) == before


def test_a_stale_stored_vwap_is_reported_not_overwritten(pg_conn):
    m = _load()
    rows = [(b[0], b[1], b[2], b[3], b[4], b[5], v) for b, v in zip(MIXD, [999.0, None, None, None])]
    writes, drift, _ = m.plan_symbol('X', rows)
    assert drift == 1 and len(writes) == 3
