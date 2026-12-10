"""Regression tests for the 2026-07-31 bias-audit fixes.

Each test pins the exact defect that was found in the live database, so a regression
resurfaces as a failure rather than as silently-wrong training data.
"""
import datetime
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from pg_test_support import pg_memory_conn  # noqa: E402

import data_integrity_repair as dir_mod
import densify_feature_matrix as densify


# ── insider_trades date normalisation ────────────────────────────────────────
# Live DB had 44,981 of 44,985 rows as "22 May, 2026" in a TEXT column, so every
# `date >= ...` filter was a lexicographic string compare.

class TestParseLooseDate:
    @pytest.mark.parametrize("raw,expected", [
        ("22 May, 2026", datetime.date(2026, 5, 22)),
        ("22 May 2026", datetime.date(2026, 5, 22)),
        ("1 Jan, 2015", datetime.date(2015, 1, 1)),
        ("31 Dec, 2024", datetime.date(2024, 12, 31)),
        ("2026-05-22", datetime.date(2026, 5, 22)),
        ("2026-05-22T10:30:00", datetime.date(2026, 5, 22)),
        ("22 September, 2026", datetime.date(2026, 9, 22)),
    ])
    def test_parses_known_shapes(self, raw, expected):
        assert dir_mod.parse_loose_date(raw) == expected

    @pytest.mark.parametrize("raw", ["", None, "not a date", "32 May, 2026", "22 Xyz, 2026"])
    def test_returns_none_rather_than_guessing(self, raw):
        assert dir_mod.parse_loose_date(raw) is None

    def test_iso_output_sorts_chronologically(self):
        """The whole point: ISO strings must sort as dates under a string compare."""
        raws = ["9 Feb, 2026", "22 May, 2026", "1 Jan, 2026", "31 Dec, 2025"]
        iso = sorted(dir_mod.parse_loose_date(r).isoformat() for r in raws)
        assert iso == sorted(iso)
        assert iso[0] == "2025-12-31" and iso[-1] == "2026-05-22"
        # and the pre-fix format does NOT sort correctly, which is why this mattered
        assert sorted(raws) != [
            "31 Dec, 2025", "1 Jan, 2026", "9 Feb, 2026", "22 May, 2026"]


# ── signal_outcomes label split ──────────────────────────────────────────────
# h3/7/14/30 used a fixed +/-2% terminal barrier; h1/5/15 used path-based MFE/stop
# labels whose NEUTRAL band overlapped their own WIN/LOSS regions.

class TestLabelDefinitions:
    def test_horizon_families_are_disjoint(self):
        assert not set(dir_mod.TERMINAL_HORIZONS) & set(dir_mod.PATH_HORIZONS)

    def test_every_observed_horizon_is_classified(self):
        observed = {1, 3, 5, 7, 14, 15, 30}
        known = set(dir_mod.TERMINAL_HORIZONS) | set(dir_mod.PATH_HORIZONS)
        assert observed <= known, f"unclassified horizons: {observed - known}"

    def test_implausible_return_threshold_catches_the_live_outlier(self):
        # live max was +27,399.70%
        assert abs(27399.70) > dir_mod.MAX_PLAUSIBLE_RETURN_PCT
        assert abs(45.0) <= dir_mod.MAX_PLAUSIBLE_RETURN_PCT


# ── signal_outcomes signal_source backfill (2026-08) ─────────────────────────
# The real root cause behind the label split above: outcome_resolver.py and
# confluence_outcome_tracker.py were colliding on the same (symbol, signal_date,
# horizon_days) key with no way to tell which wrote a given row. Inferred from
# label_definition, since the mechanism traced live showed each horizon bucket was
# claimed by exactly one writer for its entire history.

