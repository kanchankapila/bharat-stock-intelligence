"""
TDD tests for intraday_fetcher.py.

Pure-function tests (parse_bars) need no DB.
DB-integration tests use a temp SQLite via DATABASE_URL injection.
No network calls: fetch_fn is injected via run(fetch_fn=...).
"""

import datetime
import importlib
import os
import sys
import uuid

import pytest

SERVER_DIR = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, SERVER_DIR)

import intraday_fetcher as itf


# ── Pure-function tests ───────────────────────────────────────────────────────

# 2026-06-15 09:15:00 IST -- an NSE session open, exactly on the 15-minute bar grid.
# parse_bars now rejects off-grid timestamps (vendors append the current in-progress quote
# stamped at request time) and only emits VWAP for sessions whose opening bar is present, so
# fixtures must start at a real session open rather than an arbitrary epoch.
SESSION_OPEN_TS = 1_781_495_100


class TestParseBars:
    def _mc_payload(self, n=3, base_ts=SESSION_OPEN_TS):
        """Build a minimal MC TechCharts JSON payload with n bars."""
        return {
            "t": [base_ts + i * 900 for i in range(n)],   # 15-min steps
            "o": [100.0 + i for i in range(n)],
            "h": [105.0 + i for i in range(n)],
            "l": [98.0  + i for i in range(n)],
            "c": [103.0 + i for i in range(n)],
            "v": [10000 + i * 100 for i in range(n)],
        }

    def test_returns_correct_bar_count(self):
        bars = itf.parse_bars(self._mc_payload(5), "INFY")
        assert len(bars) == 5

    def test_bar_fields_present(self):
        bars = itf.parse_bars(self._mc_payload(1), "INFY")
        b = bars[0]
        assert set(b.keys()) >= {"symbol", "datetime", "open", "high", "low", "close", "volume", "interval"}

    def test_symbol_and_interval_set(self):
        bars = itf.parse_bars(self._mc_payload(1), "RELIANCE", interval="15m")
        assert bars[0]["symbol"]   == "RELIANCE"
        assert bars[0]["interval"] == "15m"

    def test_ohlcv_values_correct(self):
        bars = itf.parse_bars(self._mc_payload(1, base_ts=SESSION_OPEN_TS), "X")
        assert bars[0]["open"]   == pytest.approx(100.0)
        assert bars[0]["high"]   == pytest.approx(105.0)
        assert bars[0]["low"]    == pytest.approx(98.0)
        assert bars[0]["close"]  == pytest.approx(103.0)
        assert bars[0]["volume"] == 10000

    def test_datetime_is_iso_string_with_tz(self):
        bars = itf.parse_bars(self._mc_payload(1), "X")
        dt = bars[0]["datetime"]
        assert isinstance(dt, str)
        assert "+05:30" in dt or "T" in dt   # IST offset or ISO format

    def test_returns_empty_list_for_none(self):
        assert itf.parse_bars(None, "X") == []

    def test_returns_empty_list_for_missing_t_array(self):
        assert itf.parse_bars({}, "X") == []

    def test_returns_empty_list_for_empty_t_array(self):
        assert itf.parse_bars({"t": [], "o": [], "h": [], "l": [], "c": [], "v": []}, "X") == []


class TestZeroPriceBarsRejected:
    def test_a_bar_with_any_zero_price_is_dropped(self):
        """1,767 stored 15m bars had a price <= 0 (2026-12-21), mostly all-zero zero-volume ones."""
        payload = {
            "t": [SESSION_OPEN_TS + i * 900 for i in range(4)],
            "o": [100.0, 0.0, 138.09, 103.0],
            "h": [105.0, 0.0, 0.0, 106.0],
            "l": [98.0, 0.0, 0.0, 101.0],
            "c": [103.0, 0.0, 138.09, 104.0],
            "v": [10000, 0, 0, 11000],
        }
        bars = itf.parse_bars(payload, "X")
        assert [b["close"] for b in bars] == [103.0, 104.0]


