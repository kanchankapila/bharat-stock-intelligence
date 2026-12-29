import sys, os, sqlite3
import pandas as pd
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from pg_test_support import pg_memory_conn  # noqa: E402

from ohlcv_quality import (  # noqa: E402
    parse_split_actions,
    parse_dividend_actions,
    is_bad_print,
    flag_bad_prints,
    ingest_corporate_actions,
    load_recently_checked,
    mark_checked,
    CORPORATE_ACTIONS_STALENESS_DAYS,
)


# ── corporate-action parsing (allowlist source) ─────────────────────────────────

def test_parse_split_actions():
    s = pd.Series({pd.Timestamp('2024-06-01'): 5.0})
    assert parse_split_actions(s) == [('2024-06-01', 5.0)]


def test_parse_split_actions_skips_zero_nan():
    s = pd.Series({pd.Timestamp('2024-06-01'): 0.0, pd.Timestamp('2024-07-01'): float('nan')})
    assert parse_split_actions(s) == []


def test_parse_dividend_actions():
    s = pd.Series({pd.Timestamp('2024-03-15'): 9.0})
    assert parse_dividend_actions(s) == [('2024-03-15', 9.0)]


# ── bad-print detection (spike = deviates from BOTH neighbours) ──────────────────

def test_single_bar_spike_up_is_bad():
    # 34 -> 907 -> 34 : a one-bar error, not a real move
    assert is_bad_print(prev_close=34, cur_close=907, next_close=34) is True


def test_single_bar_spike_down_is_bad():
    assert is_bad_print(prev_close=34, cur_close=3.43, next_close=34) is True


def test_genuine_level_shift_is_not_a_spike():
    # a real step up that persists (deviates from prev but NOT from next) — keep it
    assert is_bad_print(prev_close=100, cur_close=200, next_close=200) is False


def test_normal_bar_is_not_bad():
    assert is_bad_print(prev_close=100, cur_close=103, next_close=105) is False


def test_known_corporate_action_suppresses_flag():
    # even a spike-shaped move is left alone if a corporate action explains it
    assert is_bad_print(prev_close=34, cur_close=907, next_close=34, near_known_action=True) is False


def test_boundary_bar_without_a_neighbour_is_not_flagged():
    assert is_bad_print(prev_close=None, cur_close=907, next_close=34) is False
    assert is_bad_print(prev_close=34, cur_close=907, next_close=None) is False


# ── integration: flag suspect bars in stock_ohlcv ───────────────────────────────

def make_db():
    conn = pg_memory_conn()
    conn.executescript("""
        CREATE TABLE stock_ohlcv (
            symbol TEXT, date TEXT, open REAL, high REAL, low REAL, close REAL, volume INTEGER,
            is_suspect INTEGER DEFAULT 0, suspect_reason TEXT, PRIMARY KEY (symbol, date)
        );
        CREATE TABLE corporate_actions (
            symbol TEXT, ex_date TEXT, action_type TEXT, ratio REAL, amount REAL,
            PRIMARY KEY (symbol, ex_date, action_type)
        );
    """)
    return conn


def _bars(conn, symbol, closes, start='2024-01-01'):
    d = pd.Timestamp(start)
    for i, c in enumerate(closes):
        day = (d + pd.Timedelta(days=i)).date().isoformat()
        conn.execute("INSERT INTO stock_ohlcv (symbol,date,open,high,low,close,volume) VALUES (?,?,?,?,?,?,100)",
                     (symbol, day, c, c, c, c))


def test_flag_bad_prints_marks_spikes_only():
    conn = make_db()
    _bars(conn, 'SPIKE', [100, 100, 700, 100, 100])   # the 700 bar is a one-day error
    _bars(conn, 'CLEAN', [100, 101, 102, 103, 104])    # no spikes
    conn.commit()

    flag_bad_prints(conn)

    suspect = conn.execute("SELECT symbol, close FROM stock_ohlcv WHERE is_suspect=1").fetchall()
    assert suspect == [('SPIKE', 700.0)]


