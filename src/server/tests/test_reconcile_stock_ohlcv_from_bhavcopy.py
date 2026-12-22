"""Unit tests for reconcile_stock_ohlcv_from_bhavcopy.py (no network -- always runs in CI).

See that file's own docstring and .claude/rules/data-sources.md / AF-20260903-01 for why
this exists: Yahoo's batch quote fetch can silently drop symbols (RELIANCE, live-verified
2026-09-03; PAYTM, a second independent instance found comparing 2026-09-02's tables) from
stock_ohlcv's daily EOD write with no error. This reconciles that day's stock_ohlcv against
the exchange's own bhavcopy (nse_universe_history, already written daily by
nse_bhavcopy_fetcher.py) -- filling anything Yahoo missed, correcting anything it got wrong,
and quarantining (not deleting/nulling) malformed Yahoo rows absent from the official file,
without silently widening stock_ohlcv's universe to bhavcopy's ETFs/micro-caps that aren't
in nse_stocks (this platform's canonical master).
"""
import os
import sqlite3
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from pg_test_support import pg_memory_conn  # noqa: E402

import reconcile_stock_ohlcv_from_bhavcopy as rec  # noqa: E402


def _make_conn():
    conn = pg_memory_conn()
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE nse_stocks (symbol TEXT PRIMARY KEY)")
    conn.execute("""CREATE TABLE nse_universe_history (
        date TEXT NOT NULL, symbol TEXT NOT NULL, series TEXT,
        prev_close REAL, open REAL, high REAL, low REAL, close REAL,
        avg_price REAL, volume REAL, turnover_lacs REAL, num_trades REAL,
        deliv_qty REAL, deliv_pct REAL,
        PRIMARY KEY (date, symbol, series)
    )""")
    conn.execute("""CREATE TABLE stock_ohlcv (
        symbol TEXT NOT NULL, date DATE NOT NULL,
        open REAL, high REAL, low REAL, close REAL, volume BIGINT,
        is_suspect BIGINT, adjustment_basis TEXT, suspect_reason TEXT,
        PRIMARY KEY (symbol, date)
    )""")
    conn.commit()
    return conn


def _seed_master(conn, *symbols):
    for s in symbols:
        conn.execute("INSERT INTO nse_stocks (symbol) VALUES (?)", (s,))
    conn.commit()


def _seed_bhavcopy(conn, date, symbol, o, h, l, c, v, series='EQ'):
    conn.execute(
        "INSERT INTO nse_universe_history (date, symbol, series, open, high, low, close, volume) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (date, symbol, series, o, h, l, c, v),
    )
    conn.commit()


class TestReconcileFillsMissingSymbol:
    def test_symbol_missing_from_stock_ohlcv_gets_filled_from_bhavcopy(self):
        """The exact RELIANCE case: Yahoo's batch fetch dropped it, bhavcopy has it."""
        conn = _make_conn()
        _seed_master(conn, 'RELIANCE')
        _seed_bhavcopy(conn, '2026-09-03', 'RELIANCE', 1298.0, 1321.9, 1293.1, 1313.1, 13497841)

        result = rec.reconcile(conn, trade_date='2026-09-03')

        assert result['written'] == 1
        row = dict(conn.execute(
            "SELECT * FROM stock_ohlcv WHERE symbol='RELIANCE' AND date::text='2026-09-03'"
        ).fetchone())
        assert row['close'] == 1313.1
        assert row['volume'] == 13497841
        assert row['adjustment_basis'] == 'nse_bhavcopy_raw'
        assert row['is_suspect'] == 0


