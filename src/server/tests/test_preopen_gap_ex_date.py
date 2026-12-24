"""A split or bonus ex-date leaves the pre-open gap empty (AF-20261223-33): BOSCHLTD was stored at -94.86% on
2026-12-23, because the exchange's previous close was still on the old price scale."""
import datetime

import preopen_fetcher as m
from pg_test_support import pg_memory_conn

DAY = "2026-12-23"
NOW = datetime.datetime(2026, 12, 23, 9, 10)
SOURCES = {"stock_corporate_action_history": "action_type TEXT, record_date DATE",
           "corporate_actions": "action_type TEXT, ex_date DATE",
           "nse_filed_corporate_actions": "category TEXT, ex_date DATE, record_date DATE"}


def _item(symbol, iep, prev):
    return {"metadata": {"symbol": symbol, "iep": str(iep), "previousClose": str(prev)},
            "detail": {"preOpenMarket": {"totalBuyQuantity": 30, "totalSellQuantity": 10}}}


def _gaps(monkeypatch, conn, symbols):
    monkeypatch.setattr(m, "is_trading_session", lambda d, conn=None: True)
    monkeypatch.setattr(m, "_nse_session", lambda: None)
    monkeypatch.setattr(m, "_fetch_nse_preopen_url", lambda s, u: [_item(s2, 5, 100) for s2 in symbols])
    conn.execute("CREATE TABLE technical_signals (symbol TEXT, date TEXT)")
    for s in symbols:
        conn.execute("INSERT INTO technical_signals (symbol, date) VALUES (?, ?)", (s, DAY))
    conn.commit()
    assert m.fetch_nse_preopen(conn, now=NOW) == len(symbols)
    stored = {r[0]: (r[1], r[2], r[3]) for r in conn.execute(
        "SELECT s.symbol, s.iep_gap_pct, t.iep_gap_pct, t.preopen_imbalance FROM preopen_stock_snapshot s "
        "JOIN technical_signals t ON t.symbol = s.symbol AND t.date = s.snapshot_date").fetchall()}
    assert all(v[2] == 0.5 for v in stored.values()), "the order book is still stored"
    assert all(v[0] == v[1] for v in stored.values())
    return {k: v[0] for k, v in stored.items()}


def test_split_and_bonus_days_have_no_gap(monkeypatch):
    conn = pg_memory_conn()
    for table, cols in SOURCES.items():
        conn.execute(f"CREATE TABLE {table} (symbol TEXT, {cols})")
    conn.execute("INSERT INTO stock_corporate_action_history VALUES ('HIST', 'split', ?), ('LATER', 'bonus', '2026-12-24'), "
                 "('DIVI', 'dividend', ?)", (DAY, DAY))
    conn.execute("INSERT INTO corporate_actions VALUES ('CAL', 'BONUS', ?)", (DAY,))
    conn.execute("INSERT INTO nse_filed_corporate_actions VALUES ('FILED', 'Face Value Split', ?, NULL), "
                 "('RECORD', 'Bonus', NULL, ?)", (DAY, DAY))
    gaps = _gaps(monkeypatch, conn, ["HIST", "CAL", "FILED", "RECORD", "LATER", "DIVI", "PLAIN"])
    assert {k for k, v in gaps.items() if v is None} == {"HIST", "CAL", "FILED", "RECORD"}
    assert gaps["PLAIN"] == gaps["DIVI"] == gaps["LATER"] == -95


def test_missing_action_tables_do_not_stop_the_fetch(monkeypatch):
    assert _gaps(monkeypatch, pg_memory_conn(), ["PLAIN"]) == {"PLAIN": -95}
