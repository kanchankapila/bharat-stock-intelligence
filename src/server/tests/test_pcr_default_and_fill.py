"""AF-20261208-13: technical_signals.pcr_oi / pcr_vol were declared DEFAULT 1.0, and the grid writer
names neither column, so 94% of each session's filled rows held a fabricated "put OI equals call OI".
Where the stock had a real same-day ratio in stock_options_oi, the 1.0 hid it (10,364 of 19,209 rows
since 2026-08-01, real median 0.57)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

D = "2026-12-22"


def _signal(con, sym, d=D, **cols):
    names = ["symbol", "date", "signal_score", "signal_type", *cols]
    con.execute(f"INSERT INTO technical_signals ({', '.join(names)}) VALUES ({', '.join('?' * len(names))})",
                (sym, d, 0, "GRID", *cols.values()))


def _chain(con, sym, pcr, d=D):
    con.execute("INSERT INTO stock_options_oi (symbol, date, expiry, pcr) VALUES (?,?,?,?)",
                (sym, d, "2026-12-29", pcr))


def _pcr(con, sym, d=D):
    return con.execute("SELECT pcr_oi, pcr_vol FROM technical_signals WHERE symbol=? AND date=?",
                       (sym, d)).fetchone()


@pytest.mark.postgres
def test_a_row_written_without_a_ratio_stays_blank(pg_db_conn):
    _signal(pg_db_conn, "NOCHAIN")
    assert tuple(_pcr(pg_db_conn, "NOCHAIN")) == (None, None)


@pytest.mark.postgres
def test_fill_stores_the_same_day_ratio_and_nothing_else(pg_db_conn):
    from backfill_technical_features import fill_same_day_pcr
    con = pg_db_conn
    _signal(con, "BLANK"); _chain(con, "BLANK", 0.57)
    # The scan runs before the day's chain arrives and carries the previous session's ratio.
    _signal(con, "CARRIED", pcr_oi=0.80); _chain(con, "CARRIED", 0.61)
    _signal(con, "NOCHAIN")
    # Only an older chain exists: it is not this session's reading.
    _signal(con, "OLDCHAIN"); _chain(con, "OLDCHAIN", 0.44, "2026-12-21")
    con.commit()
    assert fill_same_day_pcr(con) == 2
    assert _pcr(con, "BLANK")[0] == pytest.approx(0.57)
    assert _pcr(con, "CARRIED")[0] == pytest.approx(0.61)
    assert _pcr(con, "NOCHAIN")[0] is None
    assert _pcr(con, "OLDCHAIN")[0] is None
    assert fill_same_day_pcr(con) == 0


@pytest.mark.postgres
def test_fill_leaves_earlier_sessions_alone(pg_db_conn):
    """Stored history is model training data: rewriting it is a separate, measured decision."""
    from backfill_technical_features import fill_same_day_pcr
    con = pg_db_conn
    _signal(con, "HIST", "2026-12-21", pcr_oi=1.0, pcr_vol=1.0); _chain(con, "HIST", 0.44, "2026-12-21")
    _signal(con, "HIST")
    con.commit()
    assert fill_same_day_pcr(con) == 0
    assert tuple(_pcr(con, "HIST", "2026-12-21")) == (1.0, 1.0)


@pytest.mark.postgres
def test_fill_uses_the_nearest_expiry_when_a_day_has_two(pg_db_conn):
    from backfill_technical_features import fill_same_day_pcr
    con = pg_db_conn
    _signal(con, "TWOEXP"); _chain(con, "TWOEXP", 0.57)
    con.execute("INSERT INTO stock_options_oi (symbol, date, expiry, pcr) VALUES ('TWOEXP', ?, '2027-01-28', 0.90)", (D,))
    con.commit()
    fill_same_day_pcr(con)
    assert _pcr(con, "TWOEXP")[0] == pytest.approx(0.57)


@pytest.mark.parametrize("col", ["pcr_oi", "pcr_vol"])
def test_a_blank_ratio_is_never_carried_forward(col):
    """Blank for ~90% of stocks, these now sit under the sparse threshold, where the densifier
    would otherwise carry an old ratio forward for up to 120 days."""
    from densify_feature_matrix import NEVER_FILL
    assert col in NEVER_FILL


def test_the_later_evening_run_calls_the_fill():
    """The 18:50 grid run precedes the option chains (about 20:03); only run() comes after them."""
    import inspect
    import backfill_technical_features as b
    assert "fill_same_day_pcr(con)" in inspect.getsource(b.run)
