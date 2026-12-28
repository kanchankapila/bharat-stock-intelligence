"""AF-20261113-28: NSE's own split/bonus ratio is kept beside the yfinance one, so adjustments can be checked against it."""
import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import mc_corporate_calendar_fetcher as mcc
from pg_test_support import pg_memory_conn

SPLIT = "Face Value Split (Sub-Division) - From Rs {}/- Per Share To R{}/- Per Share"
TODAY = date(2026, 12, 28)


@pytest.mark.parametrize("subject,expected", [
    ("Bonus 1:1", 2.0),
    ("Bonus 3:2", 2.5),
    (SPLIT.format("10", "s 2"), 5.0),
    (SPLIT.format("5 ", "e 1"), 5.0),
    ("Face Value Split (Sub-Division) - From Rs10/- Per Share To Re 1/- Per Share", 10.0),
    ("Consolidation Of Equity Shares From Re 1 Per Share To Rs 10 Per Share", 0.1),
    ("Dividend Rs 5 Per Share / Bonus 1:1", 2.0),
    ("Bonus 3:1 / " + SPLIT.format("10", "s 2"), 20.0),
    # Preference-share bonuses leave the number of equity shares unchanged.
    ("Scheme Of Arrangement - Bonus Ncrps 46:1", None),
    ("Bonus Ncrps 1:116", None),
    ("Rights 2:21 @ Premium Rs 748/-", None),
    ("Interim Dividend - Rs 3 Per Share", None),
    ("Bonus", None),
])
def test_share_multiple_from_nse_subject(subject, expected):
    got = mcc.nse_share_multiple(subject)
    assert got is None if expected is None else got == pytest.approx(expected)


class _Resp:
    status_code = 200

    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data


class _Session:
    """Upcoming list for the plain URL, look-back list for the dated one (NSE's real behaviour)."""

    def __init__(self, upcoming, lookback):
        self.upcoming, self.lookback, self.urls = upcoming, lookback, []

    def get(self, url, timeout=None):
        self.urls.append(url)
        return _Resp(self.lookback if "from_date" in url else self.upcoming)


def _item(symbol, ex, subject):
    return {"symbol": symbol, "exDate": ex, "subject": subject}


@pytest.fixture
def con():
    c = pg_memory_conn()
    c.execute("""CREATE TABLE corporate_actions (symbol TEXT, ex_date DATE, action_type TEXT, ratio DOUBLE PRECISION,
        amount DOUBLE PRECISION, source TEXT DEFAULT 'yfinance', ingested_at TEXT DEFAULT now(), nse_ratio DOUBLE PRECISION,
        PRIMARY KEY (symbol, ex_date, action_type))""")
    c.commit()
    return c


def _rows(con):
    return {(r[0], r[1]): (r[2], r[3], r[4], r[5]) for r in con.execute(
        "SELECT symbol, action_type, ratio, amount, source, nse_ratio FROM corporate_actions").fetchall()}


def test_lookback_stores_nse_ratio_and_leaves_other_providers_values_alone(con):
    con.execute("INSERT INTO corporate_actions (symbol, ex_date, action_type, ratio) VALUES ('KMEW','2026-11-06','SPLIT',4.0)")
    con.execute("INSERT INTO corporate_actions (symbol, ex_date, action_type, amount) VALUES ('IOC','2026-12-01','DIVIDEND',8.0)")
    sess = _Session([], [
        _item("KMEW", "06-Nov-2026", SPLIT.format("5", "e 1")),
        _item("PASHUPATI", "13-Nov-2026", "Bonus 3:2"),
        _item("BOSCHLTD", "23-Dec-2026", "Bonus 3:1"),
        _item("BOSCHLTD", "23-Dec-2026", SPLIT.format("10", "s 2")),
        _item("IOC", "01-Dec-2026", "Interim Dividend - Rs 3 Per Share"),
        _item("TVSHLTD", "08-Dec-2026", "Scheme Of Arrangement - Bonus Ncrps 46:1"),
    ])
    assert mcc.store_nse_ratios(con, sess, TODAY) == 4
    rows = _rows(con)
    assert rows[("KMEW", "SPLIT")] == (4.0, None, "yfinance", 5.0)
    assert rows[("PASHUPATI", "BONUS")] == (None, None, "NSE_BULK", 2.5)
    assert rows[("BOSCHLTD", "BONUS")][3] == 4.0 and rows[("BOSCHLTD", "SPLIT")][3] == 5.0
    assert rows[("IOC", "DIVIDEND")] == (None, 8.0, "yfinance", None)
    assert not any(s == "TVSHLTD" for s, _ in rows)
    assert "from_date=29-09-2026" in sess.urls[0]


def test_unreadable_split_is_kept_with_no_ratio_so_the_check_can_name_it(con):
    mcc.store_nse_ratios(con, _Session([], [_item("ODD", "01-Dec-2026", "Bonus Issue As Approved")]), TODAY)
    assert _rows(con)[("ODD", "BONUS")] == (None, None, "NSE_BULK", None)


def test_nightly_fetch_runs_the_lookback_and_files_a_preference_bonus_as_other(con, monkeypatch):
    sess = _Session([_item("TVSHLTD", "30-Dec-2026", "Scheme Of Arrangement - Bonus Ncrps 46:1")],
                    [_item("PASHUPATI", "13-Nov-2026", "Bonus 3:2")])
    sess.headers = {}
    monkeypatch.setattr(mcc, "cffi_req", type("X", (), {"Session": staticmethod(lambda **k: sess)}))
    mcc._fetch_nse_corporate_actions(con, {})
    rows = _rows(con)
    assert ("TVSHLTD", "OTHER") in rows and ("TVSHLTD", "BONUS") not in rows
    assert rows[("PASHUPATI", "BONUS")][3] == 2.5


def test_dry_run_writes_nothing(con):
    mcc.store_nse_ratios(con, _Session([], [_item("PASHUPATI", "13-Nov-2026", "Bonus 3:2")]), TODAY, dry_run=True)
    assert _rows(con) == {}