class TestOffGridBarsRejected:
    """Both vendors append the current in-progress quote to the history array stamped at
    request time rather than on the bar grid -- a real 09:30:00 bar plus a bogus 09:30:20 one
    with volume 0 and open==high==low==close. Written verbatim these accounted for 5.5% of all
    July 2026 rows and ~1 junk row per real bar for actively-fetched names (RELIANCE: 49 rows
    for a 25-bar session). They are not bars."""

    def _payload_with_snapshot(self):
        # two real grid bars, plus the vendor's synthetic "last price" quote 20s into bar 3
        return {
            "t": [SESSION_OPEN_TS, SESSION_OPEN_TS + 900, SESSION_OPEN_TS + 1800 + 20],
            "o": [100.0, 101.0, 102.0],
            "h": [105.0, 106.0, 102.0],
            "l": [98.0,  99.0,  102.0],
            "c": [103.0, 104.0, 102.0],
            "v": [10000, 11000, 0],
        }

    def test_off_grid_snapshot_bar_is_dropped(self):
        bars = itf.parse_bars(self._payload_with_snapshot(), "X")
        assert len(bars) == 2
        assert all(b["datetime"].endswith(":00+05:30") for b in bars)
        assert not any(b["datetime"][11:19].endswith(":20") for b in bars)

    def test_on_grid_bars_survive_unchanged(self):
        bars = itf.parse_bars(self._payload_with_snapshot(), "X")
        assert [b["volume"] for b in bars] == [10000, 11000]

    def test_unknown_interval_does_not_silently_discard(self):
        """A grid can only be enforced for known intervals -- an unrecognised label must pass
        data through rather than delete it."""
        bars = itf.parse_bars(self._payload_with_snapshot(), "X", interval="7m")
        assert len(bars) == 3


class TestSessionVwap:
    """intraday_ohlcv.vwap was written as a literal NULL for every row until 2026-07-31, which
    silently made intraday_features.py's vwap_deviation_pct a constant 0.0 for every symbol on
    every session while still looking populated."""

    def _session(self, n=3, base_ts=SESSION_OPEN_TS):
        return {
            "t": [base_ts + i * 900 for i in range(n)],
            "o": [100.0] * n,
            "h": [110.0] * n,
            "l": [90.0] * n,
            "c": [100.0] * n,
            "v": [1000] * n,
        }

    def test_vwap_is_populated(self):
        bars = itf.parse_bars(self._session(3), "X")
        assert all(b["vwap"] is not None for b in bars)

    def test_vwap_equals_typical_price_for_constant_bars(self):
        # typical price = (110 + 90 + 100) / 3 = 100 on every bar, so VWAP must be exactly 100
        bars = itf.parse_bars(self._session(3), "X")
        assert all(b["vwap"] == pytest.approx(100.0) for b in bars)

    def test_vwap_accumulates_and_is_volume_weighted(self):
        p = self._session(2)
        p["h"] = [110.0, 230.0]; p["l"] = [90.0, 190.0]; p["c"] = [100.0, 210.0]
        p["v"] = [1000, 3000]
        bars = itf.parse_bars(p, "X")
        # bar1 typical 100 (vol 1000); bar2 typical 210 (vol 3000)
        # cumulative VWAP after bar2 = (100*1000 + 210*3000) / 4000 = 182.5
        assert bars[0]["vwap"] == pytest.approx(100.0)
        assert bars[1]["vwap"] == pytest.approx(182.5)

    def test_vwap_is_null_when_session_open_bar_absent(self):
        """The earliest day of any lookback window is partial. Accumulating from an arbitrary
        mid-session bar produces a confidently wrong VWAP, and the upsert would overwrite a
        previously-correct value with it -- so emit NULL instead."""
        bars = itf.parse_bars(self._session(3, base_ts=SESSION_OPEN_TS + 3 * 3600), "X")
        assert bars, "mid-session bars should still be written"
        assert all(b["vwap"] is None for b in bars)

    def test_known_open_days_widens_trust_beyond_this_payload(self):
        """A later fetch cycle's own payload can genuinely omit the open bar for an illiquid
        name even though an earlier cycle already captured it and it's sitting in the DB --
        found live 2026-08-09: ~16% of a session's bars sat NULL for exactly this reason.
        known_open_days lets run() tell parse_bars "trust this day anyway"."""
        import datetime as _dt
        mid_session = self._session(3, base_ts=SESSION_OPEN_TS + 3 * 3600)
        without_hint = itf.parse_bars(mid_session, "X")
        assert all(b["vwap"] is None for b in without_hint), "sanity: absent the hint, still NULL"

        session_date = _dt.datetime.fromtimestamp(SESSION_OPEN_TS, tz=itf._IST).date()
        with_hint = itf.parse_bars(mid_session, "X", known_open_days={session_date})
        assert all(b["vwap"] is not None for b in with_hint)

    def test_known_open_days_for_a_different_date_does_not_help(self):
        """The hint is per-date -- knowing yesterday had an open bar must not validate today's
        VWAP if today's own payload never showed an open bar."""
        import datetime as _dt
        mid_session = self._session(3, base_ts=SESSION_OPEN_TS + 3 * 3600)
        wrong_date = _dt.datetime.fromtimestamp(SESSION_OPEN_TS - 86400, tz=itf._IST).date()
        bars = itf.parse_bars(mid_session, "X", known_open_days={wrong_date})
        assert all(b["vwap"] is None for b in bars)

    def test_a_negative_volume_is_unknown_and_so_is_the_vwap_after_it(self):
        """AF-20270101-10: MoneyControl sent BEL's 09:15 bar of 2027-01-01 as -2,243,757 shares. The running total crossed
        zero at 14:00 and stored a VWAP of 444.49 on a stock whose high was 405.75."""
        next_day = SESSION_OPEN_TS + 86400
        bars = itf.parse_bars({
            "t": [SESSION_OPEN_TS, SESSION_OPEN_TS + 900, SESSION_OPEN_TS + 1800, next_day],
            "o": [100.0] * 4, "h": [101.0] * 4, "l": [99.0] * 4, "c": [100.0, 101.0, 101.0, 100.0],
            "v": [-500, 400, 200, 50],
        }, "BEL", known_open_days={datetime.datetime.fromtimestamp(SESSION_OPEN_TS, itf._IST).date()})
        assert [b["volume"] for b in bars] == [None, 400, 200, 50]
        assert [b["vwap"] is None for b in bars] == [True, True, True, False]

    def test_vwap_resets_across_sessions(self):
        day1 = self._session(2, SESSION_OPEN_TS)
        day2 = self._session(2, SESSION_OPEN_TS + 86400)
        merged = {k: day1[k] + day2[k] for k in day1}
        merged["h"] = [110.0, 110.0, 230.0, 230.0]
        merged["l"] = [90.0, 90.0, 190.0, 190.0]
        merged["c"] = [100.0, 100.0, 210.0, 210.0]
        bars = itf.parse_bars(merged, "X")
        assert bars[1]["vwap"] == pytest.approx(100.0)
        # day 2 must not inherit day 1's accumulation
        assert bars[3]["vwap"] == pytest.approx(210.0)