class _SkipAddColumnIfExists:
    """repair_labels() issues `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`, which is valid
    Postgres syntax (its real, production target) but not real SQLite -- sql_translate.py
    doesn't translate this pattern, so it's never been runnable against a plain sqlite3
    connection. This fixture already creates those columns via CREATE TABLE, so the two
    ALTER statements are no-ops here; skip exactly those two rather than mocking the whole
    connection, so every other statement still hits the real in-memory DB."""

    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql, params=()):
        if 'ADD COLUMN IF NOT EXISTS' in sql:
            return self._conn  # inert stand-in; return value is unused by repair_labels
        return self._conn.execute(sql, params)

    def __getattr__(self, name):
        return getattr(self._conn, name)


class TestSignalSourceBackfill:
    def _make_db(self):
        import sqlite3
        conn = pg_memory_conn()
        conn.row_factory = sqlite3.Row
        conn.executescript("""
            CREATE TABLE signal_outcomes (
                symbol TEXT, signal_date TEXT, horizon_days INTEGER,
                entry_price REAL, return_pct REAL, outcome TEXT,
                label_definition TEXT, is_suspect INTEGER DEFAULT 0,
                signal_source TEXT NOT NULL DEFAULT 'unknown',
                PRIMARY KEY (symbol, signal_date, horizon_days, signal_source)
            );
        """)
        return _SkipAddColumnIfExists(conn)

    def test_path_barrier_rows_backfilled_to_technical(self):
        conn = self._make_db()
        conn.execute(
            "INSERT INTO signal_outcomes (symbol, signal_date, horizon_days, entry_price, "
            "return_pct, outcome, label_definition) VALUES ('AAA','2026-01-01',1,100,5,'WIN','path_barrier')"
        )
        conn.commit()
        dir_mod.repair_labels(conn, dry=False)
        row = conn.execute("SELECT signal_source FROM signal_outcomes WHERE symbol='AAA'").fetchone()
        assert row['signal_source'] == 'technical'

    def test_terminal_pct2_rows_backfilled_to_confluence(self):
        conn = self._make_db()
        conn.execute(
            "INSERT INTO signal_outcomes (symbol, signal_date, horizon_days, entry_price, "
            "return_pct, outcome, label_definition) VALUES ('BBB','2026-01-01',7,100,3,'WIN','terminal_pct2')"
        )
        conn.commit()
        dir_mod.repair_labels(conn, dry=False)
        row = conn.execute("SELECT signal_source FROM signal_outcomes WHERE symbol='BBB'").fetchone()
        assert row['signal_source'] == 'confluence'

    def test_already_attributed_rows_are_left_untouched(self):
        """A row the fixed writers already stamped correctly must not be reclassified by the
        backfill's label_definition heuristic -- only pre-fix 'unknown' rows are inferred."""
        conn = self._make_db()
        conn.execute(
            "INSERT INTO signal_outcomes (symbol, signal_date, horizon_days, entry_price, "
            "return_pct, outcome, label_definition, signal_source) "
            "VALUES ('CCC','2026-01-01',7,100,3,'WIN','path_barrier','confluence')"
        )
        conn.commit()
        dir_mod.repair_labels(conn, dry=False)
        row = conn.execute("SELECT signal_source FROM signal_outcomes WHERE symbol='CCC'").fetchone()
        assert row['signal_source'] == 'confluence', "must not overwrite an already-attributed row"

    def test_unclassifiable_horizon_stays_unknown(self):
        """horizon=99 is in neither TERMINAL_HORIZONS nor PATH_HORIZONS -- label_definition
        backfills to 'unknown', and signal_source correctly has no inference to make."""
        conn = self._make_db()
        conn.execute(
            "INSERT INTO signal_outcomes (symbol, signal_date, horizon_days, entry_price, "
            "return_pct, outcome) VALUES ('DDD','2026-01-01',99,100,5,'WIN')"
        )
        conn.commit()
        dir_mod.repair_labels(conn, dry=False)
        row = conn.execute("SELECT signal_source, label_definition FROM signal_outcomes WHERE symbol='DDD'").fetchone()
        assert row['label_definition'] == 'unknown'
        assert row['signal_source'] == 'unknown'

    def test_dry_run_writes_nothing(self):
        conn = self._make_db()
        conn.execute(
            "INSERT INTO signal_outcomes (symbol, signal_date, horizon_days, entry_price, "
            "return_pct, outcome, label_definition) VALUES ('EEE','2026-01-01',1,100,5,'WIN','path_barrier')"
        )
        conn.commit()
        dir_mod.repair_labels(conn, dry=True)
        row = conn.execute("SELECT signal_source FROM signal_outcomes WHERE symbol='EEE'").fetchone()
        assert row['signal_source'] == 'unknown', "dry run must not backfill anything"