# ── AF-20260912-19: the reset must not clear another flagger's flags ─────────────

def test_reset_preserves_closed_session_flags_from_data_integrity_repair():
    # data_integrity_repair.py --closed-sessions (AF-20260911-15) flags fabricated
    # market-holiday sessions with suspect_reason = CLOSED_SESSION_REASON. flag_bad_prints
    # resets is_suspect at the top of every run; live on 2026-09-12 the unscoped reset wiped
    # 2,322 of those flags and data-quality-daily failed that night. None of this module's
    # detectors can re-derive a closed session (a flat bar deviates from neither neighbour),
    # so the reset must leave another flagger's rows alone.
    from ohlcv_quality import CLOSED_SESSION_REASON

    conn = make_db()
    conn.execute(
        "INSERT INTO stock_ohlcv (symbol,date,open,high,low,close,volume,is_suspect,suspect_reason) "
        "VALUES ('HOLIDAY','2026-06-26',100,100,100,100,0,1,?)", (CLOSED_SESSION_REASON,))
    # Our own flag (suspect_reason NULL): must be reset, then re-derived if it is a spike.
    conn.execute(
        "INSERT INTO stock_ohlcv (symbol,date,open,high,low,close,volume,is_suspect,suspect_reason) "
        "VALUES ('STALE','2024-01-02',100,300,100,100,10,1,NULL)")
    # A third-party flag that is NOT a closed session: still ours to reset (reason mismatch).
    conn.execute(
        "INSERT INTO stock_ohlcv (symbol,date,open,high,low,close,volume,is_suspect,suspect_reason) "
        "VALUES ('OTHER','2024-01-02',100,300,100,100,10,1,'some other tool')")
    conn.commit()

    flag_bad_prints(conn)

    rows = dict((r[0], (r[1], r[2])) for r in conn.execute(
        "SELECT symbol, is_suspect, suspect_reason FROM stock_ohlcv "
        "WHERE symbol IN ('HOLIDAY','STALE','OTHER')").fetchall())
    assert rows['HOLIDAY'] == (1, CLOSED_SESSION_REASON)   # preserved, reason intact
    assert rows['STALE'][0] == 0                            # ours: reset (1 bar, not re-flagged)
    assert rows['OTHER'] == (1, 'some other tool')          # any reason = another flagger's: kept


def test_reset_preserves_every_data_integrity_repair_reason():
    # AF-20261125-01: the reset exempted a hand-kept list of reasons, and the two added by
    # AF-20261117-18 were never listed, so the daily run un-flagged 2,118 bars of the phantom
    # 2026-07-11 session and 286 non-NSE bars. No detector here re-derives either.
    from data_integrity_repair import COPIED_SESSION_REASON, UNLISTED_REASON

    conn = make_db()
    for sym, d, reason in (('COPY', '2026-07-11', COPIED_SESSION_REASON),
                           ('JUNK', '2026-07-13', UNLISTED_REASON)):
        conn.execute(
            "INSERT INTO stock_ohlcv (symbol,date,open,high,low,close,volume,is_suspect,suspect_reason) "
            "VALUES (?,?,100,101,99,100,10,1,?)", (sym, d, reason))
    conn.commit()

    flag_bad_prints(conn)

    rows = dict((r[0], r[1]) for r in conn.execute(
        "SELECT symbol, is_suspect FROM stock_ohlcv WHERE symbol IN ('COPY','JUNK')").fetchall())
    assert rows == {'COPY': 1, 'JUNK': 1}


