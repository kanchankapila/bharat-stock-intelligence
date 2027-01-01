from types import SimpleNamespace

import pytest

from agents import auditor_agent


class _Prices:
    """Holds the index under the symbol stock_ohlcv really uses: 100 on the audit date, 110 now."""

    def execute(self, _stmt, params):
        close = (100.0 if "d" in params else 110.0) if params["s"] == "NIFTY50" else None
        return SimpleNamespace(fetchone=lambda: (close,) if close else None)


def test_benchmark_is_read_under_the_stored_index_symbol():
    assert auditor_agent._benchmark_return(_Prices(), "2026-12-30") == pytest.approx(10.0)