# ── DB-integration tests ──────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _restore_db_env():
    """Repoint POSTGRES_URL at a throwaway Postgres schema per test; restore + invalidate engine cache after."""
    import psycopg2
    from pg_test_support import (
        PG_TEST_SCHEMA_LOCK_NS, _pg_dsn, _sa_url, pg_available, drop_throwaway_schema,
    )
    if not pg_available():
        pytest.skip("live Postgres not reachable — set PGTEST_* or start the container")
    saved = {k: os.environ.get(k) for k in ("POSTGRES_URL", "USE_POSTGRES", "DATABASE_URL")}
    schema = f"t_{uuid.uuid4().hex[:12]}"
    admin = psycopg2.connect(**_pg_dsn())
    admin.autocommit = True
    admin_cur = admin.cursor()
    admin_cur.execute(f'CREATE SCHEMA "{schema}"')
    # See pg_test_support.purge_orphan_schemas: claim ownership before this schema has any
    # table of its own, or a concurrent sweep can read the pre-DDL gap as orphaned.
    admin_cur.execute("SELECT pg_advisory_lock(%s, hashtext(%s))", (PG_TEST_SCHEMA_LOCK_NS, schema))
    os.environ["USE_POSTGRES"] = "true"
    os.environ["POSTGRES_URL"] = _sa_url(schema)
    os.environ.pop("DATABASE_URL", None)
    yield
    import db_compat
    # MUST precede the DROP: pooled connections still scoped to this schema hold
    # AccessShareLocks on its tables, and DROP SCHEMA CASCADE needs AccessExclusiveLock.
    # reload() alone abandons the old engine cache with its sockets open. See dispose_engines().
    db_compat.dispose_engines()
    try:
        drop_throwaway_schema(admin, schema)
    finally:
        admin.close()
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    importlib.reload(db_compat)


def _make_db(symbols_with_mc: list):
    """Create nse_stocks + intraday_ohlcv in the throwaway Postgres schema.
    Returns a ConnWrapper for assertions."""
    import db_compat
    importlib.reload(db_compat)
    importlib.reload(itf)
    con = db_compat.connect()
    con.executescript("""
        CREATE TABLE nse_stocks (
            symbol TEXT PRIMARY KEY, mcsymbol TEXT, name TEXT, status TEXT
        );
        CREATE TABLE intraday_day_check (symbol TEXT, trade_date DATE, status TEXT);
        CREATE TABLE intraday_ohlcv (
            symbol   TEXT NOT NULL,
            datetime TEXT NOT NULL,
            open     REAL,
            high     REAL,
            low      REAL,
            close    REAL,
            volume   INTEGER,
            vwap     REAL,
            interval TEXT NOT NULL DEFAULT '15m',
            PRIMARY KEY (symbol, datetime, interval)
        );
    """)
    for symbol, mcsymbol in symbols_with_mc:
        con.execute("INSERT INTO nse_stocks (symbol, mcsymbol, status) VALUES (?, ?, 'ACTIVE')", (symbol, mcsymbol))
    con.commit()
    return con