def test_a_bar_another_tool_flagged_is_not_a_neighbour_to_judge_by():
    """AF-20261229-04: UEL traded about once a week; copies at a fifth of the price filled the days between, so its
    real bars were the ones flagged. A copy already flagged as not traded says nothing about the bars beside it."""
    from ohlcv_quality import flag_all
    conn = make_db()
    for day, close, reason in (('2025-05-19', 443.1, None), ('2025-05-20', 88.6, 'absent_from_official_bhavcopy'),
                               ('2025-05-26', 454.65, None), ('2025-05-27', 90.9, 'absent_from_official_bhavcopy'),
                               ('2025-06-02', 460.0, None), ('2025-06-03', 46.0, None), ('2025-06-09', 470.0, None)):
        conn.execute("INSERT INTO stock_ohlcv (symbol,date,open,high,low,close,volume,is_suspect,suspect_reason) "
                     "VALUES ('UEL',?,?,?,?,?,10,?,?)", (day, close, close, close, close, int(reason is not None), reason))
    conn.commit()
    flag_all(conn)
    flagged = [str(r[0])[:10] for r in conn.execute(
        "SELECT date FROM stock_ohlcv WHERE symbol='UEL' AND is_suspect=1 AND suspect_reason IS NULL ORDER BY date").fetchall()]
    assert flagged == ['2025-06-03', '2025-06-09']                     # the spike, and the jump back from it
    assert conn.execute("SELECT count(*) FROM stock_ohlcv WHERE suspect_reason IS NOT NULL AND is_suspect=1").fetchone()[0] == 2


def test_reset_still_rejudges_the_bad_bar_reasons_this_module_owns():
    # data_integrity_repair --bad-bars' checks were merged into this module (queues.ts), so
    # its reasons stay ours to reset and re-derive: a flat, well-formed bar is not re-flagged.
    from ohlcv_quality import OWNED_REASONS
    src = open(os.path.join(os.path.dirname(__file__), '..', 'data_integrity_repair.py'),
               encoding='utf-8').read()
    assert OWNED_REASONS and all(f"'{r}'" in src or f'"{r}"' in src for r in OWNED_REASONS)

    conn = make_db()
    for i, reason in enumerate(OWNED_REASONS):
        conn.execute(
            "INSERT INTO stock_ohlcv (symbol,date,open,high,low,close,volume,is_suspect,suspect_reason) "
            "VALUES (?,'2026-07-14',100,101,99,100,10,1,?)", (f'BAD{i}', reason))
    conn.commit()

    flag_bad_prints(conn)

    assert conn.execute(
        "SELECT count(*) FROM stock_ohlcv WHERE symbol LIKE 'BAD%' AND is_suspect=1").fetchone()[0] == 0


def test_reset_preserves_absent_from_official_bhavcopy_quarantine():
    # CCAVENUE 2026-10-14 (live): reconcile_stock_ohlcv_from_bhavcopy quarantined a ghost bar
    # (no row in a complete official bhavcopy), then this reset -- the very next nightly step --
    # set is_suspect back to 0 and left the reason behind. A flat ghost copy deviates from
    # neither neighbour, so no detector here can re-derive it; the reset must leave it alone.
    from reconcile_stock_ohlcv_from_bhavcopy import GHOST_REASON

    conn = make_db()
    _bars(conn, 'GHOST', [100, 100, 100], start='2026-10-12')
    conn.execute("UPDATE stock_ohlcv SET is_suspect=1, suspect_reason=? "
                 "WHERE symbol='GHOST' AND date='2026-10-14'", (GHOST_REASON,))
    conn.commit()

    flag_bad_prints(conn)

    r = conn.execute("SELECT is_suspect, suspect_reason FROM stock_ohlcv "
                     "WHERE symbol='GHOST' AND date='2026-10-14'").fetchone()
    assert (r[0], r[1]) == (1, GHOST_REASON)


def _mixed_universe(conn):
    _bars(conn, 'SPIKE', [100, 100, 700, 100, 100])     # one-bar error
    _bars(conn, 'JUMP', [100, 100, 100, 5000, 5000])    # extreme persistent shift
    _bars(conn, 'CLEAN', [100, 101, 102, 103, 104])
    conn.execute("INSERT INTO stock_ohlcv (symbol,date,open,high,low,close,volume) "
                 "VALUES ('BROKEN','2024-02-01',10,9,11,10,1)")   # high < low
    conn.commit()