class TestReconcileCorrectsExistingSymbol:
    def test_wrong_yahoo_value_is_overwritten_by_bhavcopy(self):
        """A symbol Yahoo DID write, but with a value that drifted from the exchange's own
        print -- reconcile(overwrite=True) (the default) must correct it."""
        conn = _make_conn()
        _seed_master(conn, 'INFY')
        conn.execute(
            "INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) "
            "VALUES ('INFY', '2026-09-03', 1500.0, 1510.0, 1495.0, 1505.0, 5000000)"
        )
        conn.commit()
        _seed_bhavcopy(conn, '2026-09-03', 'INFY', 1499.5, 1511.2, 1494.0, 1508.75, 5123456)

        result = rec.reconcile(conn, trade_date='2026-09-03')

        assert result['written'] == 1
        row = dict(conn.execute(
            "SELECT * FROM stock_ohlcv WHERE symbol='INFY' AND date::text='2026-09-03'"
        ).fetchone())
        assert row['close'] == 1508.75
        assert row['volume'] == 5123456
        assert row['is_suspect'] == 0

    def test_yahoo_row_absent_from_all_official_series_is_quarantined(self):
        """CCAVENUE 2026-10-13 shape: Yahoo stitched stale pre-consolidation fields to a
        new-scale close while the symbol had no row in NSE's broad official file."""
        conn = _make_conn()
        _seed_master(conn, 'INFY', 'CCAVENUE')
        _seed_bhavcopy(conn, '2026-10-13', 'INFY', 1500.0, 1510.0, 1490.0, 1505.0, 1000)
        conn.execute(
            "INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume, is_suspect) "
            "VALUES ('CCAVENUE', '2026-10-13', 14.91, 138.5, 13.61, 138.5, 42600000, 0)"
        )
        conn.commit()

        result = rec.reconcile(conn, trade_date='2026-10-13')

        row = dict(conn.execute(
            "SELECT * FROM stock_ohlcv WHERE symbol='CCAVENUE' AND date::text='2026-10-13'"
        ).fetchone())
        assert result['quarantined'] == 1
        assert row['is_suspect'] == 1
        assert row['suspect_reason'] == 'absent_from_official_bhavcopy'
        assert row['close'] == 138.5, "quarantine preserves the source row for forensics"

    def test_overwrite_false_never_touches_an_existing_row(self):
        conn = _make_conn()
        _seed_master(conn, 'INFY')
        conn.execute(
            "INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) "
            "VALUES ('INFY', '2026-09-03', 1500.0, 1510.0, 1495.0, 1505.0, 5000000)"
        )
        conn.commit()
        _seed_bhavcopy(conn, '2026-09-03', 'INFY', 1499.5, 1511.2, 1494.0, 1508.75, 5123456)

        rec.reconcile(conn, trade_date='2026-09-03', overwrite=False)

        row = dict(conn.execute(
            "SELECT * FROM stock_ohlcv WHERE symbol='INFY' AND date::text='2026-09-03'"
        ).fetchone())
        assert row['close'] == 1505.0, "overwrite=False must leave the existing row untouched"
        assert row['is_suspect'] is None


def _seed_complete_file(conn, date, n=1500):
    """A complete official file: >= COMPLETE_FILE_MIN_SYMBOLS distinct symbols (not in nse_stocks)."""
    conn.execute(
        "INSERT INTO nse_universe_history (date, symbol, series, open, high, low, close, volume) "
        "SELECT ?, 'FILLER' || g, 'EQ', 10, 10, 10, 10, 1 FROM generate_series(1, ?) g",
        (date, n))
    conn.commit()


def _ghost_row(conn, symbol, date):
    return dict(conn.execute(
        "SELECT * FROM stock_ohlcv WHERE symbol=? AND date::text=?", (symbol, date)).fetchone())


