"""AF-20261228-09: today's closes come from NSE's 16:33 file, not from a vendor quote kept until 19:30."""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '__tests__'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from pg_test_support import pg_memory_conn  # noqa: E402

import reconcile_stock_ohlcv_from_bhavcopy as rec  # noqa: E402

DAY = dt.date(2026, 12, 24)
HEAD = "TradDt,TckrSymb,SctySrs,OpnPric,HghPric,LwPric,ClsPric,TtlTradgVol\n"


def _text(rows, day=DAY, fill=rec.COMPLETE_FILE_MIN_SYMBOLS):
    filler = [f"{day},ZZ{i},EQ,1,1,1,1,1" for i in range(fill)]
    return HEAD + "\n".join([f"{day}," + r for r in rows] + filler)


def _conn(bars):
    c = pg_memory_conn()
    c.execute("CREATE TABLE nse_stocks (symbol TEXT PRIMARY KEY)")
    c.execute("CREATE TABLE stock_ohlcv (symbol TEXT NOT NULL, date DATE NOT NULL, open REAL, high REAL, low REAL, close REAL, "
              "volume BIGINT, is_suspect BIGINT, adjustment_basis TEXT, suspect_reason TEXT, PRIMARY KEY (symbol, date))")
    for s in ('AAA', 'MISSED', 'TRADE2', 'SMENEW'):
        c.execute("INSERT INTO nse_stocks (symbol) VALUES (?)", (s,))
    for s, d, px in bars:
        c.execute("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume, is_suspect) VALUES (?,?,?,?,?,?,?,0)",
                  (s, d, px, px, px, px, 5))
    c.commit()
    return c


def _bars(c):
    return {(r[0], str(r[1])): (round(r[2], 2), r[3]) for r in c.execute("SELECT symbol, date, close, volume FROM stock_ohlcv").fetchall()}


def test_official_file_corrects_the_vendor_close_and_adds_a_missed_stock():
    c = _conn([('AAA', DAY, 99.0), ('AAA', dt.date(2026, 12, 23), 98.0), ('TRADE2', DAY, 10.0)])
    rows = rec.parse_closing_file(_text(['AAA,EQ,100,103,99,101.5,7000', 'MISSED,EQ,50,51,49,50.5,300',
                                         'TRADE2,BE,11,12,10,11.5,40', 'SMENEW,SM,5,5,5,5,1', 'NOTOURS,EQ,1,1,1,1,1']), DAY)
    out = rec.apply_closing_file(c, DAY, rows)
    got = _bars(c)
    assert got[('AAA', '2026-12-24')] == (101.5, 7000)
    assert got[('MISSED', '2026-12-24')] == (50.5, 300)
    assert got[('TRADE2', '2026-12-24')] == (11.5, 40)
    assert got[('AAA', '2026-12-23')] == (98.0, 5), "an earlier session must not be touched"
    assert not any(s in ('SMENEW', 'NOTOURS') or s.startswith('ZZ') for s, _ in got), "the stock list must not widen"
    assert out['changed'] == 2, "counts the vendor closes that were wrong"


def test_a_short_file_or_one_for_another_day_is_refused():
    assert rec.parse_closing_file(_text(['AAA,EQ,1,1,1,1,1'], fill=10), DAY) == []
    assert rec.parse_closing_file(_text(['AAA,EQ,1,1,1,1,1'], day=dt.date(2026, 12, 23)), DAY) == []


def test_a_run_before_the_file_is_due_does_nothing():
    calls = []
    assert rec.wait_for_closing_file(dt.datetime(2026, 12, 24, 9, 0), fetch=lambda d: calls.append(d)) == 'not due'
    assert calls == []


def test_it_waits_for_a_late_file_and_gives_up_in_the_end():
    answers = [None, None, _text(['AAA,EQ,1,1,1,1,1'])]
    rows = rec.wait_for_closing_file(dt.datetime(2026, 12, 24, 16, 40), fetch=lambda d: answers.pop(0), sleep=lambda s: None)
    assert ('AAA', 'EQ') in {r[:2] for r in rows}
    assert rec.wait_for_closing_file(dt.datetime(2026, 12, 24, 16, 40), fetch=lambda d: None, sleep=lambda s: None) is None


def test_a_network_error_costs_one_try_not_the_job():
    import requests
    seen = []

    def fetch(day):
        seen.append(day)
        if len(seen) == 1:
            raise requests.ConnectionError("reset")
        return _text(['AAA,EQ,1,1,1,1,1'])
    rows = rec.wait_for_closing_file(dt.datetime(2026, 12, 24, 16, 40), fetch=fetch, sleep=lambda s: None)
    assert len(seen) == 2 and len(rows) > rec.COMPLETE_FILE_MIN_SYMBOLS
