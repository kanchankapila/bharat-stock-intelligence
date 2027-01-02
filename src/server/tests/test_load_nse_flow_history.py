"""AF-20261228-04: fii_net holds one series. NSE's figure replaces the NSDL one, which moves to fii_equity."""
import datetime as dt
import gzip
import html
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))
import load_nse_flow_history as m  # noqa: E402

CASH = m.HEADERS + ["details"]
EQUITY = [h.replace("FII Gross", "FII EQUITY Gross") for h in m.HEADERS] + ["details"]
# Column order on the page: FII buy, sell, net, then DII net, sell, buy.
DAY1, DAY2 = ["2024-06-27", 110.0, 100.0, 10.0, 5.0, 45.0, 50.0], ["2024-06-28", 90.0, 120.0, -30.0, 40.0, 20.0, 60.0]
MONTH = ["2024-06-30", 200.0, 220.0, -20.0, 45.0, 65.0, 110.0]


def page(daily, monthly=(MONTH,)):
    def table(headers, rows):
        return f'<table data-jsondata="{html.escape(json.dumps({"headers": headers, "data": [[*r, "caret"] for r in rows]}))}">'
    summary = ["Last 30 Days", 1.0, 1.0, 0.0, 0.0, 1.0, 1.0]
    wrong = ["2024-06-27", 999.0, 1.0, 998.0, 998.0, 1.0, 999.0]
    return table(EQUITY, [summary, wrong]) + table(CASH, [summary, *daily]) + table(CASH, monthly) + table(EQUITY, [wrong])


def save(folder, text, month="2024-06"):
    (folder / f"{month}.html.gz").write_bytes(gzip.compress(text.encode()))
    return folder


def test_only_the_daily_cash_table_is_read_and_dii_columns_are_not_swapped():
    daily, monthly = m.parse_page(page([DAY1, DAY2]))
    assert daily == {"2024-06-27": (110, 100, 10, 50, 45, 5), "2024-06-28": (90, 120, -30, 60, 20, 40)}
    assert list(monthly) == ["2024-06-30"]


@pytest.mark.parametrize("bad", [["2024-06-27", " ", 100.0, 10.0, 5.0, 45.0, 50.0], ["2024-06-27", 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
                                 ["2024-06-27", 110.0, 100.0, 99.0, 5.0, 45.0, 50.0]])
def test_blank_zero_and_inconsistent_days_are_dropped_and_then_the_month_is_refused(bad, tmp_path):
    assert list(m.parse_page(page([bad, DAY2]))[0]) == ["2024-06-28"]
    assert m.read_pages(save(tmp_path, page([bad, DAY2])))[1] == ["2024-06: days do not add up to the month's total"]


def test_a_month_is_checked_on_its_net_so_a_misprinted_purchase_total_does_not_refuse_it(tmp_path):
    assert m.read_pages(save(tmp_path, page([DAY1, DAY2], [[*MONTH[:6], 999.0]])))[1] == []


@pytest.fixture
def c(pg_db_conn):
    for d, fii, eq, dii, src in (("2024-06-26", 7, None, 70, "tradebrains"), ("2024-06-27", 77, None, 5, "tradebrains"),
                                 ("2024-06-28", 88, 87, None, "investsights"), ("2026-09-10", 66, None, 6, "tradebrains")):
        pg_db_conn.execute("INSERT INTO fii_dii_flow (date, fii_net, fii_equity, dii_net, source) VALUES (?, ?, ?, ?, ?)", (d, fii, eq, dii, src))
    pg_db_conn.commit()
    return pg_db_conn


def rows(c):
    return {str(r[0])[:10]: tuple(r)[1:] for r in c.execute("SELECT date, fii_net, fii_equity, dii_net, dii_buy, source FROM fii_dii_flow").fetchall()}


def apply(c, days, today=dt.date(2027, 1, 2)):
    ops, notes = m.plan_from(days, today)(c)
    counted = [c.execute(o.count_sql, o.params).fetchone()[0] for o in ops]
    assert [c.execute(o.apply_sql, o.params).rowcount for o in ops] == counted
    return sum(counted), notes


DAYS = {"2024-06-25": (1, 2, -1, 4, 3, 1), "2024-06-27": (110, 100, 10, 50, 45, 5), "2024-06-28": (90, 120, -30, 60, 20, 40), "2026-09-10": (9, 8, 1, 7, 5, 2)}


def test_nse_replaces_nsdl_and_the_old_figure_is_kept(c):
    n, notes = apply(c, DAYS)
    assert n == 4 and notes == ["left for a later run, inside the regime model's window: 2026-09-10 to 2026-09-10"]
    assert rows(c) == {"2024-06-25": (-1, None, 1, 4, "trendlyne"), "2024-06-26": (None, 7, 70, None, "tradebrains"),
                       "2024-06-27": (10, 77, 5, 50, "trendlyne"), "2024-06-28": (-30, 87, 40, 60, "trendlyne"),
                       "2026-09-10": (66, None, 6, None, "tradebrains")}
    assert apply(c, DAYS)[0] == 0
    n, notes = apply(c, DAYS, dt.date(2027, 1, 16))
    assert (n, notes) == (1, []) and rows(c)["2026-09-10"] == (1, 66, 2, 7, "trendlyne")


def test_a_row_nse_supplied_is_never_touched(c):
    c.execute("UPDATE fii_dii_flow SET source = 'NSE' WHERE date IN ('2024-06-26', '2024-06-27')")
    apply(c, DAYS)
    assert rows(c)["2024-06-27"] == (77, None, 5, None, "NSE") and rows(c)["2024-06-26"] == (7, None, 70, None, "NSE")


def test_apply_is_refused_without_a_dump_and_bad_pages_are_refused_before_the_database(c, tmp_path):
    args = ["--pages", str(save(tmp_path, page([DAY1, DAY2])))]
    assert m.main([*args, "--apply"], conn=c) == 2
    save(tmp_path, page([DAY1]))
    assert m.main(args, conn=c) == 2
    assert rows(c)["2024-06-27"][0] == 77