class TestReconcileQuarantinesGhostBars:
    """CCAVENUE 2026-10-14 shape: a normal-looking forward-filled copy of an earlier bar for a
    real NSE listing that is absent from a COMPLETE official bhavcopy -- it did not trade."""

    def _setup(self, conn, file_symbols=1500):
        _seed_master(conn, 'INFY', 'CCAVENUE', 'KOTAK')
        _seed_bhavcopy(conn, '2026-10-12', 'CCAVENUE', 14.91, 15.03, 13.61, 13.83, 42602780)
        _seed_bhavcopy(conn, '2026-10-14', 'INFY', 1500.0, 1510.0, 1490.0, 1505.0, 1000)
        _seed_complete_file(conn, '2026-10-14', file_symbols)
        for sym, px in (('CCAVENUE', 13.83), ('KOTAK', 1800.0)):
            conn.execute(
                "INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume, is_suspect) "
                "VALUES (?, '2026-10-14', ?, ?, ?, ?, 42602780, 0)", (sym, px, px * 1.02, px * 0.98, px))
        conn.commit()

    def test_normal_shaped_ghost_on_complete_file_is_quarantined(self):
        conn = _make_conn()
        self._setup(conn)

        result = rec.reconcile(conn, trade_date='2026-10-14')

        row = _ghost_row(conn, 'CCAVENUE', '2026-10-14')
        assert row['is_suspect'] == 1
        assert row['suspect_reason'] == rec.GHOST_REASON
        assert row['close'] == 13.83, "quarantine flags, never rewrites the bar"
        assert result['quarantined'] == 1
        assert result['quality'] == {'2026-10-14': 1}

    def test_symbol_never_in_any_official_file_is_an_alias_not_a_ghost(self):
        """KOTAK/INDUSIND/JIOFINANCIAL (live 2026-10-14): nse_stocks aliases with 0 bhavcopy
        rows ever and real, varying prices -- absence there is a naming mismatch."""
        conn = _make_conn()
        self._setup(conn)

        rec.reconcile(conn, trade_date='2026-10-14')

        assert _ghost_row(conn, 'KOTAK', '2026-10-14')['is_suspect'] == 0

    def test_incomplete_file_keeps_the_shape_only_rule(self):
        conn = _make_conn()
        self._setup(conn, file_symbols=100)

        result = rec.reconcile(conn, trade_date='2026-10-14')

        assert _ghost_row(conn, 'CCAVENUE', '2026-10-14')['is_suspect'] == 0
        assert result['quarantined'] == 0

    def test_rerun_is_idempotent(self):
        conn = _make_conn()
        self._setup(conn)
        rec.reconcile(conn, trade_date='2026-10-14')

        again = rec.reconcile(conn, trade_date='2026-10-14')

        assert again['quarantined'] == 0
        assert _ghost_row(conn, 'CCAVENUE', '2026-10-14')['is_suspect'] == 1

    def test_a_non_eq_series_row_means_it_traded(self):
        conn = _make_conn()
        self._setup(conn)
        _seed_bhavcopy(conn, '2026-10-14', 'CCAVENUE', 138.0, 139.0, 137.0, 138.5, 5000, series='BE')

        rec.reconcile(conn, trade_date='2026-10-14')

        assert _ghost_row(conn, 'CCAVENUE', '2026-10-14')['is_suspect'] == 0


class TestReconcileSeriesFilter:
    def test_non_eq_series_never_reaches_stock_ohlcv(self):
        """nse_universe_history carries SM/BE/ST/BZ series too -- stock_ohlcv's canonical
        universe is EQ-only (matching stocklist.ts), so a BE (trade-to-trade) print must
        never land here."""
        conn = _make_conn()
        _seed_master(conn, 'SOMEBE')
        _seed_bhavcopy(conn, '2026-09-03', 'SOMEBE', 100.0, 105.0, 99.0, 102.0, 1000, series='BE')

        result = rec.reconcile(conn, trade_date='2026-09-03')

        assert result['written'] == 0
        row = conn.execute("SELECT * FROM stock_ohlcv WHERE symbol='SOMEBE'").fetchone()
        assert row is None


    def test_a_held_non_eq_bar_is_corrected_to_the_official_one(self):
        """AF-20261222-70: MACPOWER traded in BE and kept Yahoo's bar, open equal to close."""
        conn = _make_conn()
        _seed_master(conn, 'MACPOWER', 'MOVED')
        _seed_bhavcopy(conn, '2026-09-03', 'MACPOWER', 904.1, 905.5, 904.1, 905.1, 1000, series='BE')
        _seed_bhavcopy(conn, '2026-09-03', 'MOVED', 50.0, 52.0, 49.0, 51.0, 700, series='EQ')
        _seed_bhavcopy(conn, '2026-09-03', 'MOVED', 40.0, 42.0, 39.0, 41.0, 5, series='BZ')
        yahoo = ("INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume, is_suspect) "
                 "VALUES (?, ?, 903.58, 903.97, 902.58, 903.58, 1000, 0)")
        for sym, day in (('MACPOWER', '2026-09-03'), ('MACPOWER', '2026-09-02'), ('MOVED', '2026-09-03')):
            conn.execute(yahoo, (sym, day))
        conn.commit()
        bar = lambda sym, day: tuple(round(v, 2) for v in tuple(conn.execute(
            "SELECT open, high, low, close, volume FROM stock_ohlcv WHERE symbol=? AND date=?", (sym, day)).fetchone()))

        rec.reconcile(conn, trade_date='2026-09-03', overwrite=False)
        assert bar('MACPOWER', '2026-09-03') == (903.58, 903.97, 902.58, 903.58, 1000)

        result = rec.reconcile(conn, trade_date='2026-09-03')
        assert result['corrected_non_eq'] == 1
        assert bar('MACPOWER', '2026-09-03') == (904.1, 905.5, 904.1, 905.1, 1000)
        assert bar('MACPOWER', '2026-09-02')[3] == 903.58                 # only the session being reconciled
        assert bar('MOVED', '2026-09-03') == (50.0, 52.0, 49.0, 51.0, 700)  # EQ wins when both series print


