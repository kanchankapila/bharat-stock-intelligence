"""BSE results announcements for names whose NSE filing routes return nothing (AF-20261220-03 b)."""
import os
import sys
from datetime import date

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import bse_results_filings_fetcher as bse  # noqa: E402

DDL = """CREATE TABLE nse_results_filings (symbol text NOT NULL, company_name text, isin text, period_start date, period_end date NOT NULL,
    period text NOT NULL, relating_to text, consolidated text NOT NULL, filing_ts timestamptz, broadcast_ts timestamptz NOT NULL, seq_number text,
    fetched_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (symbol, period_end, period, consolidated, broadcast_ts))"""


@pytest.mark.parametrize("text,expected", [
    ("Financial Results For The Quarter And Half Year Ended September 30, 2026.", date(2026, 9, 30)),
    ("Financial Results (Consolidated And Standalone) For The Quarter Ended June 30, 2026", date(2026, 6, 30)),
    ("Audited Results For The Financial Year Ended March 31, 2026", date(2026, 3, 31)),
    ("Unaudited results for the quarter ended 31st December, 2025", date(2025, 12, 31)),
    ("Board Meeting Intimation", None),
    ("Results for the period ended October 17, 2026", None),
])
def test_period_end_comes_from_the_headline_and_only_quarter_ends(text, expected):
    assert bse.period_end_of(text) == expected


def test_rows_are_results_only_and_keep_the_dissemination_time_in_ist():
    items = [
        {"NEWSID": "a", "SUBCATNAME": "Financial Results", "NEWS_DT": "2026-11-03T19:58:12.627",
         "NEWSSUB": "Financial Results For The Quarter And Half Year Ended September 30, 2026.", "SLONGNAME": "Multi Commodity Exchange"},
        {"NEWSID": "b", "SUBCATNAME": "Press Release", "NEWS_DT": "2026-11-03T20:00:00", "NEWSSUB": "Quarter ended September 30, 2026", "SLONGNAME": "x"},
    ]
    rows = bse.parse_rows("MCX", "INE745G01043", items)
    assert len(rows) == 1
    r = rows[0]
    assert (r["symbol"], r["period_end"], r["period"], r["consolidated"], r["relating_to"]) == ("MCX", date(2026, 9, 30), bse.PERIOD, "Unspecified", "Original")
    assert r["broadcast_ts"].isoformat() == "2026-11-03T19:58:12+05:30"


def test_results_filed_only_as_a_board_meeting_outcome_count_and_intimations_do_not():
    def item(i, sub, head):
        return {"NEWSID": i, "SUBCATNAME": sub, "NEWS_DT": "2023-08-07T16:49:00", "NEWSSUB": head, "SLONGNAME": "Bayer CropScience"}

    rows = bse.parse_rows("BAYERCROP", "INE462A01022", [
        item("a", "Outcome of Board Meeting", "Board Meeting Outcome for Unaudited Financial Results Of The Company For The Quarter Ended June 30, 2023"),
        item("b", "Board Meeting", "Board Meeting Intimation for Financial Results For The Quarter Ended September 30, 2023"),
        item("c", "Outcome of Board Meeting", "Board Meeting Outcome for Appointment Of A Director With Effect From June 30, 2023"),
    ])
    assert [r["seq_number"] for r in rows] == ["a"]


def test_a_long_window_is_asked_one_year_at_a_time(monkeypatch):
    asked = []

    class Reply:
        def raise_for_status(self):
            pass

        def json(self):
            return {"Table": []}

    monkeypatch.setattr(bse.requests, "get", lambda url, params, **kw: asked.append((params["strPrevDate"], params["strToDate"])) or Reply())
    monkeypatch.setattr(bse.time, "sleep", lambda s: None)
    bse.fetch_announcements("534091", date(2024, 1, 1), date(2026, 1, 1))
    one_category = [("20240101", "20241230"), ("20241231", "20251230"), ("20251231", "20260101")]
    assert asked == one_category * len(bse.CATEGORIES)


@pytest.mark.live_datasource
def test_live_bse_results_round_trip():
    from live_datasource_helpers import assert_looks_like_ticker, assert_non_empty_response
    from pg_test_support import pg_memory_conn

    items = bse.fetch_announcements("534091", date(2026, 1, 1), date.today())
    assert_non_empty_response(items, "BSE announcements for MCX")
    rows = bse.parse_rows("MCX", "INE745G01043", items)
    assert_non_empty_response(rows, "parsed MCX results rows")
    conn = pg_memory_conn()
    conn.execute(DDL)
    bse.write_rows(conn, rows)
    stored = conn.execute("SELECT symbol, period_end, broadcast_ts FROM nse_results_filings").fetchall()
    assert len(stored) == len(rows)
    assert_looks_like_ticker(stored[0][0], "symbol")
