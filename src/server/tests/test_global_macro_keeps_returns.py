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


def test_brent_and_the_rupee_get_a_five_day_return_and_older_blanks_are_filled(pg_db_conn):
    """AF-20261008-39: this feed wrote NULL on every row."""
    import mc_global_macro_fetcher as mc
    for i, close in enumerate((100.0, 1.0, 1.0, 1.0, 1.0, 110.0)):
        pg_db_conn.execute("INSERT INTO macro_asset_prices (date, symbol, close) VALUES (?, 'BRENT', ?)", (f"2026-12-0{i + 1}", close))
        pg_db_conn.execute("INSERT INTO macro_asset_prices (date, symbol, close) VALUES (?, 'DXY', ?)", (f"2026-12-0{i + 1}", close))
    record = dict.fromkeys(("name", "category", "ret_1d", "ret_1w", "ret_1m", "ret_3m", "ret_6m", "ret_ytd", "ret_1y", "high_52w", "low_52w",
                            "sma50", "sma200", "rsi", "macd", "adx", "technical_rating", "rating_score"))
    mc.write_all(pg_db_conn, [{**record, "symbol": "BRENT", "price": 1.5}], "2026-12-07")
    got = dict(pg_db_conn.execute("SELECT CAST(date AS TEXT), ret_5d FROM macro_asset_prices WHERE symbol = 'BRENT' AND ret_5d IS NOT NULL").fetchall())
    assert {d: round(v, 6) for d, v in got.items()} == {"2026-12-06": 10.0, "2026-12-07": 50.0}
    assert pg_db_conn.execute("SELECT count(ret_5d) FROM macro_asset_prices WHERE symbol = 'DXY'").fetchall()[0][0] == 0
