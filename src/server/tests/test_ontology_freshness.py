from datetime import datetime, timedelta, timezone

from ontology.introspect import _freshness_probe


class _Result:
    def __init__(self, value):
        self.value = value

    def fetchone(self):
        return {"v": self.value}


class _Conn:
    def __init__(self, value):
        self.value = value

    def execute(self, _sql):
        return _Result(self.value)


def test_current_date_freshness_age_is_zero_not_negative_future_time():
    today = datetime.now(timezone.utc).date().isoformat()
    result = _freshness_probe(_Conn(today), "stock_ohlcv", "date", 48, "date")
    assert result["age_hours"] == 0
    assert result["verdict"] == "fresh"


def test_future_timestamp_is_flagged_as_clock_skew_not_negative_age():
    future = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()
    result = _freshness_probe(_Conn(future), "market_breadth", "computed_at", None, "text")
    assert result["age_hours"] == 0
    assert result["verdict"] == "future"
    assert result["clock_skew_hours"] >= 2.9


def test_freshness_timeout_preserves_caller_transaction_and_timeout(pg_db_conn):
    import pytest

    conn = pg_db_conn
    conn.execute("SET LOCAL statement_timeout = '4s'")
    conn.execute("CREATE TABLE probe_pending (value integer)")
    conn.execute("INSERT INTO probe_pending VALUES (7)")
    conn.execute(
        "CREATE VIEW slow_freshness AS "
        "SELECT now() AS stamp FROM pg_sleep(0.25)"
    )
    with pytest.raises(Exception, match="statement timeout"):
        _freshness_probe(conn, "slow_freshness", "stamp", None,
                         "timestamp with time zone", timeout_ms=20)
    assert conn.execute("SELECT value FROM probe_pending").fetchone()["value"] == 7
    assert conn.execute("SHOW statement_timeout").fetchone()["statement_timeout"] == "4s"
    assert _freshness_probe(
        conn, "probe_pending", "value", None, timeout_ms=500
    )["verdict"] == "unparseable"
    assert conn.execute("SHOW statement_timeout").fetchone()["statement_timeout"] == "4s"
