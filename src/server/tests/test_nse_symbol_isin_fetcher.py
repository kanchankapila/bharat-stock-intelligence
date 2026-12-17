"""nse_symbol_isin_fetcher: parsing of both bhavcopy shapes, sampling, and the (symbol, isin) upsert (AF-20261213-08)."""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from pg_test_support import pg_memory_conn  # noqa: E402

import nse_symbol_isin_fetcher as f  # noqa: E402

LEGACY = "SYMBOL,SERIES,OPEN,ISIN,\nLIQUIDBEES,EQ,1,INF732E01037,\nTCS ,EQ,1,INE467B01029,\nNOISIN,EQ,1,,\n"
UDIFF = "TckrSymb,SctySrs,ISIN\nTITAGARH,EQ,INE615H01020\nABC-RE,E1,IN9123A20015\n"


def test_parse_both_shapes_and_drops_rows_without_isin():
    assert f.parse(LEGACY, legacy=True) == [("LIQUIDBEES", "INF732E01037", "EQ"), ("TCS", "INE467B01029", "EQ")]
    assert f.parse(UDIFF, legacy=False) == [("TITAGARH", "INE615H01020", "EQ"), ("ABC-RE", "IN9123A20015", "E1")]


def test_sample_days_gives_two_windows_a_month_of_weekdays():
    wins = list(f.sample_days(dt.date(2026, 11, 1), dt.date(2026, 12, 11)))
    assert len(wins) == 4
    assert all(d.weekday() < 5 for w in wins for d in w) and wins[0][0] == dt.date(2026, 11, 2)


def test_upsert_widens_first_and_last_seen_and_keeps_a_reused_ticker_with_both_isins():
    conn = pg_memory_conn()
    conn.execute("""CREATE TABLE nse_symbol_isin (symbol TEXT NOT NULL, isin TEXT NOT NULL, series TEXT,
        first_seen DATE NOT NULL, last_seen DATE NOT NULL, PRIMARY KEY (symbol, isin))""")
    f.upsert(conn, [("TWL", "INE615H01020", "EQ")], dt.date(2023, 5, 2))
    f.upsert(conn, [("TWL", "INE615H01020", "BE"), ("TWL", "INE999Z01011", "EQ")], dt.date(2021, 2, 1))
    f.upsert(conn, [("TWL", "INE615H01020", "EQ")], dt.date(2024, 1, 2))
    rows = conn.execute("SELECT isin, series, first_seen::text, last_seen::text FROM nse_symbol_isin ORDER BY isin").fetchall()
    assert [tuple(r) for r in rows] == [
        ("INE615H01020", "EQ", "2021-02-01", "2024-01-02"),
        ("INE999Z01011", "EQ", "2021-02-01", "2021-02-01"),
    ]