class TestBadBarThreshold:
    def test_reliance_2022_06_16_would_be_flagged(self):
        """close=1280 against a prior bar near 1.0 -> +127,900%."""
        assert abs(1280.0 / 1.0 - 1.0) > dir_mod.MAX_PLAUSIBLE_1D_MOVE

    def test_normal_move_is_not_flagged(self):
        assert abs(102.0 / 100.0 - 1.0) <= dir_mod.MAX_PLAUSIBLE_1D_MOVE

    def test_threshold_clears_the_nse_circuit_band(self):
        """Must sit above the 20% band or every legitimate circuit hit gets quarantined."""
        assert dir_mod.MAX_PLAUSIBLE_1D_MOVE > 0.20


# ── feature-matrix densification ─────────────────────────────────────────────

class TestDensifyGuards:
    def test_model_outputs_are_never_forward_filled(self):
        """Carrying a stale prediction forward would fabricate a call never made."""
        for c in ('win_probability', 'calibrated_win_probability', 'breakout_probability'):
            assert c in densify.NEVER_FILL

    def test_price_columns_are_never_forward_filled(self):
        for c in ('close', 'open', 'high', 'low', 'volume', 'change_pct'):
            assert c in densify.NEVER_FILL

    def test_own_bookkeeping_column_excluded(self):
        assert 'enrichment_ffill_age_days' in densify.NEVER_FILL

    def test_fill_age_is_capped(self):
        assert 0 < densify.MAX_FILL_AGE_DAYS <= 365


class TestForwardFillSemantics:
    """The fill must be strictly forward in time -- a backward fill would be look-ahead."""

    def _frame(self):
        return pd.DataFrame({
            'symbol': ['A'] * 5 + ['B'] * 5,
            'date': ['2026-07-01', '2026-07-02', '2026-07-03', '2026-07-04', '2026-07-05'] * 2,
            'roce': [None, 12.0, None, None, None,
                     None, None, 8.0, None, None],
        }).sort_values(['symbol', 'date'])

    def test_carries_value_forward_only(self):
        df = self._frame()
        out = df.groupby('symbol', group_keys=False)[['roce']].ffill(
            limit=densify.MAX_FILL_AGE_DAYS)
        a = out[df.symbol == 'A']['roce'].tolist()
        # first row stays NULL (nothing earlier to carry), rest carry 12.0
        assert a[0] is None or pd.isna(a[0])
        assert a[1:] == [12.0, 12.0, 12.0, 12.0]

    def test_does_not_leak_across_symbols(self):
        df = self._frame()
        out = df.groupby('symbol', group_keys=False)[['roce']].ffill(
            limit=densify.MAX_FILL_AGE_DAYS)
        b = out[df.symbol == 'B']['roce'].tolist()
        # B's first two rows must NOT pick up A's 12.0
        assert all(pd.isna(v) for v in b[:2])
        assert b[2:] == [8.0, 8.0, 8.0]

    def test_never_backfills(self):
        df = self._frame()
        out = df.groupby('symbol', group_keys=False)[['roce']].ffill(
            limit=densify.MAX_FILL_AGE_DAYS)
        # A row dated before the first real observation must stay NULL, or the feature
        # would encode a value that did not exist yet.
        assert pd.isna(out[df.symbol == 'B']['roce'].iloc[0])

    def test_fill_stops_after_age_limit(self):
        df = pd.DataFrame({
            'symbol': ['A'] * 6,
            'date': [f'2026-07-0{i}' for i in range(1, 7)],
            'roce': [5.0, None, None, None, None, None],
        })
        out = df.groupby('symbol', group_keys=False)[['roce']].ffill(limit=2)
        vals = out['roce'].tolist()
        assert vals[:3] == [5.0, 5.0, 5.0]
        assert all(pd.isna(v) for v in vals[3:]), "fill must not run past its age cap"


