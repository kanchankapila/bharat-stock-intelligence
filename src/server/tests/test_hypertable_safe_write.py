"""safe_keyed_update retries a transaction that lost a deadlock (2026-12-08).

ohlcv_quality.py's keyed is_suspect UPDATE deadlocked against TimescaleDB's own compression policy
(`policy_compression` wanting AccessExclusiveLock on the stock_ohlcv chunk it was compressing) and the
whole run failed. The policy finishes its chunk and moves on, so the victim's replay succeeds; the
UPDATEs are keyed and idempotent, so replaying the rolled-back transaction is safe.
"""
import pytest

import hypertable_safe_write as hsw


class _Deadlock(Exception):
    pgcode = "40P01"


class _Wrapped(Exception):
    """SQLAlchemy-style wrapper: the driver error sits on .orig."""

    def __init__(self, orig):
        super().__init__(str(orig))
        self.orig = orig


class FakeConn:
    def __init__(self, failures):
        self.failures = list(failures)
        self.calls = []

    def _maybe_fail(self):
        if self.failures:
            exc = self.failures.pop(0)
            if exc is not None:
                raise exc

    def execute(self, sql, params=()):
        self.calls.append(("execute", sql, params))
        if not sql.startswith("SET"):
            self._maybe_fail()

    def executemany(self, sql, seq):
        self.calls.append(("executemany", sql, list(seq)))
        self._maybe_fail()

    def commit(self):
        self.calls.append(("commit",))

    def rollback(self):
        self.calls.append(("rollback",))


SQL = "UPDATE stock_ohlcv SET is_suspect=1 WHERE symbol=? AND date=?"
ROWS = [("A", "2026-01-01"), ("B", "2026-01-02")]


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)


def test_deadlock_is_rolled_back_and_replayed_with_the_override_reissued():
    conn = FakeConn([_Wrapped(_Deadlock("deadlock detected")), None])
    assert hsw.safe_keyed_update(conn, SQL, ROWS) == 2
    kinds = [c[0] if c[0] != "execute" else c[1].split()[0] for c in conn.calls]
    assert kinds == ["SET", "executemany", "rollback", "SET", "executemany", "commit"]


def test_batched_replays_only_the_failed_batch():
    conn = FakeConn([None, _Deadlock("deadlock detected"), None])
    assert hsw.safe_keyed_update(conn, SQL, ROWS, batch_size=1) == 2
    updates = [c[2] for c in conn.calls if c[0] == "execute" and c[1].startswith("UPDATE")]
    assert updates == [ROWS[0], ROWS[1], ROWS[1]]
    assert sum(1 for c in conn.calls if c[0] == "commit") == 2


def test_other_errors_are_not_retried():
    conn = FakeConn([ValueError("bad sql")])
    with pytest.raises(ValueError):
        hsw.safe_keyed_update(conn, SQL, ROWS)
    assert sum(1 for c in conn.calls if c[0] == "executemany") == 1


def test_gives_up_after_the_retry_budget():
    conn = FakeConn([_Deadlock("d")] * 10)
    with pytest.raises(_Deadlock):
        hsw.safe_keyed_update(conn, SQL, ROWS)
    assert sum(1 for c in conn.calls if c[0] == "executemany") == getattr(hsw, "DEADLOCK_ATTEMPTS", -1)