def test_a_last_decimal_difference_between_columns_is_not_a_malformed_bar():
    # AF-20261229-13: 345 bars equal to NSE's stood flagged because one column was saved in single and another in double
    # precision: SETCO 2026-06-15 opened at 18.99 against a high of 18.989999771118164.
    from ohlcv_quality import flag_malformed_bars
    from data_integrity_repair import _find_bad_bars
    conn = make_db()
    conn.execute("ALTER TABLE stock_ohlcv ALTER open TYPE DOUBLE PRECISION, ALTER high TYPE DOUBLE PRECISION, "
                 "ALTER low TYPE DOUBLE PRECISION, ALTER close TYPE DOUBLE PRECISION")
    for sym, o, h, l, c in (('SETCO', 18.99, 18.989999771118164, 18.989999771118164, 18.989999771118164),
                            ('UEL', 140.08, 147.27999877929688, 140.0800018310547, 144.9199981689453),
                            ('OPENLOW', 6.13, 21.39, 20.0, 21.35),
                            ('ONEPAISA', 100.01, 100.0, 99.0, 99.5),
                            ('HIGHUNDERLOW', 10.0, 9.0, 11.0, 10.0),
                            ('ZERO', 0.0, 5.0, 0.0, 4.0)):
        conn.execute("INSERT INTO stock_ohlcv (symbol,date,open,high,low,close,volume) VALUES (?,'2026-06-15',?,?,?,?,100)",
                     (sym, o, h, l, c))
    conn.commit()

    flag_malformed_bars(conn)

    assert {s for s, _ in _suspects(conn)} == {'OPENLOW', 'ONEPAISA', 'HIGHUNDERLOW', 'ZERO'}
    assert {s for s, _ in _find_bad_bars(conn)} == {'OPENLOW', 'ONEPAISA', 'HIGHUNDERLOW', 'ZERO'}


def _suspects(conn):
    return sorted(tuple(r) for r in conn.execute(
        "SELECT symbol, date FROM stock_ohlcv WHERE is_suspect=1").fetchall())


def test_flag_all_reads_the_bars_once_and_flags_like_the_separate_passes(monkeypatch):
    # Both neighbour-based passes used to fetch all of stock_ohlcv (2.7M rows) as Row objects:
    # 45.7s and a 2,974MB peak per run, measured 2026-09-11.
    import ohlcv_quality
    from ohlcv_quality import flag_all, flag_extreme_level_shifts, flag_malformed_bars

    separate = make_db()
    _mixed_universe(separate)
    flag_bad_prints(separate)
    flag_extreme_level_shifts(separate)
    flag_malformed_bars(separate)

    combined = make_db()
    _mixed_universe(combined)
    reads = []
    real_iter_rows = ohlcv_quality.iter_rows
    monkeypatch.setattr(ohlcv_quality, 'iter_rows',
                        lambda conn, sql, *a, **k: (reads.append(sql), real_iter_rows(conn, sql, *a, **k))[1])
    flag_all(combined)

    assert len([s for s in reads if 'FROM stock_ohlcv' in s]) == 1
    assert _suspects(combined) == _suspects(separate)
    assert {s for s, _ in _suspects(combined)} == {'SPIKE', 'JUMP', 'BROKEN'}


# ── AF-20261123-02: every write to stock_ohlcv must be keyed, never predicate-wide ──────
#
# stock_ohlcv is a compressed hypertable (180-day policy). A predicate-wide UPDATE forces
# Timescale to decompress every chunk it might touch -- the "tuple decompression limit
# exceeded" shape hypertable_safe_write.py was written to prevent, already hit once at 2.2M
# tuples. The resulting ROWS are identical either way, so a state-based assertion passes
# against the unfixed code and proves nothing: the defect is the statement's SHAPE. Record
# the statements and assert on those instead (the connection-proxy technique in
# bugs-data-layer.md's swallowed-exception entry).

class _RecordingConn:
    """Pass-through wrapper that records the SQL text of every statement executed."""

    def __init__(self, inner):
        self._inner = inner
        self.statements: list[str] = []

    def execute(self, sql, params=None):
        self.statements.append(str(sql))
        if params is None:
            return self._inner.execute(sql)
        return self._inner.execute(sql, params)

    def executemany(self, sql, seq):
        self.statements.append(str(sql))
        return self._inner.executemany(sql, seq)

    def commit(self):
        return self._inner.commit()

    def __getattr__(self, name):
        return getattr(self._inner, name)