# ── fabricated closed-session bars (AF-20260911-15) ──────────────────────────
# Live DB held 4 dates -- 2026-01-15, 2026-05-01, 2026-05-28, 2026-06-26 -- where EVERY symbol
# carried open==high==low==close with volume 0 (7,515 bars, essentially none flagged
# is_suspect). They are market holidays on which a live-quote refresh persisted each stock's
# last close as a whole session. Unflagged they entered every forward-return panel as a real
# 0% day, and they permanently hid the holiday from market_holidays, which is derived from
# weekdays ABSENT from stock_ohlcv.

class TestFindClosedSessions:
    def _conn(self):
        conn = pg_memory_conn()
        conn.execute("""
            CREATE TABLE stock_ohlcv (
                symbol TEXT NOT NULL, date DATE NOT NULL,
                open DOUBLE PRECISION, high DOUBLE PRECISION,
                low DOUBLE PRECISION, close DOUBLE PRECISION,
                volume BIGINT, is_suspect SMALLINT DEFAULT 0, suspect_reason TEXT,
                PRIMARY KEY (symbol, date)
            )
        """)
        conn.commit()
        return conn

    @staticmethod
    def _insert(conn, date, n, *, flat, volume):
        for i in range(n):
            px = 100.0 + i
            hi, lo, cl = (px, px, px) if flat else (px * 1.02, px * 0.98, px * 1.01)
            conn.execute(
                "INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) "
                "VALUES (?,?,?,?,?,?,?)", (f"S{i}", date, px, hi, lo, cl, volume))
        conn.commit()

    def test_detects_a_universe_wide_flat_zero_volume_day(self):
        conn = self._conn()
        self._insert(conn, '2026-05-01', 120, flat=True, volume=0)
        found = dict(dir_mod._find_closed_sessions(conn))
        assert '2026-05-01' in found
        assert found['2026-05-01'] == 120

    def test_does_not_flag_a_real_session_holding_some_illiquid_flat_bars(self):
        """Negative control. A genuinely illiquid scrip prints a flat zero-volume bar on a real
        trading day; flagging per-row would delete real data, so only a universe-wide collapse
        counts. 10 of 110 flat here -- far under the 95% floor."""
        conn = self._conn()
        self._insert(conn, '2026-05-04', 100, flat=False, volume=50_000)
        for i in range(10):
            conn.execute(
                "INSERT INTO stock_ohlcv (symbol, date, open, high, low, close, volume) "
                "VALUES (?,?,?,?,?,?,?)", (f"ILQ{i}", '2026-05-04', 9.0, 9.0, 9.0, 9.0, 0))
        conn.commit()
        assert dir_mod._find_closed_sessions(conn) == []
    def test_flat_bars_with_real_volume_are_a_real_session(self):
        conn = self._conn()
        self._insert(conn, '2026-05-05', 120, flat=True, volume=25_000)
        assert dir_mod._find_closed_sessions(conn) == []

    def test_moving_prices_with_zero_volume_are_a_real_session(self):
        conn = self._conn()
        self._insert(conn, '2026-05-06', 120, flat=False, volume=0)
        assert dir_mod._find_closed_sessions(conn) == []

    def test_ignores_days_too_small_to_be_a_universe(self):
        """A handful of rows is a partial fetch, not evidence the exchange was shut."""
        conn = self._conn()
        self._insert(conn, '2026-05-07', 20, flat=True, volume=0)
        assert dir_mod._find_closed_sessions(conn) == []