def _good_fetch(mcsymbol, from_ts, to_ts):
    """Returns a 3-bar payload regardless of timestamps."""
    base = SESSION_OPEN_TS
    return {
        "t": [base, base + 900, base + 1800],
        "o": [100.0, 101.0, 102.0],
        "h": [105.0, 106.0, 107.0],
        "l": [98.0,  99.0, 100.0],
        "c": [103.0, 104.0, 105.0],
        "v": [10000, 11000, 12000],
    }


def _empty_fetch(mcsymbol, from_ts, to_ts):
    return None


class TestRunDb:
    def test_writes_bars_for_covered_symbols(self):
        con = _make_db([("INFY", "IT"), ("TCS", "TCS01")])
        n = itf.run(fetch_fn=_good_fetch)
        assert n == 6   # 3 bars × 2 symbols
        assert con.execute("SELECT COUNT(*) FROM intraday_ohlcv").fetchone()[0] == 6

    def test_bars_are_written_in_batches_not_one_round_trip_per_row(self, monkeypatch):
        """db_compat.executemany sends one round trip per row: 6.2M single-row intraday_ohlcv
        INSERTs in pg_stat_statements over 2.3 days (2026-10-28)."""
        con = _make_db([("INFY", "IT"), ("TCS", "TCS01")])

        def _per_row(*_a, **_k):
            raise AssertionError("bars written through per-row executemany")

        monkeypatch.setattr(itf, "executemany", _per_row, raising=False)
        assert itf.run(fetch_fn=_good_fetch) == 6
        assert con.execute("SELECT COUNT(*) FROM intraday_ohlcv").fetchone()[0] == 6

    def test_upsert_same_bars_no_duplicate(self):
        con = _make_db([("INFY", "IT")])
        itf.run(fetch_fn=_good_fetch)
        itf.run(fetch_fn=_good_fetch)
        assert con.execute("SELECT COUNT(*) FROM intraday_ohlcv").fetchone()[0] == 3

    def test_fetches_symbols_even_without_mcsymbol(self):
        """TechCharts is keyed by the raw NSE ticker, not mcsymbol (verified live against
        MoneyControl -- mcsymbol codes like RI/SBI/HDF01 return {"s":"error"} on this
        endpoint while the raw ticker works) -- a missing/blank mcsymbol must not exclude
        a stock from intraday fetching."""
        con = _make_db([("INFY", "IT"), ("NOCOVER", None)])
        n = itf.run(fetch_fn=_good_fetch)
        assert n == 6   # both INFY and NOCOVER fetched by raw symbol
        assert con.execute("SELECT COUNT(*) FROM intraday_ohlcv WHERE symbol='NOCOVER'").fetchone()[0] == 3

    def test_skips_symbols_that_are_not_active(self):
        """nse_stocks keeps retired aliases (INDUSIND, KOTAK, LARSEN...) as INACTIVE/DELISTED;
        fetching them failed on every run and filled stderr with 24 'all sources failed' lines
        that hid real failures (2026-10-28)."""
        con = _make_db([("INDUSINDBK", "IIB"), ("INDUSIND", "IIB")])
        con.execute("UPDATE nse_stocks SET status = 'INACTIVE' WHERE symbol = 'INDUSIND'")
        con.commit()
        seen = []

        def _capturing_fetch(sym, from_ts, to_ts):
            seen.append(sym)
            return _good_fetch(sym, from_ts, to_ts)

        itf.run(fetch_fn=_capturing_fetch)
        assert seen == ["INDUSINDBK"]

    def test_fetch_called_with_raw_symbol_not_mcsymbol(self):
        """Regression test for the bug this fetcher shipped with: passing mcsymbol (e.g.
        'RI' for RELIANCE) to TechCharts instead of the raw ticker silently returned zero
        bars for ~98% of the universe every cycle."""
        _make_db([("RELIANCE", "RI")])
        seen = []

        def _capturing_fetch(sym, from_ts, to_ts):
            seen.append(sym)
            return _good_fetch(sym, from_ts, to_ts)

        itf.run(fetch_fn=_capturing_fetch)
        assert seen == ["RELIANCE"]

    def test_skips_symbols_with_no_data(self):
        con = _make_db([("INFY", "IT")])
        n = itf.run(fetch_fn=_empty_fetch)
        assert n == 0

    def test_stores_symbol_and_interval(self):
        con = _make_db([("INFY", "IT")])
        itf.run(fetch_fn=_good_fetch)
        row = con.execute("SELECT symbol, interval FROM intraday_ohlcv LIMIT 1").fetchone()
        assert row[0] == "INFY"
        assert row[1] == "15m"

    def test_returns_total_bar_count(self):
        con = _make_db([("INFY", "IT"), ("TCS", "TCS01"), ("HDFC", "HDF01")])
        n = itf.run(fetch_fn=_good_fetch)
        assert n == 9   # 3 bars × 3 symbols