def test_every_stock_ohlcv_update_is_keyed_not_predicate_wide():
    import re as _re
    from ohlcv_quality import flag_extreme_level_shifts, flag_malformed_bars

    conn = make_db()
    _mixed_universe(conn)
    # Give the reset something of this module's own to clear, so that path really fires.
    conn.execute("UPDATE stock_ohlcv SET is_suspect=1 WHERE symbol='CLEAN'")
    conn.commit()

    rec = _RecordingConn(conn)
    flag_bad_prints(rec)
    flag_extreme_level_shifts(rec)
    flag_malformed_bars(rec)

    updates = [s for s in rec.statements if _re.search(r"UPDATE\s+stock_ohlcv", s, _re.I)]
    # Emptiness self-test: an assertion loop over zero statements passes vacuously.
    assert updates, "no stock_ohlcv UPDATE was recorded -- this test exercised none of the writes"
    for sql in updates:
        assert "WHERE symbol=? AND date=?" in " ".join(sql.split()), (
            "predicate-wide UPDATE against the compressed hypertable stock_ohlcv "
            f"(decompresses every chunk it might touch): {sql!r}")

    assert any("max_tuples_decompressed_per_dml_transaction" in s for s in rec.statements), (
        "no decompression-limit override was set -- the writes did not go through "
        "safe_keyed_update()")


def test_keyed_reset_clears_exactly_the_rows_the_predicate_wide_one_did():
    # The shape changed; the resulting rows must not. Same expectations as the two
    # reset-preservation tests above, asserted together after the keyed rewrite.
    from ohlcv_quality import CLOSED_SESSION_REASON

    conn = make_db()
    _bars(conn, 'SPIKE', [100, 100, 700, 100, 100])
    conn.execute(
        "INSERT INTO stock_ohlcv (symbol,date,open,high,low,close,volume,is_suspect,suspect_reason) "
        "VALUES ('HOLIDAY','2026-06-26',100,100,100,100,0,1,?)", (CLOSED_SESSION_REASON,))
    conn.execute(
        "INSERT INTO stock_ohlcv (symbol,date,open,high,low,close,volume,is_suspect,suspect_reason) "
        "VALUES ('OURS','2024-03-01',100,100,100,100,10,1,NULL)")
    conn.commit()

    flag_bad_prints(conn)

    rows = dict((r[0], r[1]) for r in conn.execute(
        "SELECT symbol, is_suspect FROM stock_ohlcv WHERE symbol IN ('HOLIDAY','OURS')").fetchall())
    assert rows['HOLIDAY'] == 1   # another flagger's row, preserved
    assert rows['OURS'] == 0      # ours, reset
    assert {r[0] for r in conn.execute(
        "SELECT DISTINCT symbol FROM stock_ohlcv WHERE is_suspect=1").fetchall()} == {'HOLIDAY', 'SPIKE'}


def test_flag_bad_prints_respects_corporate_action_allowlist():
    conn = make_db()
    _bars(conn, 'CORP', [100, 100, 700, 700, 700])     # a real step up at a split ex-date
    # an action near the jump date (index 2 -> 2024-01-03) suppresses any flag there
    conn.execute("INSERT INTO corporate_actions VALUES ('CORP','2024-01-03','SPLIT',0.143,NULL)")
    _bars(conn, 'BAD', [100, 100, 700, 100, 100])      # genuine spike, no action
    conn.commit()

    flag_bad_prints(conn)

    flagged = {r[0] for r in conn.execute("SELECT DISTINCT symbol FROM stock_ohlcv WHERE is_suspect=1").fetchall()}
    assert 'BAD' in flagged
    assert 'CORP' not in flagged