# ── copied-session bars (AF-20261117-18) ─────────────────────────────────────
# Saturday 2026-07-11 held 2,121 bars, 2,114 of them byte-identical to the symbol's Friday bar
# (OHLC and volume): a refresh on a shut exchange persisted the last session's quote under the new
# date. _find_closed_sessions only knew the flat zero-volume shape, so it never saw this one. Every
# real special session (2023-11-12 Muhurat, 2024-01-20, 2024-03-02, 2024-05-18, 2025-02-01,
# 2026-02-01 budget) has 0 copied bars.

class TestCopiedSessions:
    N = 60

    def _conn(self):
        conn = pg_memory_conn()
        conn.execute("""
            CREATE TABLE stock_ohlcv (
                symbol TEXT NOT NULL, date DATE NOT NULL,
                open DOUBLE PRECISION, high DOUBLE PRECISION,
                low DOUBLE PRECISION, close DOUBLE PRECISION,
                volume BIGINT, is_suspect SMALLINT DEFAULT 0, suspect_reason TEXT,
                PRIMARY KEY (symbol, date))""")
        conn.execute("CREATE TABLE feature_store (symbol TEXT, date DATE, rsi DOUBLE PRECISION, PRIMARY KEY (symbol, date))")
        conn.execute("CREATE TABLE technical_signals (symbol TEXT, date DATE, cmp DOUBLE PRECISION, PRIMARY KEY (symbol, date))")
        conn.commit()
        return conn

    def _seed(self, conn, copies):
        for i in range(self.N):
            px = 100.0 + i
            bar = (px, px * 1.02, px * 0.98, px * 1.01, 5_000 + i)
            conn.execute("INSERT INTO stock_ohlcv (symbol,date,open,high,low,close,volume) VALUES (?,?,?,?,?,?,?)",
                         (f"S{i}", '2026-07-10', *bar))
            nxt = bar if i < copies else (px * 1.01, px * 1.03, px * 0.99, px * 1.02, 7_000 + i)
            conn.execute("INSERT INTO stock_ohlcv (symbol,date,open,high,low,close,volume) VALUES (?,?,?,?,?,?,?)",
                         (f"S{i}", '2026-07-11', *nxt))
            for d in ('2026-07-10', '2026-07-11'):
                conn.execute("INSERT INTO feature_store (symbol,date,rsi) VALUES (?,?,50)", (f"S{i}", d))
                conn.execute("INSERT INTO technical_signals (symbol,date,cmp) VALUES (?,?,100)", (f"S{i}", d))
        conn.commit()

    def test_detects_a_universe_wide_copy_of_the_previous_session(self):
        conn = self._conn()
        self._seed(conn, copies=self.N)
        assert dir_mod._find_copied_sessions(conn) == [('2026-07-11', self.N)]

    def test_real_session_with_some_unchanged_bars_is_not_a_copy(self):
        conn = self._conn()
        self._seed(conn, copies=10)
        assert dir_mod._find_copied_sessions(conn) == []

    def test_repair_flags_the_copy_and_purges_its_derived_rows(self, tmp_path):
        conn = self._conn()
        self._seed(conn, copies=self.N)
        dir_mod.repair_closed_sessions(conn, False, backup_dir=str(tmp_path))
        flagged = conn.execute(
            "SELECT count(*) FROM stock_ohlcv WHERE date='2026-07-11' AND is_suspect=1 AND suspect_reason=?",
            (dir_mod.COPIED_SESSION_REASON,)).fetchone()[0]
        assert flagged == self.N
        assert conn.execute("SELECT count(*) FROM stock_ohlcv WHERE date='2026-07-10' AND COALESCE(is_suspect,0)=1").fetchone()[0] == 0
        for t in ('feature_store', 'technical_signals'):
            assert conn.execute(f"SELECT count(*) FROM {t} WHERE date='2026-07-11'").fetchone()[0] == 0
            assert conn.execute(f"SELECT count(*) FROM {t} WHERE date='2026-07-10'").fetchone()[0] == self.N
            backup = tmp_path / f"{t}.csv"
            assert backup.exists() and len(backup.read_text().strip().splitlines()) == self.N + 1

    def test_dry_run_writes_nothing(self, tmp_path):
        conn = self._conn()
        self._seed(conn, copies=self.N)
        dir_mod.repair_closed_sessions(conn, True, backup_dir=str(tmp_path))
        assert conn.execute("SELECT count(*) FROM stock_ohlcv WHERE COALESCE(is_suspect,0)=1").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM feature_store").fetchone()[0] == 2 * self.N
        assert not list(tmp_path.iterdir())