class TestKnownOpenDaysEndToEnd:
    """run() must consult the DB's own already-recorded bars, not just the current payload, so
    a later cycle whose fetch happens to omit the open bar doesn't overwrite a previously-good
    VWAP with NULL. Regression for the live 2026-08-09 finding (~16% of a session's bars sat
    NULL despite the DB already holding a real 09:15 bar for those symbols)."""

    def _today_session_open(self):
        """run()'s from_ts/to_ts are wall-clock-relative (time.time()), unlike the pure-function
        parse_bars tests above which use a fixed historical epoch -- fixtures here must be
        anchored to real "now" or _known_open_days' window filter would never see them."""
        import time as _time
        now_ist = itf.datetime.datetime.fromtimestamp(_time.time(), tz=itf._IST)
        return int(now_ist.replace(hour=9, minute=15, second=0, microsecond=0).timestamp())

    def _mid_session_fetch(self, mcsymbol, from_ts, to_ts):
        base = self._today_session_open() + 3 * 3600  # 3h in -- no open bar in this payload
        return {
            "t": [base, base + 900],
            "o": [100.0, 100.0], "h": [110.0, 110.0], "l": [90.0, 90.0], "c": [100.0, 100.0],
            "v": [1000, 1000],
        }

    def test_db_known_open_bar_lets_a_later_cycle_still_compute_vwap(self):
        con = _make_db([("INFY", "IT")])
        # Simulate an earlier cycle already having captured today's real 09:15 bar.
        open_dt = itf.datetime.datetime.fromtimestamp(self._today_session_open(), tz=itf._IST)
        open_str = open_dt.strftime("%Y-%m-%dT%H:%M:%S+05:30")
        con.execute(
            "INSERT INTO intraday_ohlcv (symbol, datetime, open, high, low, close, volume, vwap, interval) "
            "VALUES ('INFY', ?, 100.0, 100.0, 100.0, 100.0, 0, NULL, '15m')", (open_str,)
        )
        con.commit()
        itf.run(fetch_fn=self._mid_session_fetch, lookback_days=1)
        rows = con.execute(
            "SELECT vwap FROM intraday_ohlcv WHERE symbol='INFY' AND datetime > ?", (open_str,)
        ).fetchall()
        assert rows, "the mid-session payload's bars must still be written"
        assert all(r[0] is not None for r in rows), (
            "the DB already had a real open bar for this symbol/day -- this cycle's own "
            "payload lacking it must not force VWAP back to NULL"
        )

    def test_without_a_prior_open_bar_vwap_stays_null_as_before(self):
        """Negative control: no known-open hint exists anywhere -- behaviour must be unchanged
        from before this fix (NULL, not a guess)."""
        con = _make_db([("INFY", "IT")])
        itf.run(fetch_fn=self._mid_session_fetch, lookback_days=1)
        rows = con.execute("SELECT vwap FROM intraday_ohlcv WHERE symbol='INFY'").fetchall()
        assert rows and all(r[0] is None for r in rows)