class TestReconcileUniverseScoping:
    def test_eq_series_symbol_outside_nse_stocks_is_excluded(self):
        """Live-checked 2026-09-03 (date 2026-09-02): bhavcopy's EQ series alone carries
        2,646 symbols against stock_ohlcv's 2,436 -- but 209 of that 210-row gap are ETFs
        (ABSLBANETF, AONEGOLD, ...) and micro-caps outside nse_stocks entirely. An EQ-series
        bhavcopy row for a symbol nse_stocks doesn't track must not silently widen
        stock_ohlcv's universe -- only the JOIN against nse_stocks makes this table's
        297-line-blast-radius-safe."""
        conn = _make_conn()
        # deliberately NOT seeded into nse_stocks -- an ETF bhavcopy carries as series='EQ' too
        _seed_bhavcopy(conn, '2026-09-03', 'SOMEETF', 50.0, 51.0, 49.5, 50.5, 200000)

        result = rec.reconcile(conn, trade_date='2026-09-03')

        assert result['written'] == 0
        row = conn.execute("SELECT * FROM stock_ohlcv WHERE symbol='SOMEETF'").fetchone()
        assert row is None


class TestReconcileNoBhavcopyIsCleanNoop:
    def test_no_rows_for_date_does_not_touch_stock_ohlcv(self):
        """The 'ELSE NULL erases history' anti-pattern (recurring-bugs.md): a day with no
        published bhavcopy (holiday, upstream outage) must be a clean no-op, never a wipe."""
        conn = _make_conn()
        _seed_master(conn, 'INFY')
        conn.execute(
            "INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) "
            "VALUES ('INFY', '2026-09-03', 1500.0, 1510.0, 1495.0, 1505.0, 5000000)"
        )
        conn.commit()

        result = rec.reconcile(conn, trade_date='2026-09-03')

        assert result['written'] == 0
        assert result.get('skipped')
        row = dict(conn.execute(
            "SELECT * FROM stock_ohlcv WHERE symbol='INFY' AND date::text='2026-09-03'"
        ).fetchone())
        assert row['close'] == 1505.0, "a day with no bhavcopy rows must not touch existing data"


class TestReconcileDefaultsToLatestDate:
    def test_no_trade_date_arg_resolves_to_max_bhavcopy_date(self):
        conn = _make_conn()
        _seed_master(conn, 'INFY')
        _seed_bhavcopy(conn, '2026-09-01', 'INFY', 1490.0, 1500.0, 1485.0, 1495.0, 4000000)
        _seed_bhavcopy(conn, '2026-09-02', 'INFY', 1495.0, 1505.0, 1490.0, 1500.0, 4200000)

        result = rec.reconcile(conn)

        assert result['trade_date'] == '2026-09-02'
        row = dict(conn.execute(
            "SELECT * FROM stock_ohlcv WHERE symbol='INFY' AND date::text='2026-09-02'"
        ).fetchone())
        assert row['close'] == 1500.0


# ── fill_gaps (AF-20261220-06): a name admitted or fetched late kept only the bars since then; PAYTM had 79
#    sessions missing and read as a +40% one-day move, and 755 core names lacked the 2026-02-01 Budget session.
def _gap_tables(conn):
    conn.execute("CREATE TABLE nse_stocks (symbol TEXT PRIMARY KEY)")
    conn.execute("CREATE TABLE nse_universe_history (date DATE, symbol TEXT, series TEXT, open REAL, high REAL, "
                 "low REAL, close REAL, volume BIGINT, PRIMARY KEY (date, symbol, series))")
    conn.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE, open REAL, high REAL, low REAL, close REAL, "
                 "volume BIGINT, adjustment_basis TEXT, is_suspect INTEGER DEFAULT 0, suspect_reason TEXT, "
                 "PRIMARY KEY (symbol, date))")
    conn.execute("CREATE TABLE ohlcv_adjustment_factors (symbol TEXT, ex_date TEXT, factor REAL)")