class TestUnlistedJunkSymbols:
    def test_flags_only_the_evidenced_symbols(self):
        conn = pg_memory_conn()
        conn.execute("""CREATE TABLE stock_ohlcv (symbol TEXT NOT NULL, date DATE NOT NULL,
            open DOUBLE PRECISION, high DOUBLE PRECISION, low DOUBLE PRECISION, close DOUBLE PRECISION,
            volume BIGINT, is_suspect SMALLINT DEFAULT 0, suspect_reason TEXT, PRIMARY KEY (symbol, date))""")
        for s in ('M', 'GVT', 'ZZTEST', 'RELIANCE', 'NIFTYIT'):
            conn.execute("INSERT INTO stock_ohlcv (symbol,date,open,high,low,close,volume) VALUES (?,'2026-09-01',1,1,1,1,1)", (s,))
        conn.commit()
        dir_mod.repair_unlisted_symbols(conn, False)
        flagged = {r[0] for r in conn.execute("SELECT symbol FROM stock_ohlcv WHERE is_suspect=1").fetchall()}
        assert flagged == {'M', 'GVT', 'ZZTEST'}


class TestPositiveStopOutcomes:
    """AF-20261117-19: 4,099 unified_signal_outcomes rows were stored as STOP_LOSS with a positive
    net return (scale-out then stop); every reader counts STOP_LOSS as a decisive loss."""

    @pytest.mark.parametrize("deadlock", [False, True])
    def test_regrades_only_profitable_stops_and_keeps_a_backup(self, monkeypatch, tmp_path, deadlock):
        import outcome_resolver
        monkeypatch.setattr(outcome_resolver, 'get_volatility_threshold', lambda *a: 0.5)
        conn = pg_memory_conn()
        conn.execute("""CREATE TABLE unified_signal_outcomes (id SERIAL PRIMARY KEY, symbol TEXT,
            signal_date DATE, horizon_days INTEGER, return_pct DOUBLE PRECISION, outcome TEXT, exit_reason TEXT)""")
        for sym, ret, out, why in (('A', 0.7, 'STOP_LOSS', 'TRAILING_STOP'), ('B', 0.2, 'STOP_LOSS', None),
                                   ('C', -3.0, 'STOP_LOSS', 'STOP_LOSS'), ('D', 2.0, 'WIN', 'TARGET')):
            conn.execute("INSERT INTO unified_signal_outcomes (symbol, signal_date, horizon_days, return_pct, outcome, exit_reason) "
                         "VALUES (?, '2026-10-01', 5, ?, ?, ?)", (sym, ret, out, why))
        conn.commit()
        class Deadlock(Exception):
            pgcode = "40P01"

        class DeadlockingConnection:
            deadlocked = False

            def __getattr__(self, name):
                return getattr(conn, name)

            def execute(self, sql, params=()):
                if sql.startswith("UPDATE unified_signal_outcomes SET outcome") and not self.deadlocked:
                    self.deadlocked = True
                    conn.rollback()
                    raise Deadlock("first batch lost its transaction")
                return conn.execute(sql, params)

        write_conn = DeadlockingConnection() if deadlock else conn
        monkeypatch.setattr("hypertable_safe_write.time.sleep", lambda _: None)
        dir_mod.repair_positive_stop_outcomes(write_conn, False, backup_dir=str(tmp_path))
        if deadlock:
            assert write_conn.deadlocked
        got = {r[0]: (r[1], r[2]) for r in conn.execute(
            "SELECT symbol, outcome, exit_reason FROM unified_signal_outcomes").fetchall()}
        assert got == {'A': ('WIN', 'TRAILING_STOP'), 'B': ('NEUTRAL', 'STOP_LOSS'),
                       'C': ('STOP_LOSS', 'STOP_LOSS'), 'D': ('WIN', 'TARGET')}
        assert len((tmp_path / 'unified_signal_outcomes.csv').read_text().strip().splitlines()) == 3

    def test_dry_run_writes_nothing(self, monkeypatch, tmp_path):
        import outcome_resolver
        monkeypatch.setattr(outcome_resolver, 'get_volatility_threshold', lambda *a: 0.5)
        conn = pg_memory_conn()
        conn.execute("""CREATE TABLE unified_signal_outcomes (id SERIAL PRIMARY KEY, symbol TEXT,
            signal_date DATE, horizon_days INTEGER, return_pct DOUBLE PRECISION, outcome TEXT, exit_reason TEXT)""")
        conn.execute("INSERT INTO unified_signal_outcomes (symbol, signal_date, horizon_days, return_pct, outcome) "
                     "VALUES ('A', '2026-10-01', 5, 0.7, 'STOP_LOSS')")
        conn.commit()
        dir_mod.repair_positive_stop_outcomes(conn, True, backup_dir=str(tmp_path))
        assert conn.execute("SELECT outcome FROM unified_signal_outcomes").fetchone()[0] == 'STOP_LOSS'
        assert not list(tmp_path.iterdir())