# ── ingest_corporate_actions cadence skip (2026-09-04, scheduler-review suggestion #4) ──────
#
# corporate_actions is an EVENT table -- a symbol with no recent split/dividend has NO row in
# it, so the skip can't be driven off that table (would treat the vast majority of the universe
# as permanently stale). ohlcv_corporate_actions_checked is the dedicated per-symbol marker,
# mirroring marketsmojo_financials_checked's AF-20260816-20 pattern exactly.

def make_checked_db():
    conn = pg_memory_conn()
    conn.executescript("""
        CREATE TABLE corporate_actions (
            symbol TEXT, ex_date TEXT, action_type TEXT, ratio REAL, amount REAL,
            PRIMARY KEY (symbol, ex_date, action_type)
        );
        CREATE TABLE ohlcv_corporate_actions_checked (
            symbol TEXT PRIMARY KEY, checked_at TIMESTAMPTZ NOT NULL
        );
    """)
    return conn


def test_load_recently_checked_only_returns_symbols_within_the_staleness_window():
    conn = make_checked_db()
    fresh = (pd.Timestamp.now(tz='UTC') - pd.Timedelta(days=1)).isoformat()
    stale = (pd.Timestamp.now(tz='UTC') - pd.Timedelta(days=CORPORATE_ACTIONS_STALENESS_DAYS + 5)).isoformat()
    conn.execute("INSERT INTO ohlcv_corporate_actions_checked VALUES ('RELIANCE', ?)", (fresh,))
    conn.execute("INSERT INTO ohlcv_corporate_actions_checked VALUES ('TCS', ?)", (stale,))
    conn.commit()

    checked = load_recently_checked(conn)
    assert checked == {'RELIANCE'}


def test_mark_checked_is_idempotent_upsert():
    conn = make_checked_db()
    mark_checked(conn, 'RELIANCE')
    conn.commit()
    first = conn.execute("SELECT checked_at FROM ohlcv_corporate_actions_checked WHERE symbol='RELIANCE'").fetchone()

    mark_checked(conn, 'RELIANCE')
    conn.commit()
    rows = conn.execute("SELECT checked_at FROM ohlcv_corporate_actions_checked WHERE symbol='RELIANCE'").fetchall()
    assert len(rows) == 1  # still exactly one row, not a duplicate
    assert rows[0][0] >= first[0]  # timestamp advanced, not frozen at the first check


class _FakeTicker:
    def __init__(self, calls, ticker):
        calls.append(ticker)
        self.splits = pd.Series(dtype=float)
        self.dividends = pd.Series(dtype=float)


def _fake_yfinance_module(calls):
    module = type(sys)('yfinance')
    module.Ticker = lambda ticker: _FakeTicker(calls, ticker)
    return module


def test_ingest_corporate_actions_skips_a_recently_checked_symbol(monkeypatch):
    conn = make_checked_db()
    mark_checked(conn, 'RELIANCE')  # checked just now -- must be skipped
    conn.commit()

    calls = []
    monkeypatch.setitem(sys.modules, 'yfinance', _fake_yfinance_module(calls))
    ingest_corporate_actions(conn, ['RELIANCE', 'TCS'])

    assert calls == ['TCS.NS']  # RELIANCE skipped, TCS actually queried


def test_ingest_corporate_actions_force_bypasses_the_skip(monkeypatch):
    conn = make_checked_db()
    mark_checked(conn, 'RELIANCE')
    conn.commit()

    calls = []
    monkeypatch.setitem(sys.modules, 'yfinance', _fake_yfinance_module(calls))
    ingest_corporate_actions(conn, ['RELIANCE'], force=True)

    assert calls == ['RELIANCE.NS']


def test_ingest_corporate_actions_marks_a_no_action_symbol_checked_too(monkeypatch):
    conn = make_checked_db()
    calls = []
    monkeypatch.setitem(sys.modules, 'yfinance', _fake_yfinance_module(calls))
    ingest_corporate_actions(conn, ['RELIANCE'])

    # An empty response is still an answer -- the symbol must not look permanently uncheckable.
    assert load_recently_checked(conn) == {'RELIANCE'}
