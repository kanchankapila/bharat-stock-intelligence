"""marketsmojo_technical_fetcher must survive being clipped by its step budget (AF-20261206-04).

2026-12-04 and 12-05 the step hit its 40-minute budget (normally 11-17 min) and was SIGKILLed:
`ml-daily-ops` failed on it both days. The kill left no record of how far it got, and the order
(stored symbols alphabetically) means a clipped run leaves the SAME alphabetical tail uncovered
every time. Two properties are pinned here: the queue is stalest-first, and a wall-clock deadline
stops the loop cleanly, before the budget, with the unreached count printed.

No database and no network: the connection, the vendor call and the writer are replaced.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import marketsmojo_technical_fetcher as m  # noqa: E402


def test_order_is_stalest_first_then_never_stored():
    known = {
        ("AAA", "macd", "w"): "2026-12-05",
        ("BBB", "macd", "w"): "2026-12-03",
        ("DDD", "macd", "w"): "2026-12-04",
        # EEE's stalest series decides, not its freshest
        ("EEE", "macd", "w"): "2026-12-05",
        ("EEE", "rsi", "m"): "2026-11-20",
    }
    got = m.order_symbols(["AAA", "BBB", "CCC", "DDD", "EEE"], known)
    assert got == ["EEE", "BBB", "DDD", "AAA", "CCC"]


class _Cur:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return self._rows


class _Conn:
    def __init__(self, rows):
        self._rows = rows

    def execute(self, *a, **k):
        return _Cur(self._rows)

    def close(self):
        pass


def test_deadline_stops_cleanly_and_reports_how_far_it_got(monkeypatch, capsys):
    syms = [f"S{i}" for i in range(8)]
    rows = [(s, "macd", "w", f"2026-12-0{i % 3 + 1}") for i, s in enumerate(syms)]
    written = []
    monkeypatch.setattr(m, "load_sid_map", lambda: {s: str(i) for i, s in enumerate(syms)})
    monkeypatch.setattr(m, "connect", lambda: _Conn(rows))
    monkeypatch.setattr(m, "fetch_technical_history",
                        lambda sid, session, exchange="nse": {("macd", "w"): [{"date": "2026-12-09"}]})
    monkeypatch.setattr(m, "write_technical_history",
                        lambda conn, symbol, series, fetched_at, known=None: written.append(symbol) or 1)
    monkeypatch.setattr(m, "MAX_WORKERS", 2)
    monkeypatch.setattr(m, "BATCH_GAP_SEC", 0)
    ticks = iter([0, 0, 10, 20, 30, 40, 50])  # start, then one reading per batch

    m.run(deadline_sec=25, clock=lambda: next(ticks))

    expected = m.order_symbols(syms, m.load_known_max_dates(_Conn(rows)))
    assert written == expected[:6]
    out = capsys.readouterr().out
    assert "DEADLINE" in out and "6 of 8" in out
