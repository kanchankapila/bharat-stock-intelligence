"""AF-20270102-09: a vendor answer that is old or impossible is not stored, in any of the tables the download feeds."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import mc_pricefeed_fetcher as mpf

DAY = "2026-12-31"


def _quote(lastupd, price="100.0", vol="500"):
    return {"pricecurrent": price, "VOL": vol, "lastupd": lastupd, "PE": "12", "PB": "2", "IND_PE": "20"}


QUOTES = {
    "FRESH": _quote("2026-12-31 15:59:00"),
    "FROZEN": _quote("2013-12-27 11:22:16"),          # traded on DAY, quote thirteen years old
    "ONEOLD": _quote("2026-12-30 15:59:00"),          # traded on DAY, quote of the session before
    "QUIET": _quote("2026-12-29 15:41:00"),           # last traded on the 29th: its quote is right
    "UNKNOWN": _quote("2026-05-14 15:56:22"),         # the exchange file has no row to compare with
    "NODATE": _quote(None),
    "BADDATE": _quote("31 Dec 2026"),
    "ZERO": _quote("2026-12-31 15:59:00", price="0.00"),
    "MINUS": _quote("2026-12-31 15:59:00", vol="-500"),
}


@pytest.fixture
def run(pg_db_conn, monkeypatch):
    c = pg_db_conn
    for s in QUOTES:
        c.execute("INSERT INTO nse_stocks (symbol, name, mcsymbol) VALUES (?, ?, ?)", (s, s, "MC" + s))
        c.execute("INSERT INTO technical_signals (symbol, date) VALUES (?, ?)", (s, DAY))
    for s, d in [(s, DAY) for s in ("FRESH", "FROZEN", "ONEOLD", "NODATE", "BADDATE", "ZERO", "MINUS")] + [("QUIET", "2026-12-29")]:
        c.execute("INSERT INTO nse_universe_history (symbol, date, series, close) VALUES (?, ?, 'EQ', 100)", (s, d))
    c.commit()
    monkeypatch.setattr(mpf, "ensure_schema", lambda con: None)
    monkeypatch.setattr(mpf, "logical_trading_date", lambda: DAY)
    monkeypatch.setattr(mpf, "logical_write_floor", lambda **k: DAY)
    monkeypatch.setattr(mpf, "BATCH_GAP_SEC", 0)
    monkeypatch.setattr(mpf, "_fetch", lambda code, session: QUOTES[code[2:]])
    monkeypatch.setattr(sys, "argv", ["x", "--force"])

    def go():
        mpf.main()
        return {t: {r[0] for r in c.execute(f"SELECT symbol FROM {t} WHERE {w}").fetchall()} for t, w in (
            ("mc_pricefeed_daily", "TRUE"), ("trendlyne_pe_history", "TRUE"), ("trendlyne_pb_history", "TRUE"),
            ("technical_signals", "mc_ind_pe IS NOT NULL"))}
    return go


def test_old_and_impossible_quotes_reach_no_table(run, capsys):
    stored = run()
    for table, symbols in stored.items():
        assert not symbols & {"FROZEN", "ONEOLD", "ZERO", "MINUS"}, table
        assert "FRESH" in symbols, table
    assert stored["mc_pricefeed_daily"] == {"FRESH", "QUIET", "UNKNOWN", "NODATE", "BADDATE"}
    out = capsys.readouterr().out
    assert "4 of 9 answers held back" in out and "FROZEN" in out
    assert "2 without a readable vendor date, 1 not in the exchange file" in out


@pytest.mark.parametrize("answer, kept", [
    ({"NSEID": "SIMPLXREA", "isinid": "INE167H01014"}, False),    # AF-20270102-14: SELMC carried Simplex Realty's code
    ({"NSEID": "RENAMED", "isinid": "INE105I01020"}, True),       # the same company under its new symbol
    ({"NSEID": "FRESH", "isinid": "INE999Z01011"}, True),         # our ISIN is the older one
    ({"NSEID": "", "isinid": ""}, True),
])
def test_another_companys_quote_reaches_no_table(run, pg_db_conn, monkeypatch, capsys, answer, kept):
    pg_db_conn.execute("UPDATE nse_stocks SET isin = 'INE105I01012' WHERE symbol = 'FRESH'")
    pg_db_conn.commit()
    monkeypatch.setitem(QUOTES, "FRESH", {**QUOTES["FRESH"], **answer})
    assert all(("FRESH" in symbols) == kept for symbols in run().values())
    assert ("is SIMPLXREA" in capsys.readouterr().out) == (not kept)
