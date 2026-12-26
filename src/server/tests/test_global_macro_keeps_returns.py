"""AF-20261227-16: a 40-day refetch has no prior close for its own first rows; it must not blank the stored returns."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import global_macro_fetcher as gmf  # noqa: E402


def test_refetch_keeps_the_returns_of_its_first_rows(pg_db_conn, monkeypatch):
    days = pd.bdate_range("2026-11-02", periods=20)
    px = pd.DataFrame({"Close": [100.0 + i for i in range(20)]}, index=days)

    class Conn:
        def __getattr__(self, n):
            return (lambda: None) if n == "close" else getattr(pg_db_conn, n)
    monkeypatch.setattr(gmf, "connect", Conn)
    monkeypatch.setattr(gmf, "TICKERS", {"^GSPC": "SP500"})
    for frame in (px, px.iloc[8:]):
        monkeypatch.setattr(gmf.yf, "download", lambda *a, frame=frame, **k: frame.copy())
        gmf.fetch_macro()
    rows = pg_db_conn.execute("SELECT ret_1d, ret_5d FROM macro_asset_prices WHERE symbol='SP500' ORDER BY date").fetchall()
    assert [r[0] is None for r in rows] == [True] + [False] * 19
    assert [r[1] is None for r in rows] == [True] * 5 + [False] * 15