class TestNonSessionOutcomes:
    """AF-20261117-20: outcomes, excursions and feature rows dated on days with no clean bar."""

    def test_deletes_rows_on_non_session_dates_only_and_backs_them_up(self, tmp_path):
        conn = pg_memory_conn()
        conn.execute("""CREATE TABLE stock_ohlcv (symbol TEXT, date DATE, close DOUBLE PRECISION,
            is_suspect SMALLINT DEFAULT 0, PRIMARY KEY (symbol, date))""")
        conn.execute("CREATE TABLE signal_outcomes (symbol TEXT, signal_date DATE, horizon_days INT, signal_source TEXT)")
        conn.execute("CREATE TABLE signal_excursions (symbol TEXT, signal_date DATE, horizon_days INT)")
        conn.execute("CREATE TABLE technical_signals (symbol TEXT, date DATE, cmp DOUBLE PRECISION)")
        conn.execute("CREATE TABLE feature_store (symbol TEXT, date DATE, timeframe TEXT)")
        # Fri 2026-07-10 and Mon 07-13 trade; Sat 07-11 has only a flagged (fabricated) bar; 07-14 is the latest session
        for d, sus in (('2026-07-10', 0), ('2026-07-11', 1), ('2026-07-13', 0), ('2026-07-14', 0)):
            conn.execute("INSERT INTO stock_ohlcv VALUES ('A', ?, 1, ?)", (d, sus))
        for d in ('2026-07-10', '2026-07-11', '2026-07-12', '2026-07-14'):
            conn.execute("INSERT INTO signal_outcomes VALUES ('A', ?, 1, 'confluence'), ('A', ?, 5, 'technical')", (d, d))
            conn.execute("INSERT INTO signal_excursions VALUES ('A', ?, 5)", (d,))
            conn.execute("INSERT INTO technical_signals VALUES ('A', ?, 1)", (d,))
            conn.execute("INSERT INTO feature_store VALUES ('A', ?, 'D')", (d,))
        conn.commit()

        dir_mod.repair_non_session_outcomes(conn, True, backup_dir=str(tmp_path))
        assert conn.execute("SELECT count(*) FROM signal_outcomes").fetchone()[0] == 8
        assert not list(tmp_path.iterdir())

        dir_mod.repair_non_session_outcomes(conn, False, backup_dir=str(tmp_path))
        for table, col in dir_mod.NON_SESSION_TABLES:
            left = {str(r[0]) for r in conn.execute(f"SELECT DISTINCT {col} FROM {table}").fetchall()}
            assert left == {'2026-07-10', '2026-07-14'}, table
        assert len((tmp_path / 'signal_outcomes.csv').read_text().strip().splitlines()) == 5