class TestStoredBarsKeepTheirBasis:
    """MoneyControl back-adjusts its 15m history after a split or bonus, and countback returns
    weeks of bars per call, so a refetch after an ex-date rewrote already-stored sessions on the
    new basis while older ones kept the old: SPAL 2026-12-07 held bars at 995 and 196 on one day
    (AF-20261211-01). intraday_ohlcv is the raw series the graders rely on (AF-20261118-07)."""

    def _scaled(self, base_ts, k):
        return lambda *_a: {
            "t": [base_ts, base_ts + 900, base_ts + 1800],
            "o": [100.0 * k] * 3, "h": [105.0 * k] * 3, "l": [98.0 * k] * 3, "c": [103.0 * k] * 3,
            "v": [10000, 11000, 12000],
        }

    def _closes(self, con):
        return [r[0] for r in con.execute(
            "SELECT close FROM intraday_ohlcv WHERE symbol='INFY' ORDER BY datetime").fetchall()]

    def test_past_session_is_not_rewritten_by_a_rebased_refetch(self):
        con = _make_db([("INFY", "IT")])
        itf.run(fetch_fn=self._scaled(SESSION_OPEN_TS, 1.0))
        itf.run(fetch_fn=self._scaled(SESSION_OPEN_TS, 0.2))
        assert self._closes(con) == pytest.approx([103.0] * 3)

    def test_a_missing_slot_on_a_stored_past_session_is_not_filled_on_the_new_basis(self):
        # Live 2026-12-11: KAPSTON 2026-12-03 gained a 120.51 bar beside 25 bars at ~600.
        con = _make_db([("INFY", "IT")])
        itf.run(fetch_fn=self._scaled(SESSION_OPEN_TS, 1.0))
        wider = self._scaled(SESSION_OPEN_TS, 0.2)()
        for k in ("t", "o", "h", "l", "c", "v"):
            wider[k] = wider[k] + [wider[k][-1] + (900 if k == "t" else 0)]
        itf.run(fetch_fn=lambda *_a: wider)
        assert self._closes(con) == pytest.approx([103.0] * 3)

    def test_the_shared_upsert_drops_zero_priced_bars(self):
        """moneycontrol_fetcher calls _upsert_bars directly, so parse_bars' guard never sees its bars."""
        con = _make_db([("INFY", "IT")])
        bar = lambda t, p: {"symbol": "INFY", "datetime": f"2026-06-15T{t}:00+05:30", "open": p, "high": p, "low": p,
                            "close": p, "volume": 1, "vwap": None, "interval": "15m"}
        itf._upsert_bars([bar("09:15", 103.0), bar("09:30", 0.0)])
        assert self._closes(con) == pytest.approx([103.0])

    def test_the_shared_upsert_skips_an_empty_bar_and_keeps_the_stored_price(self):
        """AF-20261221-05: 3,995 of the 66,206 bars of 2026-12-28 were empty slots, and an empty slot overwrote a price."""
        con = _make_db([("INFY", "IT")])
        bar = lambda p, v: {"symbol": "INFY", "datetime": datetime.datetime.now(itf._IST).replace(
            hour=9, minute=15, second=0, microsecond=0).isoformat(), "open": p, "high": p, "low": p, "close": p,
            "volume": v, "vwap": None, "interval": "15m"}
        assert itf._upsert_bars([bar(103.0, 5)]) == 1
        assert itf._upsert_bars([bar(None, 0)]) == 0
        assert self._closes(con) == pytest.approx([103.0])

    def test_the_shared_upsert_never_stores_a_negative_volume_or_erases_a_good_one(self):
        """AF-20270101-10: after the close MoneyControl's negative opening bars replaced the volumes Yahoo had given."""
        con = _make_db([("INFY", "IT")])
        bar = lambda v: {"symbol": "INFY", "datetime": datetime.datetime.now(itf._IST).replace(
            hour=9, minute=15, second=0, microsecond=0).isoformat(), "open": 103.0, "high": 103.0, "low": 103.0,
            "close": 103.0, "volume": v, "vwap": None, "interval": "15m"}
        stored = lambda: con.execute("SELECT volume FROM intraday_ohlcv WHERE symbol='INFY'").fetchone()[0]
        itf._upsert_bars([bar(-7)])
        assert stored() is None
        itf._upsert_bars([bar(500)])
        itf._upsert_bars([bar(-7)])
        assert stored() == 500

    def test_a_session_taken_out_by_the_exchange_check_is_not_refilled(self):
        con = _make_db([("INFY", "IT")])
        con.execute("INSERT INTO intraday_day_check (symbol, trade_date, status) VALUES ('INFY', ?, 'bad')",
                    (datetime.datetime.fromtimestamp(SESSION_OPEN_TS, itf._IST).date().isoformat(),))
        con.commit()
        itf.run(fetch_fn=self._scaled(SESSION_OPEN_TS, 1.0))
        assert self._closes(con) == []

    def test_current_session_bars_still_update(self):
        con = _make_db([("INFY", "IT")])
        today = TestKnownOpenDaysEndToEnd()._today_session_open()
        itf.run(fetch_fn=self._scaled(today, 1.0), lookback_days=1)
        itf.run(fetch_fn=self._scaled(today, 1.1), lookback_days=1)
        assert self._closes(con) == pytest.approx([103.0 * 1.1] * 3)

    def test_a_null_vwap_does_not_erase_a_stored_one(self):
        con = _make_db([("INFY", "IT")])
        today = TestKnownOpenDaysEndToEnd()._today_session_open()
        itf.run(fetch_fn=self._scaled(today, 1.0), lookback_days=1)
        bars = itf.parse_bars(self._scaled(today, 1.0)(), "INFY")
        assert all(b["vwap"] is not None for b in bars)
        itf._upsert_bars([{**b, "vwap": None} for b in bars])
        vwaps = [r[0] for r in con.execute("SELECT vwap FROM intraday_ohlcv WHERE symbol='INFY'").fetchall()]
        assert len(vwaps) == 3 and all(v is not None for v in vwaps)


