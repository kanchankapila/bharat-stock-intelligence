"""AF-20261231-12: the sector totals were built from the 20 stocks stored before the main option chain step.
Placed after that step they can run past midnight, when date.today() names a day with no option rows."""
import datetime
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import sector_fo_proxy


@pytest.mark.postgres
def test_default_run_uses_the_session_the_chain_is_stored_under(pg_db_conn):
    con = pg_db_conn
    session = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
    con.execute("INSERT INTO nse_stocks (symbol, name, sector) VALUES ('AAA', 'AAA', 'Energy'), ('BBB', 'BBB', 'Energy')")
    con.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) VALUES ('AAA', ?, 1, 1, 1, 1, 1)", (session,))
    for sym, call, put in (("AAA", 100, 50), ("BBB", 300, 150)):
        con.execute("INSERT INTO stock_options_oi (symbol, date, expiry, total_call_oi, total_put_oi) VALUES (?,?,'2027-01-25',?,?)",
                    (sym, session, call, put))
    con.commit()
    sector_fo_proxy.run()
    rows = con.execute("SELECT sector, date::text, sector_pcr, symbol_count FROM sector_fo_sentiment").fetchall()
    assert [tuple(r) for r in rows] == [("Energy", session, 0.5, 2)]