class TestNewsSymbolLinkMirrorsCurrentTags:
    """news_symbol_link is rebuilt nightly from news_sentiment_items. It used to insert with
    ON CONFLICT DO NOTHING only, so a tag removed by a re-tagging cleanup (AF-20261130-04:
    Union Bank news credited to Bank of India) stayed linked forever: 4,076 stale links on
    2026-12-02, read by event_triggers, ml_ensemble and earnings_preview."""

    def _make_db(self, items):
        conn = pg_memory_conn()
        conn.executescript("""
            CREATE TABLE nse_stocks (symbol TEXT PRIMARY KEY);
            INSERT INTO nse_stocks VALUES ('UNIONBANK'), ('BANKINDIA'), ('LODHA');
            CREATE TABLE news_sentiment_items (id TEXT PRIMARY KEY, symbols_json TEXT,
                published_at TIMESTAMPTZ, fetched_at TIMESTAMPTZ, sentiment_score REAL);
            CREATE TABLE news_symbol_link (news_id TEXT NOT NULL, symbol TEXT NOT NULL,
                published_at TIMESTAMPTZ, sentiment_score REAL, PRIMARY KEY (news_id, symbol));
            INSERT INTO news_symbol_link VALUES ('n1', 'BANKINDIA', '2026-11-30T10:00:00Z', 0.5),
                                                ('n1', 'UNIONBANK', '2026-11-30T10:00:00Z', 0.5);
        """)
        for nid, sj in items:
            conn.execute("INSERT INTO news_sentiment_items VALUES (?, ?, '2026-11-30T10:00:00Z', NULL, 0.5)",
                         (nid, sj))
        conn.commit()
        return conn

    def _links(self, conn):
        return sorted(tuple(r) for r in conn.execute(
            "SELECT news_id, symbol FROM news_symbol_link").fetchall())

    def test_removed_tag_is_unlinked_and_current_tags_kept(self):
        conn = self._make_db([('n1', '["UNIONBANK"]'), ('n2', '["LODHA"]')])
        dir_mod.repair_news_link(conn, dry=False)
        assert self._links(conn) == [('n1', 'UNIONBANK'), ('n2', 'LODHA')]

    def test_empty_source_read_does_not_wipe_the_index(self):
        conn = self._make_db([])
        dir_mod.repair_news_link(conn, dry=False)
        assert self._links(conn) == [('n1', 'BANKINDIA'), ('n1', 'UNIONBANK')]

    def test_dry_run_deletes_nothing(self):
        conn = self._make_db([('n1', '["UNIONBANK"]')])
        dir_mod.repair_news_link(conn, dry=True)
        assert ('n1', 'BANKINDIA') in self._links(conn)

    def test_only_missing_links_are_sent(self, monkeypatch):
        # AF-20261210-13: the nightly rebuild re-sent all ~251k links one round trip each, so the step
        # grew to ~230 s and hit its 300 s budget on 2026-12-10. A link already indexed is not sent again.
        conn = self._make_db([('n1', '["UNIONBANK"]'), ('n2', '["LODHA"]')])
        sent = []

        class _Recording:
            def __init__(self, inner):
                self._inner = inner

            def __getattr__(self, name):
                return getattr(self._inner, name)

            def execute(self, sql, params=()):
                if sql.lstrip().upper().startswith('INSERT INTO NEWS_SYMBOL_LINK'):
                    sent.append((params[0], params[1]))
                return self._inner.execute(sql, params)

        import db_compat
        real_batched = db_compat.executemany_batched

        def _batched(c, sql, rows, page_size=1000):
            rows = list(rows)
            if 'INSERT INTO NEWS_SYMBOL_LINK' in sql.upper():
                sent.extend((r[0], r[1]) for r in rows)
            return real_batched(c, sql, rows, page_size)

        monkeypatch.setattr(db_compat, 'executemany_batched', _batched)
        dir_mod.repair_news_link(_Recording(conn), dry=False)
        assert sent == [('n2', 'LODHA')]
        assert self._links(conn) == [('n1', 'UNIONBANK'), ('n2', 'LODHA')]
