"""nse_short_selling_fetcher (AF-20261026-54). Fixture lines are from the real files of 2021 and 2026; no network."""
import os
import sys
from datetime import date

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
import nse_short_selling_fetcher as ss  # noqa: E402
from nse_filings_common import NseBlocked, NseFetchError  # noqa: E402

NEW = '"Security Name","Symbol Name","Trade Date","Quantity"\n"BAJAJ AUTO LIMITED","BAJAJ-AUTO","24-Dec-2026","3900"\n"BSE LIMITED","BSE","24-Dec-2026","1"\n'
OLD = "Security Name,Security Symbol,Trade Date,Quantity\nHERO MOTOCORP LTD,HEROMOTOCO,29-Dec-2020,4800\nRBL BANK LIMITED    ,RBLBANK,29-Dec-2020,74600\n"
D = date(2026, 12, 28)


class Client:
    """Answers from a {date: text} map; a missing date is NSE's 404."""
    def __init__(self, files):
        self.files, self.asked = files, []

    def get_text(self, url):
        d = next((k for k in self.files if url.endswith(f"shortselling_{k:%d%m%Y}.csv")), None)
        self.asked.append(url[-12:-4])
        if d is None:
            raise NseFetchError(f"HTTP 404 on {url}")
        if isinstance(self.files[d], Exception):
            raise self.files[d]
        return self.files[d]


@pytest.fixture
def db(pg_conn):
    with open(os.path.join(HERE, "..", "..", "..", "migrations", "20261228150000_nse-short-selling.sql"), encoding="utf-8") as f:
        for stmt in f.read().split("-- Down Migration")[0].split(";"):
            if "CREATE" in stmt:
                pg_conn.execute(stmt)
    pg_conn.commit()
    return pg_conn


def test_both_header_wordings_parse_and_keep_the_publication_date():
    assert ss.parse(NEW, D) == [(D, date(2026, 12, 24), "BAJAJ-AUTO", 3900.0), (D, date(2026, 12, 24), "BSE", 1.0)]
    assert ss.parse(OLD, date(2021, 1, 5))[1] == (date(2021, 1, 5), date(2020, 12, 29), "RBLBANK", 74600.0)


@pytest.mark.parametrize("day", ["12-May-25", "12-May-2025"])
def test_the_2025_layout_with_a_two_digit_year_and_blank_columns_parses(day):
    text = f"Security Name,Symbol Name,Trade Date,Quantity,,,,\nABB LTD.,ABB,{day},7,,,,\n"  # the file of 2025-05-13
    assert ss.parse(text, date(2025, 5, 13)) == [(date(2025, 5, 13), date(2025, 5, 12), "ABB", 7.0)]


def test_the_database_column_names_of_2025_02_01_parse():
    text = ('"SSM_SECURITY_NAME","SSM_SECURITY_SYMBOL","TO_CHAR(STD_TRADE_DATE,\'DD-MON-YYYY\')","SUM(SSS_QUANTITY)"\n'
            '"DLF LIMITED","DLF","31-Jan-2025",100\n')
    assert ss.parse(text, date(2025, 2, 1)) == [(date(2025, 2, 1), date(2025, 1, 31), "DLF", 100.0)]


@pytest.mark.parametrize("text", ["No records.\n", '"Security Name","Symbol Name","Trade Date","Quantity"\n'])
def test_a_day_nobody_reported_is_empty(text):
    assert ss.parse(text, D) == []


@pytest.mark.parametrize("text", ["<html>Access Denied</html>", "", NEW.replace("Quantity", "Qty"), NEW.replace("24-Dec-2026", "2026/12/24"),
                                  NEW.replace('"1"', '"n/a"'), NEW.replace("24-Dec-2026", "29-Dec-2026")])
def test_anything_unexpected_is_an_error_not_an_empty_day(text):
    with pytest.raises(NseFetchError):
        ss.parse(text, D)


def test_run_stores_rows_once_skips_stored_files_and_asks_for_weekends(db):
    files = {D: NEW, date(2026, 12, 24): NEW.replace("24-Dec", "23-Dec")}
    c = Client(files)
    out = ss.run(db, c, date(2026, 12, 24), D)
    assert c.asked == ["24122026", "25122026", "26122026", "27122026", "28122026"]  # a weekend session has a file
    assert (out["written"], out["missing"], out["found"]) == (4, 3, 2)
    again = Client(files)
    assert ss.run(db, again, date(2026, 12, 24), D)["written"] == 0
    assert again.asked == ["25122026", "26122026", "27122026"]
    assert db.execute("SELECT count(*) FROM nse_short_selling").fetchone()[0] == 4


def test_a_block_stops_the_run_and_a_range_with_no_file_at_all_fails(db):
    with pytest.raises(NseBlocked):
        ss.run(db, Client({D: NseBlocked("403")}), D, D)
    with pytest.raises(NseFetchError):
        ss.run(db, Client({}), date(2026, 12, 14), D)