def _raw(conn, sym, day, close, vol=1000, series='EQ'):
    conn.execute("INSERT INTO nse_universe_history VALUES (?,?,?,?,?,?,?,?)",
                 (day, sym, series, close, close + 2, close - 2, close, vol))


def _bar(conn, sym, day, close, vol=1000):
    conn.execute("INSERT INTO stock_ohlcv (symbol,date,open,high,low,close,volume) VALUES (?,?,?,?,?,?,?)",
                 (sym, day, close, close + 2, close - 2, close, vol))


def _stored(conn, sym):
    return {str(r[0])[:10]: (round(r[1], 2), r[2], r[3]) for r in conn.execute(
        "SELECT date, close, volume, adjustment_basis FROM stock_ohlcv WHERE symbol = ?", (sym,)).fetchall()}


def test_fill_gaps_fills_interior_leading_and_trailing_gaps_on_the_stored_basis(pg_conn):
    from reconcile_stock_ohlcv_from_bhavcopy import fill_gaps
    _gap_tables(pg_conn)
    for s in ('SPLIT', 'NEW', 'BEONLY'):
        pg_conn.execute("INSERT INTO nse_stocks VALUES (?)", (s,))
    # SPLIT was later split 1:2, so its stored history is at half the raw price and twice the volume
    for day, raw in (('2026-12-01', 100), ('2026-12-02', 110), ('2026-12-03', 120)):
        _raw(pg_conn, 'SPLIT', day, raw)
    _bar(pg_conn, 'SPLIT', '2026-12-01', 50, 2000); _bar(pg_conn, 'SPLIT', '2026-12-03', 60, 2000)
    # NEW listed on 12-01 and was only admitted on 12-03
    for day, raw in (('2026-12-01', 200), ('2026-12-02', 210), ('2026-12-03', 220)):
        _raw(pg_conn, 'NEW', day, raw)
    _bar(pg_conn, 'NEW', '2026-12-03', 220)
    # BEONLY moved to trade-to-trade (series BE) on the last session
    _raw(pg_conn, 'BEONLY', '2026-12-02', 300); _raw(pg_conn, 'BEONLY', '2026-12-03', 310, series='BE')
    _bar(pg_conn, 'BEONLY', '2026-12-02', 300)
    _raw(pg_conn, 'NOTTRACKED', '2026-12-02', 10)

    assert fill_gaps(pg_conn, days=30)['filled'] == 4
    assert _stored(pg_conn, 'SPLIT')['2026-12-02'] == (55.0, 2000, 'split_only')
    assert _stored(pg_conn, 'NEW')['2026-12-01'] == (200.0, 1000, 'nse_bhavcopy_raw')
    assert _stored(pg_conn, 'BEONLY')['2026-12-03'] == (310.0, 1000, 'nse_bhavcopy_raw')
    assert _stored(pg_conn, 'NOTTRACKED') == {}
    assert fill_gaps(pg_conn, days=30)['filled'] == 0          # idempotent


def test_fill_gaps_applies_a_split_that_falls_inside_the_gap(pg_conn):
    """CORDELIA: admitted after its 1:10 split, so the only stored bars are already on the new basis."""
    from reconcile_stock_ohlcv_from_bhavcopy import fill_gaps
    _gap_tables(pg_conn)
    pg_conn.execute("INSERT INTO nse_stocks VALUES ('C')")
    pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('C', '2026-12-02', 0.1)")
    for day, raw in (('2026-12-01', 1000), ('2026-12-02', 101), ('2026-12-03', 102)):
        _raw(pg_conn, 'C', day, raw)
    _bar(pg_conn, 'C', '2026-12-03', 102)
    assert fill_gaps(pg_conn, days=30) == {'filled': 2, 'symbols': 1, 'ambiguous': 0}
    got = _stored(pg_conn, 'C')
    assert got['2026-12-01'] == (100.0, 10000, 'split_only')
    assert got['2026-12-02'] == (101.0, 1000, 'nse_bhavcopy_raw')


