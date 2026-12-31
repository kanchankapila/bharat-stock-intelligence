"""
Regression tests for oi_delta_features.py's write-target date (2026-08-01).

run()'s CLI default (no --date arg, which is exactly how ml-daily-ops invokes it) computed
`date_str = datetime.date.today().isoformat()` when no date was passed, then used that value
both to read stock_options_oi and as the exact `UPDATE ... WHERE date = ?` write target.
Whenever ml-daily-ops's step chain crosses midnight IST, that default silently targeted a day
with no OI/technical_signals rows yet, so both the read and the write returned empty -- no
error, no rows written. Since 2027-01-01 it uses as_of.logical_write_floor(), the date the option
chain step stores its rows under (AF-20261231-12).
"""
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import oi_delta_features as odf


class _FakeConn:
    def close(self):
        pass


class TestRunDefaultsToTheStoredSession:
    def _mock(self, monkeypatch, seen):
        monkeypatch.setattr(odf, "connect", lambda: _FakeConn())

        def _fake_compute(conn, date_str):
            seen["compute_date_str"] = date_str
            return pd.DataFrame(columns=["symbol", "oi_net_change_pct"])

        def _fake_write(conn, date_str, df):
            seen["write_date_str"] = date_str
            return 0

        monkeypatch.setattr(odf, "compute_oi_delta", _fake_compute)
        monkeypatch.setattr(odf, "write_features", _fake_write)

    def test_no_date_arg_uses_the_session_the_chain_is_stored_under(self, monkeypatch):
        monkeypatch.setattr(odf, "logical_write_floor", lambda conn=None: "2026-07-31")
        seen = {}
        self._mock(monkeypatch, seen)

        odf.run()  # mirrors `runPython('oi_delta_features.py', [], ...)` -- no --date arg

        assert seen["compute_date_str"] == "2026-07-31", (
            "run() must default to logical_write_floor(), not date.today()"
        )
        assert seen["write_date_str"] == "2026-07-31"

    def test_explicit_date_overrides_the_default(self, monkeypatch):
        monkeypatch.setattr(odf, "logical_write_floor", lambda conn=None: "2099-01-01")
        seen = {}
        self._mock(monkeypatch, seen)

        odf.run(date_str="2026-06-25")

        assert seen["compute_date_str"] == "2026-06-25"
        assert seen["write_date_str"] == "2026-06-25"


class TestWriteFeaturesUsesGivenDateStr:
    """write_features() itself is safe by construction -- it's parametrized on date_str, not
    computed internally. This documents that the bug was purely in run()'s default, not here."""

    def test_update_uses_the_passed_date_str(self):
        class _Cur:
            def __init__(self):
                self.calls = []
                self.rowcount = 0

            def executemany(self, sql, rows):
                self.calls.append((sql, rows))
                self.rowcount = len(rows)

        class _Conn:
            def __init__(self):
                self.cur = _Cur()

            def cursor(self):
                return self.cur

            def commit(self):
                pass

        conn = _Conn()
        df = pd.DataFrame([{"symbol": "INFY", "oi_net_change_pct": 3.5}])

        n = odf.write_features(conn, "2026-07-31", df)

        assert n == 1
        _, rows = conn.cur.calls[0]
        assert rows[0][-1] == "2026-07-31"


# AF-20261231-12: the day's change was measured against whatever row came before, whichever contract
# it was for. On days the monthly contract rolls the middle value was -33%, against +0.6% otherwise.
WED, THU, FRI, SUN, MON = "2026-12-23", "2026-12-24", "2026-12-25", "2026-12-27", "2026-12-28"
DEC, JAN = "2026-12-29", "2027-01-25"


def _session(con, *days, suspect=0):
    for d in days:
        con.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume, is_suspect) "
                    "VALUES ('ANY', ?, 1, 1, 1, 1, 1, ?)", (d, suspect))


def _oi(con, sym, day, expiry, total):
    con.execute("INSERT INTO stock_options_oi (symbol, date, expiry, total_call_oi, total_put_oi) VALUES (?,?,?,?,?)",
                (sym, day, expiry, total // 2, total - total // 2))


def _changes(con, day):
    df = odf.compute_oi_delta(con, day)
    assert df["symbol"].is_unique
    return dict(zip(df["symbol"], df["oi_net_change_pct"]))


@pytest.mark.postgres
def test_change_is_for_one_contract_and_one_session(pg_db_conn):
    con = pg_db_conn
    _session(con, WED, THU, MON)
    _session(con, SUN)  # a few bars dated on a closed Sunday, not flagged
    _session(con, FRI, suspect=1)  # a holiday the price vendor filled with copies
    _oi(con, "NORMAL", THU, DEC, 1000); _oi(con, "NORMAL", MON, DEC, 1100)
    _oi(con, "ROLLED", THU, DEC, 1000); _oi(con, "ROLLED", MON, JAN, 300)
    _oi(con, "MISSED", WED, DEC, 1000); _oi(con, "MISSED", MON, DEC, 1400)
    _oi(con, "REPEAT", THU, DEC, 1000); _oi(con, "REPEAT", MON, DEC, 1000)
    # Fetched again after its contract expired: both contracts are stored for the day.
    _oi(con, "TWO", THU, DEC, 1000); _oi(con, "TWO", THU, JAN, 200)
    _oi(con, "TWO", MON, DEC, 900); _oi(con, "TWO", MON, JAN, 400)
    con.commit()
    assert _changes(con, MON) == {"NORMAL": 10.0, "TWO": -10.0}
