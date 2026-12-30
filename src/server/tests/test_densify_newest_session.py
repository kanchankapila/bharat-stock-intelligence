"""AF-20261226-29: the fill chose its columns from the PREVIOUS session's coverage.

Its own last run had already filled that session, so a column carried last night looked full
tonight and stayed blank on the newest session -- the one the model scores. Two groups of columns
(64 and 22, read out of the 21 and 22 December backups) took turns being blank. Looking back it was
invisible: the next run filled the gap, so every past session reads complete. The check therefore
has to be made after each night, never once at the end.
"""
import pytest

import densify_feature_matrix as densify

SYMBOLS = ("AAA", "BBB", "CCC", "DDD")
DAYS = ("2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21")
SAME_DAY = ("iep_gap_pct", "preopen_imbalance", "preopen_volume", "iv_hv_ratio", "event_signal_score",
            "mc_3d_return", "mc_vol_ratio", "crude_corr_90d")


class _KeepOpen:
    """run() closes its connection; the test still needs it."""
    def __init__(self, conn):
        self._conn = conn

    def __getattr__(self, name):
        return getattr(self._conn, name)

    def close(self):
        pass


@pytest.fixture
def grid(pg_conn, monkeypatch):
    pg_conn.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE)")
    pg_conn.execute("CREATE TABLE technical_signals (symbol TEXT, date DATE, "
                    "roe_annual DOUBLE PRECISION, mf_fund_count INTEGER, mc_3d_return DOUBLE PRECISION)")
    pg_conn.commit()
    monkeypatch.setattr(densify, "connect", lambda: _KeepOpen(pg_conn))
    monkeypatch.setattr(densify, "deliver_latest_quality", lambda conn, anchor: 0)
    monkeypatch.setattr(densify, "deliver_to_signals", lambda conn, since, until: 0)
    return pg_conn


def _add_session(conn, day, roe=None, funds=None, ret=None):
    for s in SYMBOLS:
        conn.execute("INSERT INTO stock_ohlcv VALUES (?, ?)", (s, day))
        conn.execute("INSERT INTO technical_signals (symbol, date, roe_annual, mf_fund_count, mc_3d_return) "
                     "VALUES (?, ?, ?, ?, ?)", (s, day, roe, funds, ret))
    conn.commit()


def _session(conn, day):
    return [tuple(r) for r in conn.execute(
        "SELECT roe_annual, mf_fund_count, mc_3d_return FROM technical_signals "
        "WHERE date = ? ORDER BY symbol", (day,)).fetchall()]


def test_newest_session_is_filled_after_every_nightly_run(grid):
    _add_session(grid, DAYS[0], roe=18.5, funds=7, ret=1.0)
    for day in DAYS[1:]:
        _add_session(grid, day, ret=2.0)
        densify.run(DAYS[0], dry=False)
        assert _session(grid, day) == [(18.5, 7, 2.0)] * 4, f"blank on the newest session {day}"


def test_a_missed_daily_reading_stays_blank(grid):
    _add_session(grid, DAYS[0], roe=18.5, funds=7, ret=1.0)
    for day in DAYS[1:4]:
        _add_session(grid, day)
        densify.run(DAYS[0], dry=False)
    for day in DAYS[1:4]:
        assert [r[2] for r in _session(grid, day)] == [None] * 4, f"yesterday's return copied onto {day}"


def test_a_value_written_while_the_fill_runs_is_kept(grid, monkeypatch):
    _add_session(grid, DAYS[0], roe=18.5, funds=7)
    _add_session(grid, DAYS[1])
    real = densify.ffill_and_ages

    def fetcher_writes_meanwhile(df, cols):
        grid.execute("UPDATE technical_signals SET roe_annual = 21.0 WHERE symbol = 'AAA' AND date = ?", (DAYS[1],))
        grid.commit()
        return real(df, cols)

    monkeypatch.setattr(densify, "ffill_and_ages", fetcher_writes_meanwhile)
    densify.run(DAYS[0], dry=False)
    assert [r[0] for r in _session(grid, DAYS[1])] == [21.0, 18.5, 18.5, 18.5]


def test_a_stored_nan_counts_as_blank(grid):
    _add_session(grid, DAYS[0], roe=18.5, funds=7)
    _add_session(grid, DAYS[1], roe=float("nan"))
    densify.run(DAYS[0], dry=False)
    assert _session(grid, DAYS[1]) == [(18.5, 7, None)] * 4


def test_an_unlisted_blank_column_is_reported_not_filled(grid, capsys):
    grid.execute("ALTER TABLE technical_signals ADD COLUMN brand_new_ratio DOUBLE PRECISION")
    _add_session(grid, DAYS[0], roe=18.5, funds=7, ret=1.0)
    grid.execute("UPDATE technical_signals SET brand_new_ratio = 3")
    _add_session(grid, DAYS[1], ret=1.0)
    densify.run(DAYS[0], dry=False)
    assert "brand_new_ratio" in capsys.readouterr().out
    assert grid.execute("SELECT count(brand_new_ratio) FROM technical_signals WHERE date = ?",
                        (DAYS[1],)).fetchone()[0] == 0


def test_carry_list_holds_no_same_day_reading():
    assert not densify.CARRY & densify.NEVER_FILL
    assert not densify.CARRY & set(SAME_DAY)