def test_every_intraday_ohlcv_writer_uses_the_shared_upsert():
    """moneycontrol_fetcher wrote its own copy of the upsert (vwap NULL on every crawled bar)."""
    import glob
    writers = sorted(
        os.path.basename(p) for p in glob.glob(os.path.join(SERVER_DIR, "*.py"))
        if "INSERT INTO intraday_ohlcv" in open(p, encoding="utf-8", errors="ignore").read())
    assert writers == ["intraday_day_check.py", "intraday_fetcher.py"]   # the check replaces whole sessions it has verified


# ── Dual-source (MC + Yahoo) dispatch ───────────────────────────────────────────

class TestDualSourceFetch:
    """run() with fetch_fn=None takes the live dual-source path (_fetch_dual), which
    alternates MC/Yahoo as primary per symbol and falls back to the other source on a
    miss. Network calls are avoided by monkeypatching the module-level _fetch_live /
    _fetch_yahoo functions _fetch_dual actually calls."""

    def test_falls_back_to_yahoo_when_mc_has_no_data(self, monkeypatch):
        con = _make_db([("NOMCDATA", None)])
        monkeypatch.setattr(itf, "_fetch_live", lambda symbol, from_ts, to_ts, countback=500, errors=None: None)
        monkeypatch.setattr(itf, "_fetch_yahoo", lambda symbol, from_ts, to_ts, countback=500, errors=None: _good_fetch(symbol, from_ts, to_ts))
        n = itf.run()
        assert n == 3
        assert con.execute("SELECT COUNT(*) FROM intraday_ohlcv WHERE symbol='NOMCDATA'").fetchone()[0] == 3

    def test_primary_error_is_not_stderr_when_fallback_succeeds(self, monkeypatch, capsys):
        _make_db([("FALLBACKOK", None)])

        def broken_mc(symbol, from_ts, to_ts, countback=500, errors=None):
            if errors is not None:
                errors.append("mc: timed out")
            return None

        monkeypatch.setattr(itf, "_fetch_live", broken_mc)
        monkeypatch.setattr(
            itf, "_fetch_yahoo",
            lambda symbol, from_ts, to_ts, countback=500, errors=None:
                _good_fetch(symbol, from_ts, to_ts),
        )
        assert itf.run() == 3
        assert capsys.readouterr().err == ""

    def test_falls_back_to_mc_when_yahoo_has_no_data(self, monkeypatch):
        con = _make_db([("NOYAHOODATA", None)])
        monkeypatch.setattr(itf, "_fetch_live", lambda symbol, from_ts, to_ts, countback=500, errors=None: _good_fetch(symbol, from_ts, to_ts))
        monkeypatch.setattr(itf, "_fetch_yahoo", lambda symbol, from_ts, to_ts, countback=500, errors=None: None)
        n = itf.run()
        assert n == 3
        assert con.execute("SELECT COUNT(*) FROM intraday_ohlcv WHERE symbol='NOYAHOODATA'").fetchone()[0] == 3

    def test_both_sources_empty_counts_as_failed_not_written(self, monkeypatch):
        con = _make_db([("NODATAANYWHERE", None)])
        monkeypatch.setattr(itf, "_fetch_live", lambda *a, **k: None)
        monkeypatch.setattr(itf, "_fetch_yahoo", lambda *a, **k: None)
        n = itf.run()
        assert n == 0
        assert con.execute("SELECT COUNT(*) FROM intraday_ohlcv").fetchone()[0] == 0

    def test_both_source_errors_emit_one_actionable_line(self, monkeypatch, capsys):
        _make_db([("BOTHFAIL", None)])

        def fail(source):
            def _inner(symbol, from_ts, to_ts, countback=500, errors=None):
                if errors is not None:
                    errors.append(f"{source}: unavailable")
                return None
            return _inner

        monkeypatch.setattr(itf, "_fetch_live", fail("mc"))
        monkeypatch.setattr(itf, "_fetch_yahoo", fail("yahoo"))
        assert itf.run() == 0
        err = capsys.readouterr().err
        assert err.count("BOTHFAIL") == 1
        assert "mc: unavailable" in err and "yahoo: unavailable" in err

    def test_both_sources_get_used_across_the_universe(self, monkeypatch):
        """Regression guard for the load-distribution goal: with both sources healthy,
        neither source should end up handling 100% of the universe."""
        symbols = [(f"SYM{i}", None) for i in range(20)]
        con = _make_db(symbols)
        mc_hits, yahoo_hits = [], []

        def fake_mc(symbol, from_ts, to_ts, countback=500, errors=None):
            mc_hits.append(symbol)
            return _good_fetch(symbol, from_ts, to_ts)

        def fake_yahoo(symbol, from_ts, to_ts, countback=500, errors=None):
            yahoo_hits.append(symbol)
            return _good_fetch(symbol, from_ts, to_ts)

        monkeypatch.setattr(itf, "_fetch_live", fake_mc)
        monkeypatch.setattr(itf, "_fetch_yahoo", fake_yahoo)
        monkeypatch.setattr(itf, "_after_close", lambda: False, raising=False)
        itf.run()
        # Each symbol's primary source succeeds immediately, so no fallback calls happen --
        # every symbol hits exactly one of the two sources, split by index parity.
        assert len(mc_hits) + len(yahoo_hits) == 20
        assert len(mc_hits) > 0
        assert len(yahoo_hits) > 0

    @pytest.mark.parametrize("days_ago, yahoo_volume, after_close, asked, stored", [
        (0, 500, False, 1, 500),        # today's volume is negative: the other source has it
        (0, None, False, 1, None),      # nobody else answers: unknown
        (0, 0, False, 1, None),         # Yahoo sends 0 for a bar it has no volume for
        (1, 500, False, 0, None),       # an earlier session's fault must not make the whole half ask Yahoo
        (0, 500, True, 0, None),        # after the close the volume stored during the session stays (AF-20261228-09)
    ])
    def test_a_negative_volume_today_comes_from_yahoo_and_the_prices_do_not(
            self, monkeypatch, days_ago, yahoo_volume, after_close, asked, stored):
        """AF-20270101-10: dropping the opening bar alone still leaves the ranker's session VWAP wrong."""
        con = _make_db([("BEL", None)])
        today = TestKnownOpenDaysEndToEnd()._today_session_open()

        def payload(close, volumes, back=0):
            return {"t": [today - back * 86400, today + 900], "o": [close] * 2, "h": [close] * 2, "l": [close] * 2,
                    "c": [close] * 2, "v": volumes}

        monkeypatch.setattr(itf, "_fetch_live", lambda *a, **k: payload(100.0, [-500, 400], days_ago))
        yahoo_calls = []

        def fake_yahoo(*a, **k):
            yahoo_calls.append(a)
            return None if yahoo_volume is None else payload(200.0, [yahoo_volume, 999])

        monkeypatch.setattr(itf, "_fetch_yahoo", fake_yahoo)
        monkeypatch.setattr(itf, "_after_close", lambda: after_close)
        itf.run(symbols=["BEL"])
        rows = con.execute("SELECT close, volume FROM intraday_ohlcv WHERE symbol='BEL' ORDER BY datetime").fetchall()
        assert [float(r[0]) for r in rows] == [100.0, 100.0]
        assert [r[1] for r in rows] == [stored, 400]
        assert len(yahoo_calls) == asked

    def test_after_the_close_every_symbol_is_asked_at_moneycontrol_first(self, monkeypatch):
        """2026-12-29: Yahoo's last bar was still changing at 16:00; 26 liquid stocks were stored up to 4.45% off the close."""
        _make_db([(f"SYM{i}", None) for i in range(20)])
        mc_hits, yahoo_hits = [], []

        def fake_mc(symbol, from_ts, to_ts, countback=500, errors=None):
            mc_hits.append(symbol)
            return None if symbol == "SYM3" else _good_fetch(symbol, from_ts, to_ts)

        def fake_yahoo(symbol, from_ts, to_ts, countback=500, errors=None):
            yahoo_hits.append(symbol)
            return _good_fetch(symbol, from_ts, to_ts)

        monkeypatch.setattr(itf, "_fetch_live", fake_mc)
        monkeypatch.setattr(itf, "_fetch_yahoo", fake_yahoo)
        monkeypatch.setattr(itf, "_after_close", lambda: True, raising=False)
        itf.run()
        assert len(mc_hits) == 20
        assert yahoo_hits == ["SYM3"]          # still the fallback

    def test_the_close_is_1530_ist(self):
        at = lambda h, m: datetime.datetime(2026, 12, 29, h, m, tzinfo=itf._IST)
        assert not itf._after_close(at(15, 29))
        assert itf._after_close(at(15, 30)) and itf._after_close(at(16, 0))
