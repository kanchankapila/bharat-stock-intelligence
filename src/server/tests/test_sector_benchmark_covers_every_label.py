"""AF-20261227-13: a hand-typed label list left 775 stocks with no global correlation, and the US close of day D was used on day D."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import backfill_sectors  # noqa: E402
import sector_global_corr as sgc  # noqa: E402


@pytest.mark.parametrize("label", ["Consumer Discretionary", "Real Estate", "A label nobody has typed yet"])
def test_any_label_has_a_benchmark(label):
    assert sgc.benchmark_for(label) == "SP500"


def test_named_exceptions_and_the_placeholder():
    assert [sgc.benchmark_for(s) for s in ("Energy", "Materials", "Financials")] == ["CRUDE", "GOLD", "DXY"]
    assert sgc.benchmark_for("Unknown") is None


def test_the_benchmark_return_is_the_last_one_known_before_the_session():
    closes = pd.Series([100.0, 110.0, 99.0], index=pd.to_datetime(["2026-12-21", "2026-12-22", "2026-12-23"]))
    got = sgc.known_before(closes, pd.to_datetime(["2026-12-22", "2026-12-23", "2026-12-24", "2027-01-20"]))
    assert np.isnan(got.iloc[0])                      # only one close existed
    assert got.iloc[1] == pytest.approx(0.10)         # the 22 Dec close, not the 23 Dec one
    assert got.iloc[2] == pytest.approx(-0.10)
    assert np.isnan(got.iloc[3])                      # a feed that stopped is unknown, not repeated


def _peers(con, rows):
    con.execute("DELETE FROM tl_sector_members")
    con.execute("DELETE FROM nse_stocks")
    for sym, sector, group in rows:
        con.execute("INSERT INTO nse_stocks (symbol, name, sector, isin, status) VALUES (?,?,?,?,'ACTIVE')", (sym, sym, sector, "I" + sym))
        con.execute("INSERT INTO tl_sector_members (snapshot_date, level, tl_id, isin, symbol, name) VALUES ('2026-12-24','industry',?,?,?,?)",
                    (group, "I" + sym, sym, sym))


def test_an_unlabelled_stock_takes_the_label_most_of_its_industry_peers_carry(pg_db_conn):
    clear = [(f"A{i}", "Industrials", 1) for i in range(9)] + [("A9", "Materials", 1), ("NEW1", "Unknown", 1)]
    split = [(f"B{i}", "Utilities" if i % 2 else "Energy", 2) for i in range(10)] + [("NEW2", None, 2)]
    _peers(pg_db_conn, clear + split)
    backfill_sectors.backfill(pg_db_conn)
    got = dict(tuple(r) for r in pg_db_conn.execute("SELECT symbol, sector FROM nse_stocks WHERE symbol LIKE 'NEW%'").fetchall())
    assert got == {"NEW1": "Industrials", "NEW2": None}