def test_fill_gaps_leaves_a_gap_that_spans_a_basis_change(pg_conn):
    """Neighbours on different bases do not say which one the missing day belongs to."""
    from reconcile_stock_ohlcv_from_bhavcopy import fill_gaps
    _gap_tables(pg_conn)
    pg_conn.execute("INSERT INTO nse_stocks VALUES ('X')")
    for day, raw in (('2026-12-01', 100), ('2026-12-02', 100), ('2026-12-03', 50)):
        _raw(pg_conn, 'X', day, raw)
    _bar(pg_conn, 'X', '2026-12-01', 50); _bar(pg_conn, 'X', '2026-12-03', 50)
    res = fill_gaps(pg_conn, days=30)
    assert (res['filled'], res['ambiguous']) == (0, 1)
    assert '2026-12-02' not in _stored(pg_conn, 'X')


# ── fill_renamed_history (AF-20261222-05): a renamed stock kept 3 to 42 bars while its years stayed under the old symbol

def _rename_db(new_isin='INE1'):
    conn = pg_memory_conn()
    conn.execute("CREATE TABLE nse_stocks (symbol TEXT PRIMARY KEY, isin TEXT, status TEXT)")
    conn.execute("CREATE TABLE nse_universe_history (date DATE, symbol TEXT, series TEXT, close REAL)")
    conn.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE, open REAL, high REAL, low REAL, close REAL, volume BIGINT, "
                 "is_suspect BIGINT, adjustment_basis TEXT, suspect_reason TEXT, PRIMARY KEY (symbol, date))")
    conn.execute("CREATE TABLE ohlcv_adjustment_factors (symbol TEXT, ex_date DATE, factor REAL, source TEXT, PRIMARY KEY (symbol, ex_date))")
    conn.execute("INSERT INTO nse_stocks VALUES ('OLD','INE1','INACTIVE'), ('NEW',?,'ACTIVE')", (new_isin,))
    for d, sym, px in (('2026-12-14', 'OLD', 100), ('2026-12-15', 'OLD', 102), ('2026-12-16', 'OLD', 104), ('2026-12-17', 'NEW', 105)):
        conn.execute("INSERT INTO nse_universe_history VALUES (?,?,'EQ',?)", (d, sym, px))
        _old_bar(conn, sym, d, px)
    _old_bar(conn, 'OLD', '2026-12-17', 104)                      # the vendor keeps quoting the dead symbol
    conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('OLD','2024-01-10',0.5,'mc_corporate_action')")
    return conn


def _old_bar(conn, sym, d, px, suspect=0):
    conn.execute("INSERT INTO stock_ohlcv VALUES (?,?,?,?,?,?,10,?,'split_only',NULL)", (sym, d, px, px, px, px, suspect))


def _closes(conn, sym='NEW'):
    return [(str(r[0]), r[1]) for r in conn.execute("SELECT date, close FROM stock_ohlcv WHERE symbol=? ORDER BY date", (sym,)).fetchall()]


def test_a_renamed_stock_gets_its_earlier_bars_and_split_records():
    conn = _rename_db()
    _old_bar(conn, 'NEW', '2026-12-15', 101.9)                    # already held: never overwritten
    conn.execute("UPDATE stock_ohlcv SET is_suspect=1 WHERE symbol='OLD' AND date='2026-12-14'")
    assert rec.fill_renamed_history(conn) == {'filled': 1, 'symbols': ['NEW'], 'skipped': []}
    assert [(d, round(px, 1)) for d, px in _closes(conn)] == [('2026-12-15', 101.9), ('2026-12-16', 104.0), ('2026-12-17', 105.0)]
    assert conn.execute("SELECT factor, source FROM ohlcv_adjustment_factors WHERE symbol='NEW'").fetchall()[0][1] == 'copied_from_OLD_rename'
    assert len(_closes(conn, 'OLD')) == 4
    assert rec.fill_renamed_history(conn)['filled'] == 0      # idempotent


def test_a_rename_with_another_isin_is_not_joined():
    conn = _rename_db(new_isin='INE2')
    assert rec.fill_renamed_history(conn) == {'filled': 0, 'symbols': [], 'skipped': []}


def test_histories_on_different_price_scales_are_reported_not_joined():
    """EVONILE's own bars are on another basis from NOVARTIND's by 1.78 times."""
    conn = _rename_db()
    conn.execute("UPDATE stock_ohlcv SET close = close * 0.84 WHERE symbol='NEW'")
    assert rec.fill_renamed_history(conn) == {'filled': 0, 'symbols': [], 'skipped': ['NEW']}
    assert len(_closes(conn)) == 1
