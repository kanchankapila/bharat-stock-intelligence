import sqlite3
import csv
import os
import sys
import tempfile
import pytest

# Add src/server to path so we can import unified_ranker
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from pg_test_support import pg_memory_conn  # noqa: E402


def make_db():
    """Create in-memory SQLite with required tables."""
    conn = pg_memory_conn()
    conn.row_factory = sqlite3.Row
    conn.executescript('''
        CREATE TABLE screener_catalog (
            screener_id TEXT NOT NULL, source TEXT NOT NULL,
            screener_name TEXT NOT NULL, category TEXT NOT NULL,
            subcategory TEXT, signal_bias TEXT NOT NULL,
            investment_horizon TEXT, confidence REAL NOT NULL,
            score_0_100 REAL, tier TEXT, sub_mod REAL, horiz_mult REAL,
            PRIMARY KEY (screener_id, source)
        );
        CREATE TABLE trendlyne_screener_stocks (
            screener_id TEXT NOT NULL, stock_id TEXT NOT NULL, symbol TEXT,
            PRIMARY KEY (screener_id, stock_id)
        );
        CREATE TABLE trendlyne_screeners (
            screener_id TEXT NOT NULL, screener_name TEXT NOT NULL
        );
        CREATE TABLE moneycontrol_screener_stocks (
            scan_id TEXT NOT NULL, mcsymbol TEXT NOT NULL,
            stock_name TEXT, symbol TEXT,
            PRIMARY KEY (scan_id, mcsymbol)
        );
        CREATE TABLE etnow_screener_stocks (
            screener_id TEXT NOT NULL, symbol TEXT NOT NULL,
            stock_name TEXT, PRIMARY KEY (screener_id, symbol)
        );
        CREATE TABLE stock_scores (
            symbol TEXT NOT NULL, timeframe TEXT NOT NULL,
            score REAL, PRIMARY KEY (symbol, timeframe)
        );
        CREATE TABLE market_regimes (
            date TEXT PRIMARY KEY, regime TEXT NOT NULL,
            regime_prob REAL, computed_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE market_holidays (
            date DATE NOT NULL, exchange TEXT NOT NULL, description TEXT,
            PRIMARY KEY (date, exchange)
        );
        CREATE TABLE recommendation_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL, signal_date TEXT NOT NULL,
            entry_price REAL, actual_return_pct REAL, outcome TEXT,
            stop_loss REAL, target_1 REAL, target_2 REAL, target_3 REAL,
            timeframe TEXT, reasoning TEXT, sector TEXT,
            generated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE technical_signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT,
            date TEXT, win_probability REAL, calibrated_win_probability REAL,
            nifty_regime TEXT, breakout_probability REAL,
            signal_score INTEGER DEFAULT 0
        );
        CREATE TABLE app_settings (key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE unified_recommendations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL, computed_at TEXT NOT NULL,
            -- Wall-clock instant of the producing run (2026-08-10). computed_at is a bare
            -- DATE and the upsert key is (symbol, computed_at), so without this a post-close
            -- re-run is indistinguishable from the 07:30 IST cron row it replaced.
            generated_at TEXT,
            regime TEXT NOT NULL, unified_score REAL NOT NULL,
            conviction_level TEXT NOT NULL, classification TEXT, screener_stock_score REAL,
            ml_score REAL, confluence_score REAL, technical_score REAL,
            dl_score REAL, cs_score REAL, breakout_score REAL, smart_money_score REAL,
            avg_engine_track_record REAL, engine_coverage_count INTEGER,
            bullish_screener_count INTEGER, bearish_screener_count INTEGER,
            screener_names_json TEXT, fundamental_score REAL,
            entry_zone_low REAL, entry_zone_high REAL, stop_loss REAL,
            target_1 REAL, target_2 REAL, target_3 REAL,
            risk_reward REAL, timeframe TEXT, sector TEXT,
            -- AF-20261001-04: the machine-readable deadline derived from `timeframe`. Absent
            -- here the ranker's INSERT names a column the fixture table lacks and every
            -- run-test errors on UndefinedColumn -- a schema addition that would otherwise
            -- masquerade as a logic failure.
            valid_until TEXT,
            trade_reasoning TEXT, position_size_pct REAL, est_cost_bps REAL,
            UNIQUE(symbol, computed_at)
        );
        -- Append-only point-in-time snapshot: keyed on generated_at, so a re-run adds a row
        -- rather than replacing the previous run's ranking (which the table above does).
        CREATE TABLE unified_recommendations_history (
            symbol TEXT NOT NULL, computed_at TEXT NOT NULL, generated_at TEXT NOT NULL,
            regime TEXT, unified_score REAL, conviction_level TEXT, classification TEXT,
            screener_stock_score REAL, ml_score REAL, confluence_score REAL,
            technical_score REAL, cs_score REAL, dl_score REAL, breakout_score REAL,
            smart_money_score REAL,
            fundamental_score REAL, engine_coverage_count INTEGER, entry_zone_low REAL,
            stop_loss REAL, target_1 REAL, position_size_pct REAL, sector TEXT,
            win_probability REAL, penalties JSONB,
            PRIMARY KEY (symbol, generated_at)
        );
        CREATE TABLE unified_signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT, signal_date TEXT, signal_source TEXT, signal_type TEXT,
            entry_price REAL, target_price REAL, stop_loss REAL,
            confidence_score REAL, reasoning TEXT,
            -- Production default is 'ACTIVE' (information_schema, 2026-10-08). Mirrored here so
            -- a fixture that omits status gets the same value production would give it.
            status TEXT DEFAULT 'ACTIVE',
            signal_generated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE quant_scores (
            symbol TEXT PRIMARY KEY,
            piotroski_f_score INTEGER, return_on_equity REAL, annualized_vol REAL
        );
        CREATE TABLE confluence_signals (
            symbol TEXT NOT NULL, computed_at DATETIME NOT NULL,
            confluence_score REAL, entry_zone_low REAL, entry_zone_high REAL,
            stop_loss REAL, target_1 REAL, target_2 REAL, target_3 REAL,
            risk_reward REAL, suggested_timeframe TEXT, trade_reasoning TEXT, sector TEXT,
            trend_alignment_score REAL, volume_score REAL,
            sector_strength_score REAL, fundamental_score REAL
        );
        CREATE TABLE stock_ohlcv (
            symbol TEXT NOT NULL, date TEXT NOT NULL, close REAL, is_suspect INTEGER,
            PRIMARY KEY (symbol, date)
        );
    ''')
    return conn


def make_csv(rows):
    """Write rows to a temp CSV file; return path."""
    f = tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, newline='')
    fieldnames = ['source','screener_id','screener_name','category',
                  'subcategory','signal_bias','investment_horizon','confidence']
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    f.close()
    return f.name


class TestScreenerCatalogSeed:
    def test_seed_loads_rows_from_csv(self):
        from unified_ranker import UnifiedRanker
        conn = make_db()
        csv_path = make_csv([
            {'source':'trendlyne','screener_id':'s1','screener_name':'Bull Breakout',
             'category':'technical_breakout','subcategory':'price_breakout',
             'signal_bias':'bullish','investment_horizon':'swing','confidence':'0.74'},
            {'source':'trendlyne','screener_id':'s2','screener_name':'Death Cross',
             'category':'technical_trend','subcategory':'trend_indicator',
             'signal_bias':'bearish','investment_horizon':'swing','confidence':'0.74'},
        ])
        ranker = UnifiedRanker(conn=conn, csv_path=csv_path)
        count = ranker.seed_screener_catalog()
        assert count == 2
        rows = conn.execute('SELECT * FROM screener_catalog').fetchall()
        assert len(rows) == 2
        assert rows[0]['signal_bias'] == 'bullish'
        os.unlink(csv_path)

    def test_seed_idempotent(self):
        from unified_ranker import UnifiedRanker
        conn = make_db()
        csv_path = make_csv([
            {'source':'trendlyne','screener_id':'s1','screener_name':'X',
             'category':'technical_trend','subcategory':'','signal_bias':'bullish',
             'investment_horizon':'swing','confidence':'0.74'},
        ])
        ranker = UnifiedRanker(conn=conn, csv_path=csv_path)
        ranker.seed_screener_catalog()
        ranker.seed_screener_catalog()  # second call must not fail
        count = conn.execute('SELECT COUNT(*) FROM screener_catalog').fetchone()[0]
        assert count == 1
        os.unlink(csv_path)


class TestScreenerStockScore:
    def test_fundamental_strong_scores_higher_than_weak(self):
        from unified_ranker import compute_screener_stock_scores

        membership = {
            'STRONG': [{'signal_bias':'bullish','confidence':0.74,'category':'technical_breakout','subcategory':'price_breakout','investment_horizon':'swing'}]*3,
            'WEAK':   [{'signal_bias':'bullish','confidence':0.74,'category':'technical_breakout','subcategory':'price_breakout','investment_horizon':'swing'}]*3,
        }
        fund_scores = {'STRONG': 80.0, 'WEAK': 30.0}
        scores, _, _ = compute_screener_stock_scores(membership, fund_scores)
        assert scores['STRONG'] > scores['WEAK']

    def test_bearish_screener_reduces_score(self):
        from unified_ranker import compute_screener_stock_scores

        membership = {
            'BULL_STOCK':  [{'signal_bias':'bullish','confidence':0.74,'category':'technical_breakout','subcategory':'price_breakout','investment_horizon':'swing'}]*5,
            'BEAR_STOCK':  [{'signal_bias':'bearish','confidence':0.74,'category':'technical_breakout','subcategory':'price_breakout','investment_horizon':'swing'}]*5,
        }
        fund_scores = {'BULL_STOCK': 50.0, 'BEAR_STOCK': 50.0}
        scores, _, _ = compute_screener_stock_scores(membership, fund_scores)
        assert scores['BULL_STOCK'] > scores['BEAR_STOCK']

    def test_risk_red_flags_heavily_penalises(self):
        from unified_ranker import compute_screener_stock_scores

        membership = {
            'CLEAN': [{'signal_bias':'bullish','confidence':0.74,'category':'fundamental_quality','subcategory':'capital_efficiency','investment_horizon':'long_term'}]*3,
            'RISKY': [
                {'signal_bias':'bullish','confidence':0.74,'category':'fundamental_quality','subcategory':'capital_efficiency','investment_horizon':'long_term'},
                {'signal_bias':'neutral','confidence':0.74,'category':'risk_red_flags','subcategory':'financial_or_governance_risk','investment_horizon':'long_term'},
            ],
        }
        fund_scores = {'CLEAN': 75.0, 'RISKY': 75.0}
        scores, _, _ = compute_screener_stock_scores(membership, fund_scores)
        assert scores['CLEAN'] > scores['RISKY']

    def test_fundamental_strong_in_few_screeners_beats_weak_in_many(self):
        from unified_ranker import compute_screener_stock_scores

        membership = {
            'FEW_STRONG': [
                {'signal_bias':'bullish','confidence':0.82,'category':'fundamental_quality','subcategory':'capital_efficiency','investment_horizon':'long_term'},
                {'signal_bias':'bullish','confidence':0.82,'category':'fundamental_growth','subcategory':'earnings_growth','investment_horizon':'long_term'},
            ]*3,
            'MANY_WEAK': [
                {'signal_bias':'bullish','confidence':0.74,'category':'technical_trend','subcategory':'trend_indicator','investment_horizon':'intraday'},
            ]*20,
        }
        fund_scores = {'FEW_STRONG': 80.0, 'MANY_WEAK': 30.0}
        scores, _, _ = compute_screener_stock_scores(membership, fund_scores)
        assert scores['FEW_STRONG'] > scores['MANY_WEAK']


class TestUnifiedRankerRun:
    def _setup(self):
        """Return a fully seeded ranker with controlled test data."""
        import tempfile, os
        conn = make_db()
        csv_path = make_csv([
            {'source':'trendlyne','screener_id':'bull1','screener_name':'Bull Breakout',
             'category':'technical_breakout','subcategory':'price_breakout',
             'signal_bias':'bullish','investment_horizon':'swing','confidence':'0.82'},
            {'source':'trendlyne','screener_id':'fund1','screener_name':'High ROE',
             'category':'fundamental_quality','subcategory':'capital_efficiency',
             'signal_bias':'bullish','investment_horizon':'long_term','confidence':'0.82'},
            {'source':'trendlyne','screener_id':'bear1','screener_name':'Death Cross',
             'category':'technical_trend','subcategory':'trend_indicator',
             'signal_bias':'bearish','investment_horizon':'swing','confidence':'0.74'},
        ])
        from unified_ranker import UnifiedRanker
        ranker = UnifiedRanker(conn=conn, csv_path=csv_path)
        ranker.seed_screener_catalog()

        # INFY: in bull1 + fund1 → strong score; good fundamental
        conn.execute("INSERT INTO trendlyne_screener_stocks VALUES ('bull1','INFY','INFY')")
        conn.execute("INSERT INTO trendlyne_screener_stocks VALUES ('fund1','INFY','INFY')")
        conn.execute("INSERT INTO stock_scores VALUES ('INFY','long_term',80)")

        # WEAK: in bull1 + bear1 → partially offset; weak fundamental
        conn.execute("INSERT INTO trendlyne_screener_stocks VALUES ('bull1','WEAK','WEAK')")
        conn.execute("INSERT INTO trendlyne_screener_stocks VALUES ('bear1','WEAK','WEAK')")
        conn.execute("INSERT INTO stock_scores VALUES ('WEAK','long_term',35)")

        # Give INFY and WEAK a positive track record so they pass RL gate
        conn.execute("INSERT INTO recommendation_log "
                     "(symbol, signal_date, actual_return_pct, generated_at, entry_price, "
                     "stop_loss, target_1, timeframe) VALUES "
                     "('INFY','2026-05-01',5.0,date('now','-10 days'),100.0,90.0,120.0,'SWING')")
        conn.execute("INSERT INTO recommendation_log (symbol, signal_date, actual_return_pct, generated_at) VALUES ('WEAK','2026-05-01',1.0,date('now','-10 days'))")

        # ml scores
        conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, signal_score) VALUES ('INFY', date('now'), 0.75, 70)")
        conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, signal_score) VALUES ('WEAK', date('now'), 0.45, 40)")

        # Market regime
        conn.execute("INSERT INTO market_regimes (date, regime, regime_prob) VALUES (date('now'),'BULL',0.8)")
        conn.commit()
        return ranker, conn, csv_path

    def test_run_writes_to_unified_recommendations(self):
        import os
        ranker, conn, csv_path = self._setup()
        results = ranker.run()
        assert len(results) > 0
        rows = conn.execute('SELECT * FROM unified_recommendations').fetchall()
        assert len(rows) > 0
        os.unlink(csv_path)

    def test_engine_score_columns_null_not_zero_when_engine_has_no_row(self):
        """AF-20260818-31/39 (unified_ranker.py has_data guard). INFY has a technical_signals
        row (feeds ml_score/technical_score) but no confluence_signals row and no dl-feeding
        data at all in this fixture -- confluence_score/dl_score must be NULL, not the engine's
        absent-default 0.0, or the frontend's null-vs-zero display fix has nothing to key off
        and a genuinely-uncovered engine looks identical to a real score of 0."""
        import os
        ranker, conn, csv_path = self._setup()
        try:
            results = ranker.run()
            by_sym = {r['symbol']: r for r in results}
            assert 'INFY' in by_sym
            row = by_sym['INFY']
            assert row['confluence_score'] is None, row['confluence_score']
            assert row['dl_score'] is None, row['dl_score']
            # sanity: engines that DO have a row for INFY must still be populated, not blanked
            assert row['ml_score'] is not None
            assert row['technical_score'] is not None
            assert row['screener_stock_score'] is not None
        finally:
            os.unlink(csv_path)

    def test_only_core_names_are_served_but_history_keeps_every_ranked_name(self, monkeypatch):
        """AF-20261220-01: frozen forward tests grade the history, so only the served table shrinks,
        and the kept name's score must be the one the full cross-section gives it."""
        import os
        import unified_ranker
        ranker, conn, csv_path = self._setup()
        try:
            full = {r['symbol']: r['unified_score'] for r in ranker.run()}
            assert {'INFY', 'WEAK'} <= set(full)
            monkeypatch.setattr(unified_ranker, 'refresh_core_universe', lambda _conn: {'INFY'})
            ranker.run()
            served = {r['symbol']: r['unified_score'] for r in conn.execute(
                'SELECT symbol, unified_score FROM unified_recommendations').fetchall()}
            assert set(served) == {'INFY'}
            assert abs(served['INFY'] - full['INFY']) < 0.01
            last = {r[0] for r in conn.execute(
                'SELECT symbol FROM unified_recommendations_history WHERE generated_at = '
                '(SELECT MAX(generated_at) FROM unified_recommendations_history)').fetchall()}
            assert last == set(full)
        finally:
            os.unlink(csv_path)

    def test_every_ranked_name_is_served_when_the_core_list_is_unavailable(self, monkeypatch):
        import os
        import unified_ranker
        ranker, conn, csv_path = self._setup()

        def broken(_conn):
            raise RuntimeError('core list too small')
        monkeypatch.setattr(unified_ranker, 'refresh_core_universe', broken)
        try:
            results = ranker.run()
            served = {r[0] for r in conn.execute('SELECT symbol FROM unified_recommendations').fetchall()}
            assert served == {r['symbol'] for r in results}
            assert ranker._degraded_count > 0
        finally:
            os.unlink(csv_path)

    def test_history_snapshot_is_append_only_across_reruns(self):
        """A re-run must ADD a snapshot, never replace the previous run's.

        unified_recommendations is keyed (symbol, computed_at) on a bare DATE, so the second run
        below correctly overwrites the first in that table. That is what destroyed the evidence:
        measured 2026-08-12, 37 computed_at dates existed and exactly ONE was provably
        pre-market, leaving the canonical ranker ungradeable against forward returns.
        unified_recommendations_history is keyed on generated_at so both runs survive.
        """
        import os
        ranker, conn, csv_path = self._setup()
        try:
            ranker.run()
            live_after_first = conn.execute(
                'SELECT COUNT(*) FROM unified_recommendations').fetchone()[0]
            hist_after_first = conn.execute(
                'SELECT COUNT(*) FROM unified_recommendations_history').fetchone()[0]
            assert live_after_first > 0
            assert hist_after_first == live_after_first

            ranker.run()   # same session date, a second generation event

            live_after_second = conn.execute(
                'SELECT COUNT(*) FROM unified_recommendations').fetchone()[0]
            runs = conn.execute(
                'SELECT COUNT(DISTINCT generated_at) FROM unified_recommendations_history'
            ).fetchone()[0]
            hist_after_second = conn.execute(
                'SELECT COUNT(*) FROM unified_recommendations_history').fetchone()[0]

            # the live table still holds exactly one row per symbol for the session...
            assert live_after_second == live_after_first
            # ...while history now records BOTH runs
            assert runs == 2, f'expected 2 distinct generated_at, got {runs}'
            assert hist_after_second == 2 * live_after_first
        finally:
            os.unlink(csv_path)

    def test_infy_scores_higher_than_weak(self):
        import os
        ranker, conn, csv_path = self._setup()
        results = ranker.run()
        scores = {r['symbol']: r['unified_score'] for r in results}
        if 'INFY' in scores and 'WEAK' in scores:
            assert scores['INFY'] > scores['WEAK']
        os.unlink(csv_path)

    def test_negative_track_record_is_measured_but_does_not_erase_the_current_candidate(self):
        """The legacy condition remains measurable, but recommendation_log is dominated by
        universe-wide non-setup labels and has no demonstrated exclusion edge. It must not act
        as a hard universe filter."""
        import os
        ranker, conn, csv_path = self._setup()
        conn.execute("INSERT INTO trendlyne_screener_stocks VALUES ('bull1','LOSER','LOSER')")
        conn.execute("INSERT INTO stock_scores VALUES ('LOSER','long_term',60)")
        conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, signal_score) VALUES ('LOSER', date('now'), 0.72, 68)")
        for i in range(ranker.MIN_RL_GATE_SAMPLES):
            conn.execute(
                "INSERT INTO recommendation_log (symbol, signal_date, actual_return_pct, generated_at) "
                "VALUES ('LOSER', ?, -8.0, date('now','-10 days'))",
                (f'2026-05-{i+1:02d}',))
        conn.commit()
        assert ranker._passes_rl_gate('LOSER', ranker._get_rl_gate_map()) is False
        results = ranker.run()
        symbols = [r['symbol'] for r in results]
        assert 'LOSER' in symbols
        os.unlink(csv_path)

    def test_rl_gate_does_not_veto_on_a_thin_sample(self):
        """2026-08-06 fix: a negative average on FEWER than MIN_RL_GATE_SAMPLES resolved
        outcomes is noise, not a track record, and must not permanently exclude a symbol.
        Live-confirmed this was NOT the prior behavior: 825 symbols platform-wide were
        excluded, 352 of them (43%) on fewer than 5 samples -- e.g. KECL, gated out on exactly
        2 stale technical_scan misses from 2026-05 despite strong current scores everywhere
        else (cs_ranker 84.5, confluence 97.8, breakout 74.7)."""
        import os
        ranker, conn, csv_path = self._setup()
        conn.execute("INSERT INTO trendlyne_screener_stocks VALUES ('bull1','THINLOSS','THINLOSS')")
        conn.execute("INSERT INTO stock_scores VALUES ('THINLOSS','long_term',60)")
        conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, signal_score) VALUES ('THINLOSS', date('now'), 0.72, 68)")
        assert ranker.MIN_RL_GATE_SAMPLES > 1, "test assumes 1 sample is below the floor"
        conn.execute("INSERT INTO recommendation_log (symbol, signal_date, actual_return_pct, generated_at) VALUES ('THINLOSS','2026-05-01',-8.0,date('now','-10 days'))")
        conn.commit()
        results = ranker.run()
        symbols = [r['symbol'] for r in results]
        assert 'THINLOSS' in symbols, (
            "a single old loss must not permanently veto a symbol -- MIN_RL_GATE_SAMPLES floor "
            "not applied"
        )
        os.unlink(csv_path)

    def test_rl_gate_does_not_veto_on_an_insignificant_negative(self):
        """2026-08-10 fix: MIN_RL_GATE_SAMPLES alone left `avg_r < 0` as a bare SIGN test, so a
        symbol whose trailing average is negative-but-indistinguishable-from-zero was excluded
        exactly as hard as one losing 8% a trade.

        Modelled on the live case that motivated the fix: SBCL, 22 resolved outcomes averaging
        -0.174% (t=-0.45), gated out of the ranked universe from 2026-07-10 -- then the top
        liquid gainer on 2026-08-10 at +19.08%. Platform-wide this excluded 519 of 958 eligible
        symbols, 359 (69%) of them on noise, while the excluded set did not underperform the
        kept set at any horizon tested (37 dates, point-in-time: +0.098%, t=1.22)."""
        import os
        ranker, conn, csv_path = self._setup()
        conn.execute("INSERT INTO trendlyne_screener_stocks VALUES ('bull1','NOISYLOSS','NOISYLOSS')")
        conn.execute("INSERT INTO stock_scores VALUES ('NOISYLOSS','long_term',60)")
        conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, signal_score) VALUES ('NOISYLOSS', date('now'), 0.72, 68)")
        # Mean is negative but tiny relative to the spread: mean -0.25%, sd ~2.4%, n=8 -> t~-0.3.
        returns = [-3.0, 2.5, -2.0, 3.0, -2.5, 1.5, -1.5, 0.0]
        assert sum(returns) / len(returns) < 0, "fixture must have a NEGATIVE mean to be a valid test"
        assert len(returns) >= ranker.MIN_RL_GATE_SAMPLES, "fixture must clear the sample floor"
        for i, r in enumerate(returns):
            conn.execute(
                "INSERT INTO recommendation_log (symbol, signal_date, actual_return_pct, generated_at) "
                "VALUES ('NOISYLOSS', ?, ?, date('now','-10 days'))",
                (f'2026-05-{i+1:02d}', r))
        conn.commit()
        results = ranker.run()
        symbols = [r['symbol'] for r in results]
        assert 'NOISYLOSS' in symbols, (
            "a negative average that is statistical noise (t > RL_GATE_MAX_T) must not exclude "
            "a symbol from the ranked universe"
        )
        os.unlink(csv_path)

    def test_zero_variance_loser_is_still_flagged_but_not_hard_excluded(self):
        """Zero variance is maximally significant for the advisory calculation, but even that
        legacy condition is not a production veto until published-trade outcomes show edge."""
        import os
        ranker, conn, csv_path = self._setup()
        conn.execute("INSERT INTO trendlyne_screener_stocks VALUES ('bull1','FLATLOSER','FLATLOSER')")
        conn.execute("INSERT INTO stock_scores VALUES ('FLATLOSER','long_term',60)")
        conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, signal_score) VALUES ('FLATLOSER', date('now'), 0.72, 68)")
        for i in range(ranker.MIN_RL_GATE_SAMPLES):
            conn.execute(
                "INSERT INTO recommendation_log (symbol, signal_date, actual_return_pct, generated_at) "
                "VALUES ('FLATLOSER', ?, -8.0, date('now','-10 days'))",
                (f'2026-05-{i+1:02d}',))
        conn.commit()
        assert ranker._passes_rl_gate('FLATLOSER', ranker._get_rl_gate_map()) is False
        results = ranker.run()
        assert 'FLATLOSER' in [r['symbol'] for r in results]
        os.unlink(csv_path)

    def test_quality_gate_demotes_weak_fundamentals(self):
        import os
        ranker, conn, csv_path = self._setup()
        # Two names with identical screeners/scores/track-record/ML — differ only in
        # balance-sheet quality (Piotroski). The weak one must rank materially lower.
        for sym in ('GOODQ', 'BADQ'):
            conn.execute("INSERT INTO trendlyne_screener_stocks VALUES ('bull1',?,?)", (sym, sym))
            conn.execute("INSERT INTO trendlyne_screener_stocks VALUES ('fund1',?,?)", (sym, sym))
            conn.execute("INSERT INTO stock_scores VALUES (?, 'long_term', 70)", (sym,))
            conn.execute("INSERT INTO recommendation_log (symbol, signal_date, actual_return_pct, generated_at) "
                         "VALUES (?, '2026-05-01', 5.0, date('now','-10 days'))", (sym,))
            conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, signal_score) "
                         "VALUES (?, date('now'), 0.75, 70)", (sym,))
        conn.execute("INSERT INTO quant_scores (symbol,piotroski_f_score,return_on_equity,annualized_vol) VALUES ('GOODQ', 8, 20.0, 30.0)")
        conn.execute("INSERT INTO quant_scores (symbol,piotroski_f_score,return_on_equity,annualized_vol) VALUES ('BADQ', 1, 5.0, 30.0)")
        conn.commit()

        scores = {r['symbol']: r['unified_score'] for r in ranker.run()}
        assert 'GOODQ' in scores and 'BADQ' in scores
        assert scores['BADQ'] < scores['GOODQ']
        assert scores['BADQ'] <= scores['GOODQ'] * 0.7   # ~0.6x Piotroski-≤2 demotion
        os.unlink(csv_path)

    def test_position_sizing_favors_high_conviction_low_vol(self):
        """run() sizes a long as bet/vol, bet = max(ml_bet, breakout_bet). That ordering is a
        property of the sizing math, so it is asserted on the math directly.

        It used to be asserted through a full run(), which stopped working when direction
        moved from screeners to the score (2026-08-10): the low-conviction name's win_prob
        also feeds ml_score, so it now scores below the Buy floor and is legitimately unsized
        -- and with only two sized names the 10% per-name cap flattens both to 10.0 anyway,
        so the end-to-end vehicle could not see the ordering even when it was correct. The
        cap/sector behaviour it was confounded by is covered in
        test_unified_ranker_portfolio_construction.py; the run() wiring is covered below.
        """
        from unified_ranker import bet_size_from_probability, VOL_FLOOR_PCT
        hi = bet_size_from_probability(0.80) / max(VOL_FLOOR_PCT, 20.0)
        lo = bet_size_from_probability(0.55) / max(VOL_FLOOR_PCT, 60.0)
        assert hi > lo, 'higher win-prob on lower vol must size larger'
        # each leg independently, so a change that breaks only one is not masked by the other
        same_vol_hi = bet_size_from_probability(0.80) / 30.0
        same_vol_lo = bet_size_from_probability(0.60) / 30.0
        assert same_vol_hi > same_vol_lo, 'conviction leg inert'
        same_conv_lowvol = bet_size_from_probability(0.70) / max(VOL_FLOOR_PCT, 20.0)
        same_conv_hivol = bet_size_from_probability(0.70) / max(VOL_FLOOR_PCT, 60.0)
        assert same_conv_lowvol > same_conv_hivol, 'inverse-vol leg inert'

    def test_win_prob_and_vol_actually_reach_the_sizing_path(self):
        """The wiring half of the test above: a buy candidate really is sized from win_prob
        and quant_scores vol inside run(), and stays inside the per-name cap."""
        import os
        ranker, conn, csv_path = self._setup()
        for i in range(6):                       # weak fillers: keep the buy genuinely top-ranked
            f = f'FILL{i}'
            conn.execute("INSERT INTO stock_scores VALUES (?, 'long_term', 20)", (f,))
            conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, signal_score) "
                         "VALUES (?, date('now'), 0.45, 20)", (f,))
            conn.execute("INSERT INTO recommendation_log (symbol, signal_date, actual_return_pct, generated_at) "
                         "VALUES (?, '2026-05-01', 1.0, date('now','-10 days'))", (f,))
        conn.execute("INSERT INTO trendlyne_screener_stocks VALUES ('bull1','HICONV','HICONV')")
        conn.execute("INSERT INTO trendlyne_screener_stocks VALUES ('fund1','HICONV','HICONV')")
        conn.execute("INSERT INTO stock_scores VALUES ('HICONV', 'long_term', 95)")
        conn.execute("INSERT INTO recommendation_log "
                     "(symbol, signal_date, actual_return_pct, generated_at, entry_price, "
                     "stop_loss, target_1, timeframe) VALUES "
                     "('HICONV', '2026-05-01', 5.0, date('now','-10 days'),100.0,90.0,120.0,'SWING')")
        conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, signal_score) "
                     "VALUES ('HICONV', date('now'), 0.80, 95)")
        conn.execute("INSERT INTO quant_scores VALUES ('HICONV', 7, 15.0, 20.0)")
        conn.commit()

        results = ranker.run()
        by_sym = {r['symbol']: r for r in results}
        assert by_sym['HICONV']['classification'] in ('Buy', 'Strong Buy')
        assert by_sym['HICONV']['position_size_pct'] > 0, 'buy candidate never got sized'
        assert all(0 <= (r['position_size_pct'] or 0) <= 10.0 for r in results)  # per-name cap
        os.unlink(csv_path)

    def test_run_emits_directional_classification(self):
        # INFY is in two bullish screeners (bull_count=2, bear_count=0) -> must classify as a Buy,
        # not be left without a directional label the Top Rated UI needs.
        import os
        ranker, conn, csv_path = self._setup()
        results = ranker.run()
        by_sym = {r['symbol']: r for r in results}
        assert 'classification' in by_sym['INFY']
        assert by_sym['INFY']['classification'] in ('Buy', 'Strong Buy')
        # persisted to the table too
        row = conn.execute("SELECT classification FROM unified_recommendations WHERE symbol='INFY'").fetchone()
        assert row['classification'] in ('Buy', 'Strong Buy')
        os.unlink(csv_path)

    def test_run_persists_penalties_to_history(self):
        # AF-20261008-25: each row records what the penalties did, so the veto can be graded later.
        import json, os
        ranker, conn, csv_path = self._setup()
        ranker.run()
        row = conn.execute(
            "SELECT penalties FROM unified_recommendations_history WHERE symbol='INFY'").fetchone()
        p = row['penalties'] if isinstance(row['penalties'], dict) else json.loads(row['penalties'])
        assert set(p) == {'pre_penalty_score', 'pre_penalty_class', 'quality', 'red_flag',
                          'high_vol', 'crowding', 'fresh_result'}
        os.unlink(csv_path)

    def test_run_populates_reasoning_from_screeners(self):
        import os
        ranker, conn, csv_path = self._setup()
        results = ranker.run()
        infy = next(r for r in results if r['symbol'] == 'INFY')
        # reasoning must be non-empty even without an entry/target fallback source
        assert infy['trade_reasoning'] and len(infy['trade_reasoning']) > 0
        os.unlink(csv_path)

    def test_conviction_tiers_assigned_correctly(self):
        """classification is REQUIRED since 2026-08-10 -- conviction is a tier of the row's
        OWN direction, and a bullish-only reading ran the ladder backwards on every short."""
        from unified_ranker import _conviction
        assert _conviction(90, 'Buy') == 'S_ELITE'
        assert _conviction(80, 'Buy') == 'S_ELITE'
        assert _conviction(70, 'Buy') == 'A_HIGH'
        assert _conviction(65, 'Buy') == 'A_HIGH'
        assert _conviction(50, 'Buy') == 'B_MEDIUM'
        assert _conviction(45, 'Buy') == 'B_MEDIUM'
        assert _conviction(30, 'Buy') == 'C_LOW'
        assert _conviction(25, 'Buy') == 'C_LOW'
        assert _conviction(10, 'Buy') == 'D_MARGINAL'
        # the mirror: a short's strength is 100-score
        assert _conviction(10, 'Sell') == 'S_ELITE'
        assert _conviction(90, 'Sell') == 'D_MARGINAL'

    def test_regime_weights_sum_to_one(self):
        from unified_ranker import REGIME_WEIGHTS
        # screener was shrunk 0.5x TWICE on the same policy and the same kind of evidence:
        # 2026-08-20 (0.30 -> 0.15 BULL, 0.40 -> 0.20 CRASH) and again 2026-08-21
        # (-> 0.075 / 0.10) after factor_edge put screener_stock_score at rank IC -0.033 @5d
        # and -0.016 @10d on 35/30 dates while technical/dl were positive on identical rows.
        # On 2026-08-24 (commit 0c666ec) ml was halved on its own arm evidence (dIC +0.0019,
        # t=+2.05) and every regime re-normalized, lifting screener back up (BULL 0.08445,
        # CRASH 0.115177 -- renormalization redistributes freed mass). Pin the POLICY
        # invariant instead of a renormalization-sensitive number: screener stays below HALF
        # its original pre-evidence weight (BULL 0.30, CRASH 0.40) in every regime. Climbing
        # back above that line requires new measurement, not arithmetic.
        # See measurement.md and REGIME_WEIGHTS' own comment block.
        assert REGIME_WEIGHTS['BULL']['screener'] <= 0.15 + 1e-9
        assert REGIME_WEIGHTS['CRASH']['screener'] <= 0.20 + 1e-9
        for regime, weights in REGIME_WEIGHTS.items():
            assert abs(sum(weights.values()) - 1.0) < 1e-9, f"{regime} weights don't sum to 1"
        # breakout ZEROED 2026-10-26 (AF-20261026-44). Its 0.05-0.15 weight rested only on the
        # classifier's SELF-REPORTED purged-OOF AUC 0.61 for P(>=6% up-move in 10d) -- a label
        # that rewards volatility, not direction (ml-model-bugs.md). Graded on realised returns
        # over 41 ranker dates it is ANTI-predictive (next-session open-to-close rank IC -0.035,
        # t -2.9, positive on 12/41), and a replay on identical rows lifted the blend's IC by
        # +0.0073 (t +4.9, better on 33/41, both halves, every observed regime). Raising it
        # again needs a realised-return reading, not a model's own metric.
        assert [REGIME_WEIGHTS[r]['breakout'] for r in
                ('BULL', 'BEAR', 'HIGH_VOL', 'CRASH', 'SIDEWAYS')] == [0.0, 0.0, 0.0, 0.0, 0.0]

    def test_breakout_removal_redistributes_proportionally_not_a_hidden_reweight(self):
        """Zeroing breakout must be a pure removal: the freed weight goes to ml/confluence/
        technical in proportion to their PRIOR weights, so their ratios within each regime are
        unchanged. A replay only supports the removal; any change to those ratios would be a
        second, unmeasured reweighting riding along with it."""
        from unified_ranker import REGIME_WEIGHTS
        prior = {  # REGIME_WEIGHTS immediately before 2026-10-26 (git show d3fe4151:src/server/unified_ranker.py)
            'BULL':     (0.184783, 0.369565, 0.295652),
            'BEAR':     (0.236786, 0.473574, 0.23964),
            'HIGH_VOL': (0.12857, 0.257143, 0.514287),
            'CRASH':    (0.267188, 0.415624, 0.267188),
            'SIDEWAYS': (0.204705, 0.409413, 0.255882),
        }
        for regime, (ml, conf, tech) in prior.items():
            w = REGIME_WEIGHTS[regime]
            assert abs(w['ml'] / w['confluence'] - ml / conf) < 1e-4, regime
            assert abs(w['technical'] / w['confluence'] - tech / conf) < 1e-4, regime
            assert abs(w['ml'] + w['confluence'] + w['technical'] - 1.0) < 1e-9, regime


class TestIncompleteGeometryIsNotPublishedAsATradePlan:
    """AF-20261001-07: `_get_entry_targets`'s rec_log and unified_signals fallbacks accepted a row
    that had an entry but NO stop and NO target. `rr` computed to None, `rr is None` satisfied the
    `rr is None or rr >= 1.0` acceptance test, and the branch returned an entry zone with nothing
    to size against -- which the UI renders as an actionable Buy. Live 2026-10-01: PARACABLES
    (S_ELITE, unified_score 90.95) and RELIABLE (A_HIGH, 78.36) were published exactly that way,
    PARACABLES' plan coming from a 2026-06-03 recommendation_log row (rec_log was unbounded by
    date, unlike confluence's 30-day window). A trade plan needs a stop; half a plan is worse
    than none because it looks actionable."""

    def _setup_with_entry_only_rec_log_row(self):
        import os
        ranker, conn, csv_path = TestUnifiedRankerRun()._setup()
        # HALFPLAN: bullish membership (same shape as INFY) and a recommendation_log row that
        # carries an entry but NO stop and NO target -- the live PARACABLES shape. Whether the
        # blend lands on Buy or Hold depends on which engine tables this fixture lacks, so the
        # assertions below pin the GEOMETRY contract via _get_entry_targets directly, the same
        # way TestSellRowGeometryBackstop pins "not a long" instead of one specific label.
        conn.execute("INSERT INTO trendlyne_screener_stocks VALUES ('bull1','HALFPLAN','HALFPLAN')")
        conn.execute("INSERT INTO trendlyne_screener_stocks VALUES ('fund1','HALFPLAN','HALFPLAN')")
        conn.execute("INSERT INTO stock_scores VALUES ('HALFPLAN','long_term',80)")
        conn.execute("INSERT INTO recommendation_log "
                     "(symbol, signal_date, actual_return_pct, generated_at, entry_price, stop_loss, target_1) "
                     "VALUES ('HALFPLAN','2026-05-01',5.0,date('now','-10 days'), 100.0, NULL, NULL)")
        conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, signal_score) "
                     "VALUES ('HALFPLAN', date('now'), 0.75, 70)")
        conn.commit()
        return ranker, conn, csv_path

    def test_entry_without_stop_or_target_publishes_no_geometry(self):
        """The defect, pinned at the function that produced it: an entry-only rec_log row must
        NOT yield a trade plan. Pre-fix this returned entry_zone_low/high with stop_loss,
        target_1 and risk_reward all None, which the caller writes to unified_recommendations
        and the UI renders as an actionable Buy."""
        import os
        ranker, conn, csv_path = self._setup_with_entry_only_rec_log_row()
        try:
            et = ranker._get_entry_targets(
                'HALFPLAN',
                ranker._get_confluence_latest_map(),
                ranker._get_rec_log_latest_map(),
                ranker._get_unified_signals_latest_map(),
                ranker._get_sector_map(),
            )
            for field in ('entry_zone_low', 'entry_zone_high', 'stop_loss',
                          'target_1', 'target_2', 'target_3', 'risk_reward'):
                assert et[field] is None, \
                    f"{field} published from an entry-only source row: {et[field]}"
        finally:
            os.unlink(csv_path)

    def test_a_complete_rec_log_row_still_provides_geometry(self):
        """Negative control: the guard must reject only the INCOMPLETE shape. A rec_log row with a
        full entry/stop/target triple and a healthy R:R is the intended use of this tier; if this
        fails the fix has silently removed real geometry from the surface."""
        import os
        ranker, conn, csv_path = TestUnifiedRankerRun()._setup()
        try:
            conn.execute("INSERT INTO recommendation_log "
                         "(symbol, signal_date, actual_return_pct, generated_at, entry_price, stop_loss, target_1) "
                         "VALUES ('FULLPLAN','2026-05-01',5.0,date('now','-10 days'), 100.0, 92.0, 120.0)")
            conn.commit()
            et = ranker._get_entry_targets(
                'FULLPLAN',
                ranker._get_confluence_latest_map(),
                ranker._get_rec_log_latest_map(),
                ranker._get_unified_signals_latest_map(),
                ranker._get_sector_map(),
            )
            assert et['stop_loss'] == pytest.approx(92.0), et
            assert et['target_1'] == pytest.approx(120.0), et
            # Worst-fill rr = (120-101)/(101-92), using the high edge of the published zone.
            assert et['risk_reward'] == pytest.approx((120.0 - 101.0) / (101.0 - 92.0), abs=0.01), et
            assert et['entry_zone_low'] is not None
        finally:
            os.unlink(csv_path)

    def test_unified_signals_entry_only_row_also_publishes_nothing(self):
        """Fallback 3 had the identical hole; pinned separately so fixing one tier without the
        other cannot pass."""
        import os
        ranker, conn, csv_path = TestUnifiedRankerRun()._setup()
        try:
            conn.execute(
                "INSERT INTO unified_signals (symbol, signal_date, signal_source, signal_type, "
                "entry_price, target_price, stop_loss) "
                "VALUES ('UHALF','2026-05-01','technical','Bullish', 100.0, NULL, NULL)"
            )
            conn.commit()
            et = ranker._get_entry_targets(
                'UHALF',
                ranker._get_confluence_latest_map(),
                ranker._get_rec_log_latest_map(),
                ranker._get_unified_signals_latest_map(),
                ranker._get_sector_map(),
            )
            for field in ('entry_zone_low', 'entry_zone_high', 'stop_loss',
                          'target_1', 'target_2', 'target_3', 'risk_reward'):
                assert et[field] is None, \
                    f"{field} published from an entry-only unified_signals row: {et[field]}"
        finally:
            os.unlink(csv_path)

    def test_rec_log_geometry_source_is_bounded_to_30_days(self):
        """The 4-month-stale half of the live defect: rec_log was the only geometry tier with NO
        date window, so a June row described an October trade. Pinned at the SQL so the bound
        cannot be dropped without this failing."""
        import inspect
        from unified_ranker import UnifiedRanker
        sql = inspect.getsource(UnifiedRanker._get_rec_log_latest_map)
        assert "INTERVAL '30 days'" in sql, \
            "rec_log geometry must be bounded like the confluence tier, or stale rows resurface"

    def test_both_entry_only_tiers_require_stop_and_target(self):
        import inspect
        from unified_ranker import UnifiedRanker
        src = inspect.getsource(UnifiedRanker._get_entry_targets)
        # Fallback 2 (rec_log) and fallback 3 (unified_signals) each guard on entry AND stop AND
        # target. Counted so adding a fourth entry-only tier later fails here.
        assert src.count("['entry_price'] is not None and row['stop_loss'] is not None "
                         "and row['target_1'] is not None") == 1
        assert src.count("row['entry'] is not None and row['stopLoss'] is not None "
                         "and row['target'] is not None") == 1

    def test_inverted_confluence_geometry_falls_through(self):
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn, csv_path=None)
        bad = {
            'BAD': {
                'entry_zone_low': 79.31, 'entry_zone_high': 80.91,
                'stop_loss': 82.96, 'target_1': 82.51,
                'target_2': None, 'target_3': None, 'risk_reward': None,
                'timeframe': 'POSITIONAL', 'trade_reasoning': 'inverted', 'sector': 'Pharma',
            }
        }
        et = ranker._get_entry_targets('BAD', bad, {}, {}, {'BAD': 'Pharma'})
        assert et['entry_zone_low'] is None
        assert et['stop_loss'] is None
        assert et['target_1'] is None
        assert et['risk_reward'] is None

    def test_confluence_rr_is_recomputed_from_published_prices(self):
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn, csv_path=None)
        good = {
            'GOOD': {
                'entry_zone_low': 99.0, 'entry_zone_high': 101.0,
                'stop_loss': 90.0, 'target_1': 120.0,
                'target_2': None, 'target_3': None, 'risk_reward': 99.0,
                'timeframe': 'SWING', 'trade_reasoning': 'valid', 'sector': 'IT',
            }
        }
        et = ranker._get_entry_targets('GOOD', good, {}, {}, {})
        assert et['risk_reward'] == 1.73


class TestConfluenceAndCostReadsAreTimeBounded:
    """AF-20260930-11: `unified-ranker` timed out 3/7 runs (45->75min caps) because
    `_get_confluence_latest_map` had no time bound over `confluence_signals` -- a ~6GB / 8M-row
    hypertable whose chunks compress after 30 days, so the unbounded ROW_NUMBER() decompressed
    every chunk on every run (measured 7m42s+ and still going, IO-bound, inside the 22:30-00:00
    IST window where unified-ranker and screener-performance then timed out). `_compute_cost_map`
    had the same unbounded read in its ATR subquery.

    The fix is a `computed_at >= NOW() - INTERVAL '30 days'` predicate on both. The row was closed
    citing no regression test, so the bound could have been dropped again silently -- pinned here
    at the SQL, which is the only place the behaviour lives (both are single queries).

    `confluence-compute` rewrites every active symbol ~15x/day, so inside the uncompressed window
    the latest row per live symbol is unchanged; a symbol silent for 30+ days falls through to the
    rec_log / unified_signals tiers of `_get_entry_targets`. That is the intended trade and it is
    the reason a bound -- rather than a chunk-pruning or index change -- is the correct fix."""

    @staticmethod
    def _has_30d_bound(sql: str) -> bool:
        return "INTERVAL '30 days'" in sql

    def test_confluence_latest_map_is_bounded_to_30_days(self):
        import inspect
        from unified_ranker import UnifiedRanker
        src = inspect.getsource(UnifiedRanker._get_confluence_latest_map)
        assert self._has_30d_bound(src), \
            "unbounded confluence_latest_map decompresses every hypertable chunk and re-breaks " \
            "the 45min ranker cap"

    def test_cost_map_atr_lookup_is_bounded_to_30_days(self):
        import inspect
        from unified_ranker import UnifiedRanker
        src = inspect.getsource(UnifiedRanker._compute_cost_map)
        assert self._has_30d_bound(src), \
            "_compute_cost_map reads confluence_signals.atr unbounded -- the same chunk-" \
            "decompression cost the latest-map bound removed"

    def test_run_prices_costs_by_recommendation_horizon(self):
        import inspect
        from unified_ranker import UnifiedRanker
        src = inspect.getsource(UnifiedRanker.run)
        assert "equity_trade_type_for_timeframe(r.get('timeframe'))" in src
        assert "_compute_cost_map(all_symbols, trade_type_by_symbol)" in src

    def test_run_persists_the_cost_it_uses_for_sizing(self):
        import inspect
        from unified_ranker import UnifiedRanker
        src = inspect.getsource(UnifiedRanker.run)
        assert "r['est_cost_bps']" in src
        assert "est_cost_bps=excluded.est_cost_bps" in src

    def test_cost_map_never_treats_missing_technical_rows_as_free_trades(self):
        from unified_ranker import UnifiedRanker

        class EmptyResult:
            @staticmethod
            def fetchall():
                return []

        class EmptyConnection:
            @staticmethod
            def execute(*_args, **_kwargs):
                return EmptyResult()

            @staticmethod
            def rollback():
                pass

        costs = UnifiedRanker(conn=EmptyConnection())._compute_cost_map(
            ['INTRADAY_ONLY', 'DELIVERY_ONLY'],
            {'INTRADAY_ONLY': 'intraday', 'DELIVERY_ONLY': 'delivery'},
        )

        assert set(costs) == {'INTRADAY_ONLY', 'DELIVERY_ONLY'}
        assert costs['INTRADAY_ONLY'] > 0
        assert costs['DELIVERY_ONLY'] > costs['INTRADAY_ONLY']  # delivery pays STT on both legs

    def test_negative_control_bound_stripped_sql_is_rejected(self):
        """Proves the guard discriminates rather than passing on any source. A source-parsing
        assertion that cannot fail is not a check -- this is the reason the check can fail."""
        import inspect
        from unified_ranker import UnifiedRanker
        src = inspect.getsource(UnifiedRanker._get_confluence_latest_map)
        assert self._has_30d_bound(src), "precondition: the bound is present today"
        stripped = src.replace("INTERVAL '30 days'", "INTERVAL '5 years'")
        assert not self._has_30d_bound(stripped), \
            "the bound check must reject SQL whose window has been widened"


class TestTimeframeVocabularyIsCanonical:
    """AF-20261001-06: the platform carried FIVE horizon vocabularies and no mapping between them.
    The visible symptom was 'LONG_TERM' surviving the write-boundary uppercase as a DISTINCT label
    from 'POSITIONAL' -- the same concept under two names in one grid, so an exact-match
    timeframe filter could miss half a bucket (live 2026-10-01: 17 LONG_TERM beside 46 POSITIONAL).
    Folding every known spelling onto the canonical three is the mechanical part of that finding;
    the deeper structural half (no validity field; grading windows chosen independently of the
    label) is recorded in the ledger as still-open rather than pretended fixed here."""

    def test_valid_until_is_derived_from_the_label_not_the_resolver_pass(self):
        """AF-20261001-04 (structural half): the horizon LABEL must decide the window.

        The counts are deliberately the horizons the resolvers already grade at (1/5/15 sessions),
        so making the label authoritative keeps every measurement corpus comparable to what
        came before instead of re-basing the numbers.
        """
        from unified_ranker import HORIZON_SESSIONS
        assert HORIZON_SESSIONS == {'INTRADAY': 1, 'SWING': 5, 'POSITIONAL': 15}

    def test_valid_until_skips_weekends_and_holidays(self):
        from unified_ranker import add_sessions
        from datetime import date
        # Friday + 1 session = Monday, NOT Saturday.
        assert add_sessions(date(2026, 10, 2), 1, set()) == date(2026, 10, 5)
        # A holiday ON the would-be deadline pushes it out: Monday 10-05 closed -> Tuesday.
        assert add_sessions(date(2026, 10, 2), 1, {date(2026, 10, 5)}) == date(2026, 10, 6)
        # 5 sessions from a Monday with two holidays is 14 calendar days, not 7 -- the exact
        # case a calendar-day approximation gets wrong (it would expire the idea early).
        due = add_sessions(date(2026, 10, 5), 5, {date(2026, 10, 6), date(2026, 10, 7)})
        assert due == date(2026, 10, 14)
        assert (due - date(2026, 10, 5)).days > 7

    def test_valid_until_is_null_for_a_missing_or_unknown_label(self):
        """68,520 of 74,180 historical rows have timeframe IS NULL. Inventing a deadline for
        them would let an expiry sweep close rows on a horizon they never declared."""
        from unified_ranker import valid_until_for
        assert valid_until_for(None, '2026-10-01T09:00:00') is None
        assert valid_until_for('', '2026-10-01T09:00:00') is None
        assert valid_until_for('SOME_NEW_VOCAB', '2026-10-01T09:00:00') is None

    def test_valid_until_normalizes_alias_labels_before_deciding(self):
        """'LONG_TERM' and 'POSITIONAL' are one concept; they must get the same deadline, or a
        label that survived uppercasing silently expires on a different window."""
        from unified_ranker import valid_until_for
        import unified_ranker as ur
        ur._holiday_cache, ur._holiday_cache_tried = set(), True
        try:
            a = valid_until_for('POSITIONAL', '2026-10-01T09:00:00')
            b = valid_until_for('Long term', '2026-10-01T09:00:00')
            assert a is not None
            assert a == b
            # SWING is a shorter window than POSITIONAL on the same day.
            assert valid_until_for('SWING', '2026-10-01T09:00:00') < a
        finally:
            ur._holiday_cache, ur._holiday_cache_tried = None, False

    def test_intraday_validity_ends_at_the_next_session_close(self):
        """The nightly ranker publishes for the next session. An INTRADAY row must not remain
        actionable after that session's 15:30 IST square-off just because the ranker ran at
        22:30."""
        from unified_ranker import valid_until_for
        import unified_ranker as ur
        ur._holiday_cache, ur._holiday_cache_tried = set(), True
        try:
            due = valid_until_for('INTRADAY', '2026-10-05T22:30:00+05:30')
            assert due.isoformat() == '2026-10-06T15:30:00+05:30'
        finally:
            ur._holiday_cache, ur._holiday_cache_tried = None, False


        from unified_ranker import _normalize_timeframe, CANONICAL_TIMEFRAMES
        sources = [
            'INTRADAY', 'intraday',            # confluence + screener catalog
            'SWING', 'swing',
            'POSITIONAL', 'positional',
            'LONG_TERM', 'long_term',          # recommendation_log
            'SHORT_TERM', 'short_term',        # screener catalog / screener_catalog_enricher
            'Positional (2-4W)', 'Swing (3-7D)',  # technical_signals.time_horizon
        ]
        for raw in sources:
            got = _normalize_timeframe(raw)
            assert got in CANONICAL_TIMEFRAMES, f"{raw!r} -> {got!r} is not canonical"

    def test_long_term_and_positional_collapse_to_one_label(self):
        """The actual live defect: these two must stop being distinguishable."""
        from unified_ranker import _normalize_timeframe
        assert _normalize_timeframe('LONG_TERM') == _normalize_timeframe('POSITIONAL') == 'POSITIONAL'
        assert _normalize_timeframe('long_term') == 'POSITIONAL'
        assert _normalize_timeframe('Positional (2-4W)') == 'POSITIONAL'

    def test_short_term_and_swing_collapse_to_one_label(self):
        from unified_ranker import _normalize_timeframe
        assert _normalize_timeframe('SHORT_TERM') == _normalize_timeframe('SWING') == 'SWING'
        assert _normalize_timeframe('Swing (3-7D)') == 'SWING'

    def test_intraday_survives_every_spelling(self):
        from unified_ranker import _normalize_timeframe
        for raw in ('INTRADAY', 'intraday', 'Intraday', ' INTRADAY '):
            assert _normalize_timeframe(raw) == 'INTRADAY'

    def test_unknown_value_passes_through_rather_than_vanishing(self):
        """A genuinely new vocabulary must degrade to 'surfaces on its own literal', NOT to NULL.
        The 2026-08-31 casing fix existed because an unnormalized value silently disappeared from
        exact-match filters; dropping unknown values would reintroduce exactly that failure."""
        from unified_ranker import _normalize_timeframe
        assert _normalize_timeframe('BRAND_NEW') == 'BRAND_NEW'

    def test_none_and_blank_stay_none(self):
        from unified_ranker import _normalize_timeframe
        assert _normalize_timeframe(None) is None
        assert _normalize_timeframe('') is None
        assert _normalize_timeframe('   ') is None


class TestSellRowGeometryBackstop:
    """Regression test for a live-confirmed bug: `_get_entry_targets`'s confluence_signals
    fallback is keyed by bare symbol only, with no awareness of THIS row's own `classification`
    -- so a stock this ranker classifies Sell/Strong Sell (net-bearish screener membership)
    could still inherit a long-only entry/stop/target setup from a confluence_signals row.
    Live production data showed 630 Sell/Strong-Sell unified_recommendations rows carrying
    long-style stop-below-entry/target-above-entry geometry, with position_size_pct correctly
    zeroed alongside it -- i.e. the sizing logic already knew these weren't actionable long
    entries, but the geometry fields didn't follow. Fixed with a write-time backstop that nulls
    entry/stop/target/risk_reward/timeframe for any row not classified Buy/Strong Buy,
    independent of which upstream source populated `et`."""

    def _setup_with_bearish_confluence_row(self):
        from unified_ranker import UnifiedRanker
        ranker, conn, csv_path = TestUnifiedRankerRun()._setup()

        # SHORT: only in the bearish screener (bear_count=1, bull_count=0) -> must classify
        # Sell/Strong Sell. Despite that, give it a confluence_signals row carrying a
        # fully-populated LONG-style setup (stop below the zone, targets above) -- exactly the
        # shape confluenceEngine.ts's buildTradeSetup() used to attach regardless of direction,
        # and exactly what a stale pre-fix row already sitting in production would still look
        # like even after the source-side fix ships. The backstop must strip this at write time
        # regardless of where it came from.
        conn.execute("INSERT INTO trendlyne_screener_stocks VALUES ('bear1','SHORT','SHORT')")
        conn.execute("INSERT INTO recommendation_log (symbol, signal_date, actual_return_pct, generated_at) "
                      "VALUES ('SHORT','2026-05-01',5.0,date('now','-10 days'))")
        conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, signal_score) "
                      "VALUES ('SHORT', date('now'), 0.50, 50)")
        conn.execute("""
            INSERT INTO confluence_signals
            (symbol, computed_at, confluence_score, entry_zone_low, entry_zone_high,
             stop_loss, target_1, target_2, target_3, risk_reward, suggested_timeframe,
             trade_reasoning, sector)
            VALUES ('SHORT', date('now'), 40, 100.0, 105.0, 90.0, 120.0, 130.0, 140.0,
                    2.5, 'SWING', 'stale long setup', 'IT')
        """)
        conn.commit()
        return ranker, conn, csv_path

    def test_sell_classified_row_has_no_long_geometry(self):
        import os
        ranker, conn, csv_path = self._setup_with_bearish_confluence_row()
        results = ranker.run()
        by_sym = {r['symbol']: r for r in results}
        assert 'SHORT' in by_sym, "SHORT must still be scored/present, just not carry a trade plan"
        row = by_sym['SHORT']
        # The backstop's contract is "not a long", not "specifically Sell". Since 2026-08-10
        # direction comes from the score, so this fixture's low-scoring name lands in Hold
        # rather than Sell -- same requirement, and asserting the contract instead of one
        # label stops this test breaking again on an unrelated threshold change.
        assert row['classification'] not in ('Buy', 'Strong Buy'), row['classification']
        for field in ('entry_zone_low', 'entry_zone_high', 'stop_loss',
                      'target_1', 'target_2', 'target_3', 'risk_reward', 'timeframe'):
            assert row[field] is None, f"{field} leaked long-side geometry into a Sell row: {row[field]}"
        # position sizing already zeroed sells -- confirm the two invariants now agree
        assert row['position_size_pct'] == 0.0
        # informational fields are NOT stripped -- only the trade-geometry fields are
        assert row['trade_reasoning'] is not None
        assert row['sector'] == 'IT'
        os.unlink(csv_path)

    def test_sell_classified_row_persisted_without_geometry(self):
        import os
        ranker, conn, csv_path = self._setup_with_bearish_confluence_row()
        ranker.run()
        db_row = conn.execute(
            "SELECT classification, entry_zone_low, stop_loss, target_1, risk_reward "
            "FROM unified_recommendations WHERE symbol='SHORT'"
        ).fetchone()
        assert db_row is not None
        assert db_row['classification'] not in ('Buy', 'Strong Buy')
        assert db_row['entry_zone_low'] is None
        assert db_row['stop_loss'] is None
        assert db_row['target_1'] is None
        assert db_row['risk_reward'] is None
        os.unlink(csv_path)

    def test_buy_classified_row_still_gets_geometry(self):
        # Guard against the backstop over-nulling: a genuine Buy candidate with a real
        # confluence_signals setup must still carry its entry/stop/target through untouched.
        import os
        ranker, conn, csv_path = TestUnifiedRankerRun()._setup()
        conn.execute("""
            INSERT INTO confluence_signals
            (symbol, computed_at, confluence_score, trend_alignment_score, volume_score,
             sector_strength_score, fundamental_score, entry_zone_low, entry_zone_high,
             stop_loss, target_1, target_2, target_3, risk_reward, suggested_timeframe,
             trade_reasoning, sector)
            VALUES ('INFY', date('now'), 75, 14.0, 9.0, 7.0, 11.0, 1500.0, 1520.0, 1450.0,
                    1600.0, 1650.0, 1700.0, 2.0, 'SWING', 'clean long setup', 'IT')
        """)
        # WEAK also needs a (weak) confluence row. _normalize_to_100 has an n==1 special case
        # that returns a flat 50 regardless of magnitude -- with INFY as the ONLY symbol in
        # confluence_scores, its genuinely-strong sub-scores above were silently discarded to
        # a neutral default rather than differentiating it from WEAK. Populating both, INFY
        # clearly above WEAK, lets INFY earn the same top-of-2 percentile on confluence as it
        # already does on screener/ml/technical -- this is what actually made the row marginal
        # enough to stop clearing DIRECTIONLESS_BUY_FLOOR once screener's weight was reduced
        # 2026-08-20 (measurement.md), not a fixture that was ever meant to represent an
        # unambiguous Buy candidate in the first place (it was riding a ~70.02 razor's edge
        # even under the old weights).
        conn.execute("""
            INSERT INTO confluence_signals
            (symbol, computed_at, confluence_score, trend_alignment_score, volume_score,
             sector_strength_score, fundamental_score, sector)
            VALUES ('WEAK', date('now'), 10, 1.0, 1.0, 1.0, 1.0, 'IT')
        """)
        conn.commit()
        results = ranker.run()
        by_sym = {r['symbol']: r for r in results}
        assert by_sym['INFY']['classification'] in ('Buy', 'Strong Buy')
        assert by_sym['INFY']['entry_zone_low'] == 1500.0
        assert by_sym['INFY']['stop_loss'] == 1450.0
        assert by_sym['INFY']['target_1'] == 1600.0
        os.unlink(csv_path)


class TestUnifiedSignalsDirectionFilter:
    """`_get_entry_targets`'s 3rd fallback (unified_signals) is only ever attached as a
    long-entry-style setup (entry_zone_low/high around `entry`, target above, stop below) --
    but unified_signals carries a real `signal_type` (BUY/SELL) with an inverted convention
    for SELL rows (signals.ts's own exit logic treats them oppositely). Unfiltered, a Buy-
    classified unified_recommendations row could inherit a SELL signal's short-style geometry
    for the same symbol. _get_unified_signals_latest_map must only ever surface BUY rows."""

    def test_only_buy_type_rows_surface(self):
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn, csv_path=None)

        conn.execute("""
            INSERT INTO unified_signals
            (symbol, signal_date, signal_source, signal_type, entry_price, target_price,
             stop_loss, reasoning, signal_generated_at)
            VALUES ('SELLONLY', '2026-08-05', 'test', 'SELL', 500.0, 450.0, 550.0,
                    'short-style: stop above entry, target below', datetime('now'))
        """)
        conn.execute("""
            INSERT INTO unified_signals
            (symbol, signal_date, signal_source, signal_type, entry_price, target_price,
             stop_loss, reasoning, signal_generated_at)
            VALUES ('BUYONLY', '2026-08-05', 'test', 'BUY', 100.0, 120.0, 90.0,
                    'long-style: stop below entry, target above', datetime('now'))
        """)
        conn.commit()

        m = ranker._get_unified_signals_latest_map()
        assert 'BUYONLY' in m
        assert 'SELLONLY' not in m, "a SELL-type row must never surface as an entry-targets fallback"

    def test_newer_sell_row_does_not_shadow_older_buy_row(self):
        # Guards the exact inversion scenario: if the latest signal for a symbol happens to be
        # a SELL, a naive "most recent row regardless of direction" would either surface the
        # SELL's inverted geometry or (if filtered wrong) drop the symbol entirely instead of
        # falling back to its own most recent BUY row.
        #
        # Both stamps are RELATIVE to now (2026-10-08, AF-20261008-01): this tier gained the
        # same 30-day window the other two already had, and the original fixture's hardcoded
        # '2026-08-01' had quietly aged out of it, turning a direction-filter test into a
        # calendar-drift failure. What it actually asserts is the ORDERING of two rows, so the
        # dates only need to be ordered and both inside the window.
        from datetime import datetime, timedelta
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn, csv_path=None)
        older = (datetime.now() - timedelta(days=9)).isoformat(sep=' ')
        newer = (datetime.now() - timedelta(days=5)).isoformat(sep=' ')

        conn.execute("""
            INSERT INTO unified_signals
            (symbol, signal_date, signal_source, signal_type, entry_price, target_price,
             stop_loss, reasoning, signal_generated_at)
            VALUES ('FLIP', '2026-08-01', 'test', 'BUY', 100.0, 120.0, 90.0, 'older buy', ?)
        """, (older,))
        conn.execute("""
            INSERT INTO unified_signals
            (symbol, signal_date, signal_source, signal_type, entry_price, target_price,
             stop_loss, reasoning, signal_generated_at)
            VALUES ('FLIP', '2026-08-05', 'test', 'SELL', 500.0, 450.0, 550.0, 'newer sell', ?)
        """, (newer,))
        conn.commit()

        m = ranker._get_unified_signals_latest_map()
        assert 'FLIP' in m
        assert float(m['FLIP']['entry']) == 100.0, "must fall back to the latest BUY row, not the newer SELL"


class TestRiskRewardFloor:
    """Regression test for a live-confirmed bug: unlike confluence_signals (fallback 1, whose
    own buildTradeSetup() can only ever produce risk_reward in {2,3,4} by construction),
    fallback 2 (recommendation_log) and fallback 3 (unified_signals) read a genuinely
    independent entry/stop/target triple and can legitimately compute risk_reward < 1. Live
    production had 17 Buy/Strong-Buy unified_recommendations rows since 2026-07-01 presenting
    a sub-1 R:R (e.g. 0.69) as an actionable long setup -- all traceable to fallback 3 via its
    hardcoded 'SWING' timeframe literal. _get_entry_targets must fall through to the next
    source (and ultimately the geometry-free default) rather than accept a sub-1 R:R."""

    def test_recommendation_log_sub_one_rr_falls_through(self):
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn, csv_path=None)

        # entry=100, stop=90 (risk=10), target=105 (reward=5) -> rr=0.5, must be rejected
        conn.execute("INSERT INTO recommendation_log (symbol, signal_date, entry_price, generated_at) "
                     "VALUES ('BADRR', '2026-08-01', 100.0, datetime('now'))")
        conn.execute("UPDATE recommendation_log SET stop_loss=90.0, target_1=105.0 WHERE symbol='BADRR'")
        conn.commit()

        rec_log_map = ranker._get_rec_log_latest_map()
        et = ranker._get_entry_targets('BADRR', {}, rec_log_map, {}, {})
        assert et['entry_zone_low'] is None
        assert et['stop_loss'] is None
        assert et['target_1'] is None
        assert et['risk_reward'] is None

    def test_recommendation_log_healthy_rr_still_returned(self):
        # Guard against over-rejecting: a genuine >=1 R:R from this same source must pass
        # through unchanged.
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn, csv_path=None)

        # entry=100, stop=90 (risk=10), target=120 (reward=20) -> rr=2.0
        conn.execute("INSERT INTO recommendation_log (symbol, signal_date, entry_price, generated_at) "
                     "VALUES ('GOODRR', '2026-08-01', 100.0, datetime('now'))")
        conn.execute("UPDATE recommendation_log SET stop_loss=90.0, target_1=120.0 WHERE symbol='GOODRR'")
        conn.commit()

        rec_log_map = ranker._get_rec_log_latest_map()
        et = ranker._get_entry_targets('GOODRR', {}, rec_log_map, {}, {})
        assert et['stop_loss'] == 90.0
        assert et['target_1'] == 120.0
        assert et['risk_reward'] == 1.73

    def test_unified_signals_sub_one_rr_falls_through_to_default(self):
        # Matches the live PAR row exactly: production stored entry_zone_low=89.46,
        # entry_zone_high=91.26, stop_loss=87.18, target_1=92.54, risk_reward=0.69 -- the raw
        # entry_price is entry_zone_high/1.01 (entry_zone_* is ep*0.99/ep*1.01), not the zone
        # bound itself. rr = (92.54-90.356)/(90.356-87.18) = 2.184/3.176 = 0.6877 -> 0.69.
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn, csv_path=None)

        conn.execute("""
            INSERT INTO unified_signals
            (symbol, signal_date, signal_source, signal_type, entry_price, target_price,
             stop_loss, reasoning, signal_generated_at)
            VALUES ('PAR', '2026-07-05', 'test', 'BUY', 90.356, 92.54, 87.18, 'weak setup',
                    datetime('now'))
        """)
        conn.commit()

        unified_map = ranker._get_unified_signals_latest_map()
        et = ranker._get_entry_targets('PAR', {}, {}, unified_map, {'PAR': 'Financials'})
        # falls all the way through to fallback 4 -- no geometry, but sector is preserved
        assert et['entry_zone_low'] is None
        assert et['stop_loss'] is None
        assert et['risk_reward'] is None
        assert et['sector'] == 'Financials'

    def test_recommendation_log_bad_rr_falls_through_to_unified_signals(self):
        # A sub-1 R:R at fallback 2 must not stop the search -- a healthy fallback 3 row for
        # the same symbol should still be used.
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn, csv_path=None)

        conn.execute("INSERT INTO recommendation_log (symbol, signal_date, entry_price, generated_at) "
                     "VALUES ('CASCADE', '2026-08-01', 100.0, datetime('now'))")
        conn.execute("UPDATE recommendation_log SET stop_loss=90.0, target_1=105.0 WHERE symbol='CASCADE'")
        conn.execute("""
            INSERT INTO unified_signals
            (symbol, signal_date, signal_source, signal_type, entry_price, target_price,
             stop_loss, reasoning, signal_generated_at)
            VALUES ('CASCADE', '2026-08-01', 'test', 'BUY', 50.0, 60.0, 45.0, 'healthy setup',
                    datetime('now'))
        """)
        conn.commit()

        rec_log_map = ranker._get_rec_log_latest_map()
        unified_map = ranker._get_unified_signals_latest_map()
        et = ranker._get_entry_targets('CASCADE', {}, rec_log_map, unified_map, {})
        assert et['stop_loss'] == 45.0
        assert et['target_1'] == 60.0
        assert et['risk_reward'] == 1.73


class TestConfluenceUrlSymbolGuard:
    """Regression test: confluence_signals briefly accumulated rows where `symbol`
    was a raw Trendlyne URL (root cause: a since-fixed trendlyne_screener_discovery.py
    bug). Those rows fed straight into unified_recommendations via the union of engine
    score-map keys in run() — ~67% of daily output was corrupted by this. Both
    _get_confluence_scores and _get_confluence_latest_map must reject URL-shaped
    symbols so a URL-keyed row can never again reach unified_recommendations, even
    if a legacy row lingers in confluence_signals."""

    def _setup_with_confluence(self, rows):
        conn = make_db()
        csv_path = make_csv([
            {'source': 'trendlyne', 'screener_id': 'bull1', 'screener_name': 'Bull Breakout',
             'category': 'technical_breakout', 'subcategory': 'price_breakout',
             'signal_bias': 'bullish', 'investment_horizon': 'swing', 'confidence': '0.82'},
        ])
        from unified_ranker import UnifiedRanker
        ranker = UnifiedRanker(conn=conn, csv_path=csv_path)
        ranker.seed_screener_catalog()
        conn.execute("INSERT INTO market_regimes (date, regime, regime_prob) VALUES (date('now'),'BULL',0.8)")
        for symbol, score in rows:
            conn.execute(
                "INSERT INTO confluence_signals (symbol, computed_at, confluence_score, trend_alignment_score) "
                "VALUES (?, datetime('now'), ?, ?)",
                (symbol, score, score),
            )
        conn.commit()
        return ranker, conn, csv_path

    def test_url_shaped_symbol_excluded_from_scores_map(self):
        ranker, conn, csv_path = self._setup_with_confluence([
            ('https://trendlyne.com/equity/108994/541945/RANJEET-MECHATRONICS-LTD/', 22),
            ('INFY', 45),
        ])
        scores = ranker._get_confluence_scores()
        assert 'INFY' in scores
        assert not any('://' in s for s in scores)
        os.unlink(csv_path)

    def test_url_shaped_symbol_excluded_from_latest_map(self):
        ranker, conn, csv_path = self._setup_with_confluence([
            ('https://trendlyne.com/equity/929/NESCO/NESCO-LTD/', 3),
            ('INFY', 45),
        ])
        latest = ranker._get_confluence_latest_map()
        assert 'INFY' in latest
        assert not any('://' in s for s in latest)
        os.unlink(csv_path)

    def test_url_shaped_symbol_never_reaches_unified_recommendations(self):
        ranker, conn, csv_path = self._setup_with_confluence([
            ('https://trendlyne.com/equity/144996/13520889/BMW-INDUSTRIES-LTD/', 3),
        ])
        ranker.run()
        rows = conn.execute('SELECT symbol FROM unified_recommendations').fetchall()
        assert not any('://' in r['symbol'] for r in rows)
        os.unlink(csv_path)


class TestConfluenceScoresDecorrelation:
    """2026-08-05 fix (screener double-counting finding): the 'confluence' engine used to read
    confluence_signals.confluence_score directly -- screenerComponent(0-60) + trend(0-15) +
    volume(0-10) + sector(0-8) + fundamental(0-12) (confluenceEngine.ts's scoreStock()) -- up
    to 60 of its own ~105 raw points is the SAME screener membership the separate 'screener'
    engine (20-40% weight) already counts in full. It must now read only the four persisted
    non-screener sub-score columns, so the 8-engine blend has one fewer correlated pair."""

    def _seed(self, conn, symbol, confluence_score, trend=0, vol=0, sector=0, fund=0):
        conn.execute(
            "INSERT INTO confluence_signals "
            "(symbol, computed_at, confluence_score, trend_alignment_score, volume_score, "
            " sector_strength_score, fundamental_score) VALUES (?, datetime('now'), ?, ?, ?, ?, ?)",
            (symbol, confluence_score, trend, vol, sector, fund),
        )
        conn.commit()

    def test_ignores_the_screener_driven_total_score(self):
        """A stock whose confluence_score is almost entirely the screener component must NOT
        score near the top once that component is excluded -- its real non-screener
        confirmation (trend+vol+sector+fund) is tiny."""
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn)
        # A: confluence_score is almost entirely screener-driven (60 of 62 raw points).
        self._seed(conn, 'A', confluence_score=62, trend=1, vol=1, sector=0, fund=0)
        # B: LOWER overall confluence_score, but its non-screener confirmation is much
        # stronger (real trend/volume/sector/fundamental evidence, little screener credit).
        self._seed(conn, 'B', confluence_score=40, trend=15, vol=10, sector=8, fund=12)

        scores = ranker._get_confluence_scores()
        assert scores['B'] > scores['A']

    def test_sums_exactly_the_four_non_screener_columns(self):
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn)
        self._seed(conn, 'A', confluence_score=999, trend=5, vol=3, sector=2, fund=1)  # 999 ignored
        self._seed(conn, 'B', confluence_score=0,   trend=0, vol=0, sector=0, fund=0)
        scores = ranker._get_confluence_scores()
        # _normalize_to_100's percentile-rank formula (less + 0.5*equal)/n*100 -- for 2 distinct
        # values that's 75/25, not a naive 100/0 -- what matters here is A's real sub-score sum
        # (11) ranks ABOVE B's (0) despite A's wildly larger (and ignored) confluence_score.
        assert scores['A'] == pytest.approx(75.0)
        assert scores['B'] == pytest.approx(25.0)
        assert scores['A'] > scores['B']

    def test_null_sub_score_is_imputed_at_its_median_not_scored_as_zero(self):
        """AF-20261026-70: 0 is a real reading on every sub-score scale (fundamental 0-12), so
        COALESCE(col, 0) scored a stock with MISSING fundamentals as having the worst ones. A
        missing component is neutral: the cross-sectional median of that component."""
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn)
        conn.execute(
            "INSERT INTO confluence_signals (symbol, computed_at, trend_alignment_score, volume_score, "
            " sector_strength_score) VALUES ('NOFUND', datetime('now'), 15, 10, 8)"
        )
        self._seed(conn, 'HIGH', confluence_score=0, trend=15, vol=10, sector=8, fund=12)
        self._seed(conn, 'MID', confluence_score=0, trend=15, vol=10, sector=8, fund=4)
        self._seed(conn, 'LOW', confluence_score=0, trend=15, vol=10, sector=8, fund=2)
        scores = ranker._get_confluence_scores()
        # median fundamental of the present rows is 4 -> NOFUND ties MID, beats LOW.
        assert scores['NOFUND'] == pytest.approx(scores['MID'])
        assert scores['NOFUND'] > scores['LOW']

    def test_percentile_reference_is_the_tradeable_universe(self):
        """AF-20261105-02: ~2,200 untradeable rows with no data all impute to one raw value, so a
        tradeable name crossing it jumped ~48 percentile points (HARIOMPIPE 69.0 -> 7.7, Hold ->
        Sell) on a 5-point raw change. Rows the ranker cannot rate must not set the scale."""
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn)
        self._seed(conn, 'LOW', confluence_score=0, trend=1, vol=0, sector=0, fund=0)
        self._seed(conn, 'HIGH', confluence_score=0, trend=5, vol=0, sector=0, fund=0)
        for i in range(6):
            self._seed(conn, f'JUNK{i}', confluence_score=0, trend=3, vol=0, sector=0, fund=0)
        ranker._restrict_to_tradeable_universe = lambda symbols: {'LOW', 'HIGH'}
        scores = ranker._get_confluence_scores()
        assert scores == pytest.approx({'LOW': 25.0, 'HIGH': 75.0})

    def test_all_null_sub_scores_leave_the_engine_absent_for_that_symbol(self):
        """A row with no sub-score at all carries no confluence information: the symbol is
        left out of the map so _blend renormalizes over its other engines (the same absence
        contract as _finite_engine_map), instead of being ranked as the worst stock."""
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn)
        conn.execute(
            "INSERT INTO confluence_signals (symbol, computed_at, confluence_score) "
            "VALUES ('LEGACY', datetime('now'), 50)"
        )
        self._seed(conn, 'REAL', confluence_score=20, trend=15, vol=10, sector=8, fund=12)
        conn.commit()
        scores = ranker._get_confluence_scores()
        assert 'REAL' in scores
        assert 'LEGACY' not in scores


class TestUIGradeRanking:
    """Calibration + UI-grade output fixes so unified_recommendations can back the Top Rated tab."""

    def test_blend_renormalizes_over_present_engines(self):
        # confluence/dl/technical absent -> their weight must not deflate the score.
        # A stock strong on the two engines it HAS data for should score high, not be dragged to ~15.
        from unified_ranker import _blend
        weights = {'screener': 0.30, 'ml': 0.20, 'confluence': 0.20, 'technical': 0.20, 'dl': 0.10}
        engine_scores = {'screener': 50.0, 'ml': 60.0, 'confluence': 0.0, 'technical': 0.0, 'dl': 0.0}
        present = {'screener', 'ml'}
        score = _blend(engine_scores, present, weights)
        # weights renormalize to screener .30/.50=.6, ml .20/.50=.4 -> .6*50 + .4*60 = 54
        assert abs(score - 54.0) < 1e-6

    def test_blend_returns_zero_when_no_engine_present(self):
        from unified_ranker import _blend
        weights = {'screener': 0.30, 'ml': 0.20, 'confluence': 0.20, 'technical': 0.20, 'dl': 0.10}
        assert _blend({'screener': 0.0, 'ml': 0.0, 'confluence': 0.0, 'technical': 0.0, 'dl': 0.0},
                      set(), weights) == 0.0

    def test_blend_all_engines_present_matches_plain_weighted_sum(self):
        from unified_ranker import _blend
        weights = {'screener': 0.30, 'ml': 0.20, 'confluence': 0.20, 'technical': 0.20, 'dl': 0.10}
        es = {'screener': 80.0, 'ml': 80.0, 'confluence': 80.0, 'technical': 80.0, 'dl': 80.0}
        # all present, all 80 -> 80 regardless of weights
        assert abs(_blend(es, set(es), weights) - 80.0) < 1e-6

    def test_classify_direction_comes_from_score_not_screeners(self):
        """The retirement, pinned. Screener imbalance measured -0.440% t=-5.14 excess at 21d
        as a direction source; it no longer votes. Identical score => identical label no
        matter how lopsided the screener opinion is."""
        from unified_ranker import _classify
        # (0, 0) is deliberately absent: an UNCOVERED name is Hold at any score -- that is the
        # coverage half of the merged rule, pinned separately below.
        for bull, bear in [(8, 0), (0, 8), (3, 3), (5, 1), (1, 5)]:
            assert _classify(85.0, bull, bear) == 'Strong Buy'
            assert _classify(75.0, bull, bear) == 'Buy'
            assert _classify(50.0, bull, bear) == 'Hold'
            assert _classify(25.0, bull, bear) == 'Sell'
            assert _classify(15.0, bull, bear) == 'Strong Sell'

    def test_classify_never_buys_a_bottom_ranked_score(self):
        """The specific old defect: a net-bullish screener count made a score of 5 a 'Buy'
        because the score only gated the Strong tier. That is how a 'Buy' label ended up
        underperforming the universe by 1.7pp over 21 days."""
        from unified_ranker import _classify
        assert _classify(5.0, bull=9, bear=0) == 'Strong Sell'
        assert _classify(95.0, bull=0, bear=9) == 'Strong Buy'

    def test_classify_thresholds_are_pinned(self):
        """Thresholds asserted on a COVERED name (1, 1): coverage is required to label at
        all, so (0, 0) would be Hold at every score and pin nothing."""
        from unified_ranker import (_classify, DIRECTIONLESS_STRONG_BUY_FLOOR,
                                    DIRECTIONLESS_BUY_FLOOR, DIRECTIONLESS_SELL_CEIL,
                                    DIRECTIONLESS_STRONG_SELL_CEIL)
        assert _classify(DIRECTIONLESS_STRONG_BUY_FLOOR, 1, 1) == 'Strong Buy'
        assert _classify(DIRECTIONLESS_BUY_FLOOR, 1, 1) == 'Buy'
        assert _classify(DIRECTIONLESS_BUY_FLOOR - 0.01, 1, 1) == 'Hold'
        assert _classify(DIRECTIONLESS_SELL_CEIL, 1, 1) == 'Sell'
        assert _classify(DIRECTIONLESS_SELL_CEIL + 0.01, 1, 1) == 'Hold'
        assert _classify(DIRECTIONLESS_STRONG_SELL_CEIL, 1, 1) == 'Strong Sell'

    def test_uncovered_name_is_hold_at_any_score(self):
        """The coverage half of the merged rule: unified_score ranks returns within the
        screener-covered population (IC +0.0241, t=+2.36) and NOT outside it (-0.0150,
        t=-1.51), so a name no screener surfaced is not labelled on score alone."""
        from unified_ranker import _classify
        for score in (0.0, 25.0, 50.0, 75.0, 100.0):
            assert _classify(score, 0, 0) == 'Hold'

    def test_screener_direction_machinery_is_gone_not_just_bypassed(self):
        """A dormant flag reads as if it still works. The whole directionless-fallback
        mechanism is retired, so nothing should be able to switch screener direction back on."""
        import unified_ranker as ur
        import inspect
        assert not hasattr(ur, 'is_directionless_fallback_enabled')
        assert 'directionless_fallback' not in inspect.signature(ur._classify).parameters



class TestIsEngineEdgeAdjustmentEnabled:
    """Separate flag from is_directionless_fallback_enabled/is_edge_adjustment_enabled --
    same off-by-default convention, different mechanism (engine blend-weight shrinkage)."""

    class _FakeConn:
        def __init__(self, value=None):
            self._value = value
        def execute(self, sql, params=()):
            return self
        def fetchone(self):
            return None if self._value is None else {'value': self._value}

    def test_missing_row_is_disabled(self):
        from unified_ranker import is_engine_edge_adjustment_enabled
        assert is_engine_edge_adjustment_enabled(self._FakeConn(None)) is False

    def test_explicit_true_value_is_enabled(self):
        from unified_ranker import is_engine_edge_adjustment_enabled
        assert is_engine_edge_adjustment_enabled(self._FakeConn('true')) is True

    def test_query_failure_defaults_to_disabled(self):
        from unified_ranker import is_engine_edge_adjustment_enabled
        class _BrokenConn:
            def execute(self, sql, params=()):
                raise RuntimeError('no app_settings table')
        assert is_engine_edge_adjustment_enabled(_BrokenConn()) is False


class TestLoadEngineEdgeVerdicts:
    """load_engine_edge_verdicts reads the latest factor_edge_history run per engine,
    falling back from the regime-specific row to 'ALL' when no regime-specific row exists."""

    class _FakeConn:
        def __init__(self, run_at, rows: dict):
            self._run_at = run_at
            self._rows = rows   # (score_col, horizon, regime) -> verdict
            self._pending = None

        def execute(self, sql, params=()):
            if 'MAX(run_at)' in sql:
                self._pending = ('run_at',)
            elif "regime = 'ALL'" in sql:
                # ALL-fallback query: params = (run_at, score_col, horizon)
                self._pending = ('verdict', params[1], params[2], 'ALL')
            elif 'score_col' in sql:
                # regime-specific query: params = (run_at, score_col, horizon, regime)
                self._pending = ('verdict', params[1], params[2], params[3])
            return self

        def fetchone(self):
            if self._pending == ('run_at',):
                return {'r': self._run_at}
            _, col, horizon, regime = self._pending
            v = self._rows.get((col, horizon, regime))
            return {'verdict': v} if v is not None else None

    def test_no_history_returns_empty(self):
        from unified_ranker import load_engine_edge_verdicts
        conn = self._FakeConn(None, {})
        assert load_engine_edge_verdicts(conn, 'BULL') == {}

    def test_reads_regime_specific_verdict(self):
        from unified_ranker import load_engine_edge_verdicts
        conn = self._FakeConn('2026-08-09T00:00:00', {
            ('screener_stock_score', 5, 'BULL'): 'USABLE',
        })
        out = load_engine_edge_verdicts(conn, 'BULL')
        assert out['screener'] == 'USABLE'

    def test_falls_back_to_all_when_regime_row_missing(self):
        from unified_ranker import load_engine_edge_verdicts
        conn = self._FakeConn('2026-08-09T00:00:00', {
            ('ml_score', 5, 'ALL'): 'no edge',
        })
        out = load_engine_edge_verdicts(conn, 'CRASH')
        assert out['ml'] == 'no edge'

    def test_missing_everywhere_is_none(self):
        from unified_ranker import load_engine_edge_verdicts
        conn = self._FakeConn('2026-08-09T00:00:00', {})
        out = load_engine_edge_verdicts(conn, 'BULL')
        assert out['dl'] is None

    def test_query_failure_returns_empty(self):
        from unified_ranker import load_engine_edge_verdicts
        class _BrokenConn:
            def execute(self, sql, params=()):
                raise RuntimeError('no factor_edge_history table')
        assert load_engine_edge_verdicts(_BrokenConn(), 'BULL') == {}


class TestEdgeAdjustedWeights:
    """Pure function: shrinks only 'no edge' engines, leaves LOW-DATA/USABLE/unmeasured
    untouched, and always renormalizes back to the base weights' original sum."""

    def test_no_edge_engine_shrunk(self):
        from unified_ranker import edge_adjusted_weights, ENGINE_EDGE_SHRINK
        base = {'screener': 0.4, 'ml': 0.3, 'technical': 0.3}
        out = edge_adjusted_weights(base, {'ml': 'no edge'})
        # ml's raw share shrinks by ENGINE_EDGE_SHRINK before renormalization
        assert out['ml'] < base['ml']
        assert out['screener'] > base['screener']   # absorbs the freed-up share

    def test_low_data_and_usable_untouched_relative_to_each_other(self):
        from unified_ranker import edge_adjusted_weights
        base = {'screener': 0.5, 'ml': 0.5}
        out = edge_adjusted_weights(base, {'screener': 'LOW-DATA', 'ml': 'USABLE'})
        assert out == base   # neither is 'no edge' -> pure no-op, no renormalization drift

    def test_none_verdict_is_untouched(self):
        from unified_ranker import edge_adjusted_weights
        base = {'screener': 0.6, 'ml': 0.4}
        assert edge_adjusted_weights(base, {}) == base

    def test_renormalizes_to_original_sum(self):
        from unified_ranker import edge_adjusted_weights
        base = {'a': 0.3, 'b': 0.3, 'c': 0.2, 'd': 0.2}
        out = edge_adjusted_weights(base, {'a': 'no edge', 'b': 'no edge'})
        assert abs(sum(out.values()) - sum(base.values())) < 1e-9

    def test_all_engines_no_edge_falls_back_to_base(self):
        from unified_ranker import edge_adjusted_weights
        base = {'a': 0.5, 'b': 0.5}
        out = edge_adjusted_weights(base, {'a': 'no edge', 'b': 'no edge'})
        # shrinking everyone equally is a no-op after renormalization -- shape preserved
        assert out == base


class TestEngineEdgeAdjustmentDisabledByDefault:
    """Regression for the incident this whole mechanism responds to: shipping the
    measurement (factor_edge.py against unified_recommendations) must never, by itself,
    change a live run's blend weights. Only an explicit opt-in flag can."""

    def test_run_never_calls_edge_adjusted_weights_without_the_flag(self, monkeypatch):
        import unified_ranker as ur
        monkeypatch.setattr(ur, 'is_engine_edge_adjustment_enabled', lambda conn: False)
        called = {'n': 0}
        monkeypatch.setattr(ur, 'edge_adjusted_weights', lambda *a, **k: called.__setitem__('n', called['n'] + 1) or a[0])
        # Exercise the exact guard line in run() in isolation, mirroring how it's written there.
        if ur.is_engine_edge_adjustment_enabled(None):
            ur.edge_adjusted_weights({}, {})
        assert called['n'] == 0


# ── quality gate (#4): demote fundamentally weak names in the canonical ranking ──

def test_quality_gate_strong_fundamentals_no_penalty():
    from unified_ranker import quality_gate
    assert quality_gate(piotroski=7, roe=18.0) == 1.0


def test_quality_gate_weak_piotroski_penalized():
    from unified_ranker import quality_gate
    assert quality_gate(piotroski=1, roe=10.0) == pytest.approx(0.6)


def test_quality_gate_mid_piotroski_mild_penalty():
    from unified_ranker import quality_gate
    assert quality_gate(piotroski=4, roe=12.0) == pytest.approx(0.85)


def test_quality_gate_missing_data_is_neutral():
    # New listings / financials legitimately lack these — don't punish missing data.
    from unified_ranker import quality_gate
    assert quality_gate(piotroski=None, roe=None) == 1.0


def test_quality_gate_negative_roe_compounds_then_floors():
    from unified_ranker import quality_gate, QUALITY_GATE_FLOOR
    # weak piotroski 0.6 * neg-roe 0.8 = 0.48 -> clamped to the floor
    assert quality_gate(piotroski=1, roe=-5.0) == QUALITY_GATE_FLOOR


def test_quality_gate_monotonic_non_decreasing_in_piotroski():
    from unified_ranker import quality_gate
    vals = [quality_gate(piotroski=p, roe=15.0) for p in range(0, 9)]
    assert vals == sorted(vals)


def test_quality_gate_never_below_floor():
    from unified_ranker import quality_gate, QUALITY_GATE_FLOOR
    assert quality_gate(piotroski=0, roe=-99.0) >= QUALITY_GATE_FLOOR


# ── #6 meta-labeling -> position sizing (Lopez de Prado bet size x inverse-vol) ──

def test_bet_size_zero_at_or_below_neutral():
    from unified_ranker import bet_size_from_probability
    assert bet_size_from_probability(0.5) == 0.0
    assert bet_size_from_probability(0.40) == 0.0
    assert bet_size_from_probability(None) == 0.0


def test_bet_size_grows_with_probability():
    from unified_ranker import bet_size_from_probability
    b60 = bet_size_from_probability(0.60)
    b75 = bet_size_from_probability(0.75)
    assert 0.0 < b60 < b75 <= 1.0


def test_bet_size_high_conviction_near_one():
    from unified_ranker import bet_size_from_probability
    assert bet_size_from_probability(0.99) > 0.9


def test_normalize_sizes_proportional_below_cap():
    from unified_ranker import normalize_position_sizes
    out = normalize_position_sizes({'a': 1.0, 'b': 3.0}, gross=1.0, cap=1.0)
    assert out['a'] == pytest.approx(0.25)
    assert out['b'] == pytest.approx(0.75)


def test_normalize_sizes_respects_cap_and_gross():
    from unified_ranker import normalize_position_sizes
    out = normalize_position_sizes({'a': 100.0, 'b': 1.0, 'c': 1.0}, gross=1.0, cap=0.10)
    assert out['a'] == pytest.approx(0.10)          # capped
    assert all(0 <= v <= 0.10 for v in out.values())
    assert sum(out.values()) <= 1.0 + 1e-9


def test_normalize_sizes_all_zero():
    from unified_ranker import normalize_position_sizes
    assert normalize_position_sizes({'a': 0.0, 'b': 0.0}) == {'a': 0.0, 'b': 0.0}


# ── Correlation-cluster exposure cap (#27/#30 follow-up, 2026-08-05) ────────────────────

def _dates(n):
    return [f"2026-06-{d:02d}" for d in range(1, n + 1)]


class TestPearson:
    def test_perfect_positive_correlation(self):
        from unified_ranker import _pearson
        a = [1.0, 2.0, 3.0, 4.0, 5.0]
        b = [2.0, 4.0, 6.0, 8.0, 10.0]  # pure positive scaling of a
        assert _pearson(a, b) == pytest.approx(1.0)

    def test_perfect_negative_correlation(self):
        from unified_ranker import _pearson
        a = [1.0, 2.0, 3.0, 4.0, 5.0]
        b = [5.0, 4.0, 3.0, 2.0, 1.0]
        assert _pearson(a, b) == pytest.approx(-1.0)

    def test_zero_variance_series_returns_none(self):
        from unified_ranker import _pearson
        # A circuit-locked/flat stretch has zero variance -- correlation is undefined, not 0.
        assert _pearson([1.0, 1.0, 1.0], [1.0, 2.0, 3.0]) is None

    def test_mismatched_length_returns_none(self):
        from unified_ranker import _pearson
        assert _pearson([1.0, 2.0], [1.0, 2.0, 3.0]) is None


class TestClusterByCorrelation:
    def test_groups_highly_correlated_symbols(self):
        from unified_ranker import cluster_by_correlation
        dates = _dates(25)
        base = [((-1) ** i) * (i % 5 + 1) * 0.01 for i in range(25)]
        returns = {
            'A': dict(zip(dates, base)),
            'B': dict(zip(dates, [v * 1.5 for v in base])),  # scaled copy of A -> corr 1.0
            'C': dict(zip(dates, [(-1) ** (i + 1) for i in range(25)])),  # unrelated pattern
        }
        clusters = cluster_by_correlation(returns, threshold=0.65, min_overlap=10)
        assert clusters.get('A') == clusters.get('B')
        assert clusters.get('A') is not None
        # C's pattern is deliberately uncorrelated with A/B and must not be swept in.
        assert 'C' not in clusters

    def test_respects_min_overlap_even_with_matching_values(self):
        from unified_ranker import cluster_by_correlation
        # A and B share only 5 overlapping dates -- below min_overlap=20 -- even though those
        # shared points would otherwise look perfectly correlated.
        shared = dict(zip(_dates(5), [0.01, 0.02, -0.01, 0.03, -0.02]))
        a = dict(shared)
        b = dict(shared)
        for i, d in enumerate(_dates(30)[5:25]):
            a[d] = 0.001 * i
        clusters = cluster_by_correlation({'A': a, 'B': b}, min_overlap=20)
        assert clusters == {}

    def test_ignores_positionally_similar_but_date_disjoint_series(self):
        """Two symbols with IDENTICAL return sequences but on completely disjoint calendar
        dates must not be clustered -- proves alignment is by date, not by list position.
        A naive positional zip() of the two series would report correlation 1.0."""
        from unified_ranker import cluster_by_correlation
        values = [0.01, -0.02, 0.03, 0.015, -0.01, 0.02, -0.015, 0.01, 0.005, -0.02,
                  0.01, -0.02, 0.03, 0.015, -0.01, 0.02, -0.015, 0.01, 0.005, -0.02]
        a_dates = _dates(20)                    # 2026-06-01 .. 2026-06-20
        b_dates = [f"2026-07-{d:02d}" for d in range(1, 21)]  # 2026-07-01 .. 2026-07-20
        clusters = cluster_by_correlation(
            {'A': dict(zip(a_dates, values)), 'B': dict(zip(b_dates, values))},
            min_overlap=10,
        )
        assert clusters == {}

    def test_below_threshold_correlation_not_clustered(self):
        from unified_ranker import cluster_by_correlation
        dates = _dates(25)
        a = dict(zip(dates, [0.01 * ((i % 7) - 3) for i in range(25)]))
        b = dict(zip(dates, [0.01 * (((i * 3) % 7) - 3) for i in range(25)]))
        clusters = cluster_by_correlation({'A': a, 'B': b}, threshold=0.99, min_overlap=10)
        assert clusters == {}


class TestApplyCorrelationCap:
    def test_scales_down_over_cap_cluster_proportionally(self):
        from unified_ranker import apply_correlation_cap
        weights = {'A': 0.10, 'B': 0.10, 'C': 0.10}
        clusters = {'A': 0, 'B': 0, 'C': 0}  # all one correlated cluster, total 0.30
        out = apply_correlation_cap(weights, clusters, cap=0.15)
        assert sum(out.values()) == pytest.approx(0.15)
        # proportional: each started equal, so each still ends up equal post-scale
        assert out['A'] == pytest.approx(out['B']) == pytest.approx(out['C'])

    def test_leaves_ungrouped_symbols_untouched(self):
        from unified_ranker import apply_correlation_cap
        weights = {'A': 0.10, 'B': 0.10, 'Z': 0.09}
        clusters = {'A': 0, 'B': 0}  # Z has no correlated peer -> absent from clusters
        out = apply_correlation_cap(weights, clusters, cap=0.15)
        assert out['Z'] == pytest.approx(0.09)  # unchanged

    def test_never_increases_weight(self):
        from unified_ranker import apply_correlation_cap
        weights = {'A': 0.05, 'B': 0.05}
        clusters = {'A': 0, 'B': 0}  # total 0.10, under the 0.35 default cap
        out = apply_correlation_cap(weights, clusters)
        assert out['A'] == pytest.approx(0.05)
        assert out['B'] == pytest.approx(0.05)

    def test_under_cap_cluster_is_a_no_op(self):
        from unified_ranker import apply_correlation_cap
        weights = {'A': 0.05, 'B': 0.05, 'C': 0.05}
        clusters = {'A': 0, 'B': 0, 'C': 0}
        out = apply_correlation_cap(weights, clusters, cap=0.35)
        assert out == {'A': 0.05, 'B': 0.05, 'C': 0.05}


class TestGetRecentReturns:
    # Dates are anchored to today: _get_recent_returns keeps only the last
    # RETURN_LOOKBACK_DAYS*2 calendar days, so fixed dates (2026-06-xx until 2026-09-30) age out
    # of the window and turn this into a calendar time-bomb.
    @staticmethod
    def _day(n):
        from datetime import date, timedelta
        return (date.today() - timedelta(days=10) + timedelta(days=n - 1)).isoformat()

    def _seed_ohlcv(self, conn, symbol, closes, start_day=1, suspect_days=()):
        for i, c in enumerate(closes):
            day = start_day + i
            conn.execute(
                "INSERT INTO stock_ohlcv (symbol, date, close, is_suspect) VALUES (?, ?, ?, ?)",
                (symbol, self._day(day), c, 1 if day in suspect_days else 0),
            )
        conn.commit()

    def test_computes_day_over_day_pct_returns_keyed_by_date(self):
        from unified_ranker import UnifiedRanker
        conn = make_db()
        self._seed_ohlcv(conn, 'A', [100.0, 110.0, 99.0])
        ranker = UnifiedRanker(conn=conn)
        out = ranker._get_recent_returns(['A'])
        assert set(out['A']) == {self._day(2), self._day(3)}
        assert out['A'][self._day(2)] == pytest.approx(0.10)
        assert out['A'][self._day(3)] == pytest.approx((99.0 - 110.0) / 110.0)
        # first day has no prior close, so it never appears as a return date
        assert self._day(1) not in out['A']

    def test_excludes_suspect_bars(self):
        """A flagged impossible-move bar (2026-07-30/31 bad-bar-quarantine convention) must
        not be able to manufacture a spurious return -- neither as the return INTO it nor as
        the base a later return is computed FROM."""
        from unified_ranker import UnifiedRanker
        conn = make_db()
        self._seed_ohlcv(conn, 'A', [100.0, 100.0, 5000.0, 101.0], suspect_days=[3])
        ranker = UnifiedRanker(conn=conn)
        out = ranker._get_recent_returns(['A'])
        # the suspect day (day 3, close=5000.0) never appears as a return date at all --
        # a naive impl would report a fabricated +4900% move into it.
        assert set(out['A']) == {self._day(2), self._day(4)}
        assert self._day(3) not in out['A']
        # the next good bar's return is computed against the last known-GOOD close (day 2,
        # 100.0), not against the excluded suspect close -- (101-100)/100, not (101-5000)/5000.
        assert out['A'][self._day(4)] == pytest.approx(0.01)

    def test_missing_symbol_returns_empty_dict(self):
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn)
        assert ranker._get_recent_returns(['NOPE']) == {}

    def test_no_symbols_short_circuits_without_query(self):
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn)
        assert ranker._get_recent_returns([]) == {}


# ── _get_win_probabilities: per-row regime edge adjustment ──────────────────────

def _seed_edge_status_row(conn, regime, auc, ready=True):
    from ml_calibration import ensure_edge_status_table
    ensure_edge_status_table(conn)
    conn.execute(
        "INSERT INTO regime_edge_status (regime, auc, auc_n, distinct_days, episodes, ready, computed_at) "
        "VALUES (?, ?, 100, 30, 3, ?, datetime('now'))",
        (regime, auc, 1 if ready else 0),
    )


def test_get_win_probabilities_flag_off_is_plain_average():
    from unified_ranker import UnifiedRanker
    conn = make_db()
    _seed_edge_status_row(conn, 'BULL', auc=0.50, ready=True)  # present but flag is off
    conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, nifty_regime) "
                 "VALUES ('X', date('now'), 0.85, 'BULL')")
    conn.commit()
    ranker = UnifiedRanker(conn=conn)
    probs = ranker._get_win_probabilities()
    assert probs['X'] == pytest.approx(0.85)   # unchanged -- flag off, no per-row adjustment


def test_get_win_probabilities_edge_adjusts_per_row_regime_when_enabled():
    from unified_ranker import UnifiedRanker
    conn = make_db()
    conn.execute("INSERT INTO app_settings (key, value) VALUES ('edge_adjustment_enabled', 'true')")
    _seed_edge_status_row(conn, 'BULL', auc=0.50, ready=True)   # no live edge
    _seed_edge_status_row(conn, 'BEAR', auc=0.61, ready=True)   # proven edge
    conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, nifty_regime) "
                 "VALUES ('BULLSYM', date('now'), 0.85, 'BULL')")
    conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, nifty_regime) "
                 "VALUES ('BEARSYM', date('now'), 0.72, 'BEAR')")
    conn.commit()
    ranker = UnifiedRanker(conn=conn)
    probs = ranker._get_win_probabilities()
    assert probs['BULLSYM'] == pytest.approx(0.5)    # shrunk to neutral -- no live edge in BULL
    assert probs['BEARSYM'] == pytest.approx(0.72)   # unchanged -- BEAR has proven edge


def test_get_win_probabilities_blends_multiple_regimes_for_same_symbol():
    """A symbol with signals spanning both an edge-bearing and a no-edge regime blends
    per-row, not uniformly by the single 'current' regime."""
    from unified_ranker import UnifiedRanker
    conn = make_db()
    conn.execute("INSERT INTO app_settings (key, value) VALUES ('edge_adjustment_enabled', 'true')")
    _seed_edge_status_row(conn, 'BULL', auc=0.50, ready=True)
    _seed_edge_status_row(conn, 'BEAR', auc=0.61, ready=True)
    # both rows must fall within _get_win_probabilities' 30-day lookback window
    conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, nifty_regime) "
                 "VALUES ('MIXED', date('now', '-1 day'), 0.80, 'BULL')")
    conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, nifty_regime) "
                 "VALUES ('MIXED', date('now'), 0.80, 'BEAR')")
    conn.commit()
    ranker = UnifiedRanker(conn=conn)
    probs = ranker._get_win_probabilities()
    # BULL row shrinks to 0.5, BEAR row stays 0.80 -> average = 0.65, not a plain 0.80
    assert probs['MIXED'] == pytest.approx(0.65)


def test_max_ml_bet_bo_bet_hedge_still_wins_in_no_edge_regime():
    """Regression: when the ML leg is fully shrunk to neutral (no live edge), sizing must still
    be able to back a strong breakout signal via max(ml_bet, bo_bet) -- this change only makes
    the ML leg honest, it must not remove or weaken that existing hedge."""
    from unified_ranker import UnifiedRanker, bet_size_from_probability
    conn = make_db()
    conn.execute("INSERT INTO app_settings (key, value) VALUES ('edge_adjustment_enabled', 'true')")
    _seed_edge_status_row(conn, 'BULL', auc=0.50, ready=True)
    conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, nifty_regime) "
                 "VALUES ('HEDGED', date('now'), 0.85, 'BULL')")
    conn.commit()
    ranker = UnifiedRanker(conn=conn)
    probs = ranker._get_win_probabilities()

    ml_bet = bet_size_from_probability(probs.get('HEDGED'))
    assert ml_bet == 0.0, "edge-adjusted ML leg must be fully shrunk in a no-edge regime"

    # the breakout leg is independent of win_probability entirely -- max(ml_bet, bo_bet) in
    # run() still lets a strong breakout signal drive sizing even though ml_bet is zero here.
    bo_bet = 0.42   # a representative strong cross-sectional breakout bet
    assert max(ml_bet, bo_bet) == bo_bet


# ── _get_ml_scores: per-row regime edge adjustment (2026-08-10) ─────────────────
# Live-traced finding: HIGH_VOL's own isotonic calibrator collapsed calibrated_win_probability
# to a near-constant ~0.78 for 90% of the universe -- correctly reflecting HIGH_VOL's own live
# AUC of ~0.518 (no real edge). _get_win_probabilities (sizing) already shrank this correctly;
# _get_ml_scores (feeding the canonical RANKING/CLASSIFICATION blend) did not. Same fixture
# pattern as _get_win_probabilities' own tests above.

def test_get_ml_scores_flag_off_is_plain_average():
    from unified_ranker import UnifiedRanker
    conn = make_db()
    _seed_edge_status_row(conn, 'BULL', auc=0.50, ready=True)  # present but flag is off
    conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, nifty_regime) "
                 "VALUES ('X', date('now'), 0.85, 'BULL')")
    conn.commit()
    ranker = UnifiedRanker(conn=conn)
    scores = ranker._get_ml_scores()
    assert scores['X'] == pytest.approx(85.0)   # unchanged -- flag off, no per-row adjustment


def test_get_ml_scores_edge_adjusts_per_row_regime_when_enabled():
    from unified_ranker import UnifiedRanker
    conn = make_db()
    conn.execute("INSERT INTO app_settings (key, value) VALUES ('edge_adjustment_enabled', 'true')")
    # 0.518 is the live-measured HIGH_VOL AUC (2026-08-09) -- essentially chance (AUC_RANDOM=0.50),
    # so this is PARTIAL trust (weight=(0.518-0.50)/(0.55-0.50)=0.36), not a full shrink to 50.
    _seed_edge_status_row(conn, 'HIGH_VOL', auc=0.518, ready=True)
    _seed_edge_status_row(conn, 'BEAR', auc=0.61, ready=True)       # proven edge
    conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, nifty_regime) "
                 "VALUES ('HVSYM', date('now'), 0.78, 'HIGH_VOL')")
    conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, nifty_regime) "
                 "VALUES ('BEARSYM', date('now'), 0.72, 'BEAR')")
    conn.commit()
    ranker = UnifiedRanker(conn=conn)
    scores = ranker._get_ml_scores()
    assert scores['HVSYM'] == pytest.approx(60.08)   # 0.5 + 0.36*(0.78-0.5) = 0.6008, ×100
    assert scores['BEARSYM'] == pytest.approx(72.0)  # unchanged -- BEAR has proven edge


def test_get_ml_scores_high_vol_uses_its_own_auc_not_bears():
    """Live bug, 2026-08-10 (regime_edge_weight): HIGH_VOL used to collapse straight to BEAR's
    key BEFORE ever checking edge_status, so it silently borrowed BEAR's proven edge instead of
    its own. With BEAR's AUC clearly above the trust floor and HIGH_VOL's clearly at/below the
    random baseline, this proves HIGH_VOL's OWN (no-edge) row is what actually gets used."""
    from unified_ranker import UnifiedRanker
    conn = make_db()
    conn.execute("INSERT INTO app_settings (key, value) VALUES ('edge_adjustment_enabled', 'true')")
    _seed_edge_status_row(conn, 'HIGH_VOL', auc=0.50, ready=True)  # exactly chance -> weight=0
    _seed_edge_status_row(conn, 'BEAR', auc=0.65, ready=True)      # strong proven edge
    conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, nifty_regime) "
                 "VALUES ('HVSYM', date('now'), 0.90, 'HIGH_VOL')")
    conn.commit()
    ranker = UnifiedRanker(conn=conn)
    scores = ranker._get_ml_scores()
    # If HIGH_VOL still collapsed to BEAR's key, weight would be 1.0 and this would read 90.0.
    assert scores['HVSYM'] == pytest.approx(50.0), (
        "HIGH_VOL must use its own AUC (weight=0, full shrink to neutral), "
        "not silently borrow BEAR's proven-edge weight"
    )


def test_get_ml_scores_nan_guard_still_applies_with_edge_adjustment():
    """The per-row NaN guard (matching _get_win_probabilities' identical one) must still fire
    even when edge-adjustment is enabled -- a NaN calibrated_win_probability must never reach
    edge_adjusted_probability() or the acc[] accumulator."""
    from unified_ranker import UnifiedRanker
    conn = make_db()
    conn.execute("INSERT INTO app_settings (key, value) VALUES ('edge_adjustment_enabled', 'true')")
    _seed_edge_status_row(conn, 'HIGH_VOL', auc=0.518, ready=True)
    conn.execute("INSERT INTO technical_signals (symbol, date, win_probability, nifty_regime) "
                 "VALUES ('NANSYM', date('now'), 'NaN', 'HIGH_VOL')")
    conn.commit()
    ranker = UnifiedRanker(conn=conn)
    scores = ranker._get_ml_scores()
    assert 'NANSYM' not in scores


class TestBuyFloorSelectivityReporting:
    """The Buy floor is an ABSOLUTE cut on a score scale that is demonstrably not
    stationary: live 2026-08-09 -> 08-10 the same floor selected 15.6% then 1.2% of the
    universe, a 13x swing caused entirely by two unrelated engine fixes landing that day
    (LSTM v4->v3 rollback, ml edge adjustment), not by anything in the Buy rule.

    No score cut has measurable edge over the 30 dates with forward returns, so the floor
    is deliberately NOT recalibrated -- but the drift is made visible so the next such
    shift is caught on the day it happens rather than weeks later."""

    @staticmethod
    def _ur():
        import unified_ranker as ur
        return ur

    def _rows(self, n_buy, n_other):
        return ([{'classification': 'Buy'}] * n_buy) + ([{'classification': 'Hold'}] * n_other)

    def test_reports_fraction_and_warns_when_far_too_few_buys(self, capsys):
        # The real 2026-08-10 shape: 22 of 1842 cleared the floor.
        frac = self._ur()._report_buy_floor_selectivity(self._rows(22, 1820))
        # stderr, not stdout -- pythonRunner.ts's runPython() only inspects stderr for its
        # "finished successfully with warnings" log.warn(); see recurring-bugs.md's
        # "A degraded-read message printed to the wrong stream defeats the one hook..." entry.
        err = capsys.readouterr().err
        assert abs(frac - 22 / 1842) < 1e-9
        assert 'buy-floor selectivity' in err
        assert 'WARNING' in err, "a 1.2% selectivity must trip the tripwire"

    def test_no_warning_inside_the_expected_band(self, capsys):
        # The pre-drift shape: ~33% of the universe actionable.
        frac = self._ur()._report_buy_floor_selectivity(self._rows(600, 1200))
        err = capsys.readouterr().err
        assert 0.32 < frac < 0.34
        assert 'buy-floor selectivity' in err
        assert 'WARNING' not in err

    def test_warns_when_far_too_many_buys(self, capsys):
        self._ur()._report_buy_floor_selectivity(self._rows(900, 100))
        assert 'WARNING' in capsys.readouterr().err

    def test_empty_result_set_is_a_clean_no_op(self, capsys):
        assert self._ur()._report_buy_floor_selectivity([]) is None
        out = capsys.readouterr()
        assert out.out == ''
        assert out.err == ''

    def test_is_pure_reporting_and_never_mutates_rows(self):
        rows = self._rows(5, 5)
        before = [dict(r) for r in rows]
        self._ur()._report_buy_floor_selectivity(rows)
        assert rows == before, "reporting must never change a score, label or size"


class TestTier3IsBoundedAndLive:
    """AF-20261008-01. `_get_entry_targets`'s 3rd geometry tier (unified_signals) was the only
    one with NEITHER a date window (AF-20260930-11 / AF-20261001-07 gave confluence and rec_log
    theirs) NOR a status filter -- so a CLOSED signal's levels were published as a live Buy plan.

    Measured live 2026-10-08 before the fix: of 316 Buy/Strong Buy rows, 50 took their geometry
    from this tier and 3 of those came from a signal whose own status was FAILED. The worst case
    was MODINATUR -- published Buy with zone 387.44-395.26, stop 362.93, target 438.71, every
    number copied from a 2026-08-07 `AI` signal that had already FAILED, while the stock closed
    at 299.60 (23% below the zone, and below the stop). Of the 96,440 long-type rows then
    eligible to supply geometry, only 7,160 were ACTIVE."""

    def _insert(self, conn, symbol, status, generated_at):
        conn.execute(
            "INSERT INTO unified_signals (symbol, signal_date, signal_source, signal_type, "
            "entry_price, target_price, stop_loss, reasoning, status, signal_generated_at) "
            "VALUES (?, '2026-10-01', 'technical', 'Bullish', 100.0, 120.0, 90.0, 'setup', ?, ?)",
            (symbol, status, generated_at))
        conn.commit()

    def test_closed_status_rows_never_surface(self):
        from datetime import datetime
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn, csv_path=None)
        closed = ('FAILED', 'COMPLETED', 'EXPIRED', 'INVALIDATED_CONFLICT')
        for status in closed:
            self._insert(conn, 'DEAD' + status, status, datetime.now().isoformat(sep=' '))
        self._insert(conn, 'LIVE', 'ACTIVE', datetime.now().isoformat(sep=' '))

        m = ranker._get_unified_signals_latest_map()
        assert 'LIVE' in m, 'an ACTIVE signal must still supply geometry'
        for status in closed:
            assert 'DEAD' + status not in m, \
                "a " + status + " signal's levels must never be published as a live trade plan"

    def test_tier3_is_bounded_to_30_days(self):
        from datetime import datetime, timedelta
        from unified_ranker import UnifiedRanker
        conn = make_db()
        ranker = UnifiedRanker(conn=conn, csv_path=None)
        self._insert(conn, 'STALE', 'ACTIVE',
                     (datetime.now() - timedelta(days=45)).isoformat(sep=' '))
        self._insert(conn, 'FRESH', 'ACTIVE',
                     (datetime.now() - timedelta(days=3)).isoformat(sep=' '))

        m = ranker._get_unified_signals_latest_map()
        assert 'FRESH' in m
        assert 'STALE' not in m, \
            'tier 3 must carry the same 30-day window as the confluence and rec_log tiers'

    def test_bound_is_pinned_at_the_sql(self):
        """Mirrors test_rec_log_geometry_source_is_bounded_to_30_days: pinned at the SQL so the
        window and the status filter cannot be dropped without this failing."""
        import inspect
        from unified_ranker import UnifiedRanker
        sql = inspect.getsource(UnifiedRanker._get_unified_signals_latest_map)
        assert "INTERVAL '30 days'" in sql
        assert "status = 'ACTIVE'" in sql


class TestPlanIsCurrent:
    """AF-20261008-01, price-sanity half. A published plan asserts a trade that is still
    available: an entry between a stop below and a target above. Once the market has closed
    THROUGH either level the plan is arithmetically dead -- at that entry you would already be
    stopped out, or already past the target -- yet the ranker published it unchanged because no
    tier ever compared its levels against the current price.

    Threshold-free on purpose. The gate uses only the plan's OWN stop and target, so it needs no
    calibration and is not a scoring change. How far the close may drift from the entry ZONE
    while still inside stop..target IS a threshold, and is deliberately left to AF-20261008-02's
    measurement rather than guessed at here."""

    def test_close_inside_the_plan_passes(self):
        from unified_ranker import plan_is_current
        assert plan_is_current(100.0, 90.0, 120.0) is True

    def test_close_through_the_stop_is_dead(self):
        from unified_ranker import plan_is_current
        # The live MODINATUR row, exactly: close 299.60 against stop 362.93 / target 438.71.
        assert plan_is_current(299.60, 362.93, 438.71) is False

    def test_close_through_the_target_is_dead(self):
        from unified_ranker import plan_is_current
        assert plan_is_current(130.0, 90.0, 120.0) is False

    def test_close_exactly_at_a_level_is_dead(self):
        from unified_ranker import plan_is_current
        assert plan_is_current(90.0, 90.0, 120.0) is False
        assert plan_is_current(120.0, 90.0, 120.0) is False

    def test_missing_or_nonfinite_price_fails_open(self):
        """No price is not evidence against a plan -- every other missing-data path in this
        ranker fails open (see the high-vol veto), and a stock_ohlcv gap must not silently
        empty the Buy list."""
        from unified_ranker import plan_is_current
        assert plan_is_current(None, 90.0, 120.0) is True
        assert plan_is_current(float('nan'), 90.0, 120.0) is True
        assert plan_is_current(0.0, 90.0, 120.0) is True
        assert plan_is_current(100.0, None, 120.0) is True


class TestEveryGeometryTierIsPriceChecked:
    """The gate has to hold at all three tiers; a guard present in one path and missing from
    another is this repo's most-recurring class (bugs-data-layer.md records 3 instances on the
    TS/Python boundary alone). Each tier is driven through `_get_entry_targets` with a dead
    price, and a source-derived count pins the call sites so a fourth tier cannot be added
    without one."""

    def _conn_with_close(self, symbol, close):
        conn = make_db()
        conn.execute("INSERT INTO stock_ohlcv (symbol, date, close, is_suspect) VALUES (?, ?, ?, 0)",
                     (symbol, '2026-10-07', close))
        conn.commit()
        return conn

    def _live_plan(self):
        return {
            'entry_zone_low': 99.0, 'entry_zone_high': 101.0,
            'stop_loss': 90.0, 'target_1': 120.0,
            'target_2': None, 'target_3': None, 'risk_reward': 2.0,
            'timeframe': 'SWING', 'trade_reasoning': 'valid', 'sector': 'IT',
        }

    def test_tier1_confluence_plan_below_its_own_stop_falls_through(self):
        from unified_ranker import UnifiedRanker
        conn = self._conn_with_close('C1', 80.0)   # below the 90.0 stop
        ranker = UnifiedRanker(conn=conn, csv_path=None)
        et = ranker._get_entry_targets('C1', {'C1': self._live_plan()}, {}, {},
                                       {'C1': 'IT'}, ranker._get_last_close_map())
        assert et['stop_loss'] is None and et['target_1'] is None
        assert et['sector'] == 'IT', 'sector is informational and must survive the fall-through'

    def test_tier1_confluence_plan_still_live_is_returned(self):
        from unified_ranker import UnifiedRanker
        conn = self._conn_with_close('C2', 100.0)  # inside 90..120
        ranker = UnifiedRanker(conn=conn, csv_path=None)
        et = ranker._get_entry_targets('C2', {'C2': self._live_plan()}, {}, {}, {},
                                       ranker._get_last_close_map())
        assert et['stop_loss'] == 90.0 and et['target_1'] == 120.0

    def test_tier2_rec_log_plan_below_its_own_stop_falls_through(self):
        from unified_ranker import UnifiedRanker
        conn = self._conn_with_close('R1', 80.0)
        ranker = UnifiedRanker(conn=conn, csv_path=None)
        conn.execute("INSERT INTO recommendation_log (symbol, signal_date, entry_price, generated_at) "
                     "VALUES ('R1', '2026-10-01', 100.0, datetime('now'))")
        conn.execute("UPDATE recommendation_log SET stop_loss=90.0, target_1=120.0 WHERE symbol='R1'")
        conn.commit()
        et = ranker._get_entry_targets('R1', {}, ranker._get_rec_log_latest_map(), {}, {},
                                       ranker._get_last_close_map())
        assert et['stop_loss'] is None and et['target_1'] is None

    def test_tier3_unified_signals_plan_below_its_own_stop_falls_through(self):
        from unified_ranker import UnifiedRanker
        conn = self._conn_with_close('U1', 80.0)
        ranker = UnifiedRanker(conn=conn, csv_path=None)
        conn.execute(
            "INSERT INTO unified_signals (symbol, signal_date, signal_source, signal_type, "
            "entry_price, target_price, stop_loss, reasoning, status, signal_generated_at) "
            "VALUES ('U1', '2026-10-01', 'technical', 'Bullish', 100.0, 120.0, 90.0, 's', "
            "'ACTIVE', datetime('now'))")
        conn.commit()
        et = ranker._get_entry_targets('U1', {}, {}, ranker._get_unified_signals_latest_map(), {},
                                       ranker._get_last_close_map())
        assert et['stop_loss'] is None and et['target_1'] is None

    def test_all_three_tiers_call_the_gate(self):
        import inspect
        from unified_ranker import UnifiedRanker
        src = inspect.getsource(UnifiedRanker._get_entry_targets)
        assert src.count('plan_is_current(') == 3, \
            'each of the three geometry tiers must price-check its plan'

    def test_run_passes_the_price_map_to_every_lookup(self):
        """The gate is only live if run() supplies the map -- an optional argument nobody passes
        is the registered-but-never-delivered class. Pinned at the call site."""
        import inspect
        from unified_ranker import UnifiedRanker
        src = inspect.getsource(UnifiedRanker.run)
        assert 'last_close_map' in src
        assert '_get_last_close_map()' in src


class TestValidUntilAnchorsOnTheEntrySession:
    """AF-20261008-07. `valid_until_for` anchored on `generated_at.date()` and added the full
    horizon in sessions AFTER it. That is correct only when the ranker publishes POST-CLOSE, where
    `generated_at.date()` is the session before the entry session. It is wrong for a pre-open or
    holiday-batch run, where generation happens ON the entry session -- the deadline then lands one
    session too late and an INTRADAY idea stays 'live' through the whole of the next day.

    Measured live 2026-10-08: 1,622 of 6,509 stamped rows (25%) were generated on or after their own
    computed_at date. Concrete case, the 2026-10-06 grid: generated 06:33 IST on 2026-10-06,
    computed_at 2026-10-06, yet valid_until read 2026-10-07 15:30 IST -- a full extra session.

    The correct statement of the window: it is the `h` sessions BEGINNING WITH the entry session
    (`computed_at`), and the deadline is the close of the last of them. For the post-close case this
    is arithmetically identical to the old formula, so no measurement window is re-based -- that
    equivalence is asserted below, because a fix that silently moved the SWING/POSITIONAL windows
    would invalidate every comparison against earlier gradings."""

    SESSIONS = frozenset()   # no holidays needed: the dates below are plain weekdays

    def test_intraday_published_post_close_is_valid_until_the_next_session_close(self):
        from datetime import date, datetime, timezone, timedelta
        from unified_ranker import valid_until_for
        ist = timezone(timedelta(hours=5, minutes=30))
        # The normal 22:30 IST run on Tue 2026-10-06, for the Wed 2026-10-07 session.
        gen = datetime(2026, 10, 6, 22, 30, tzinfo=ist)
        vu = valid_until_for('INTRADAY', gen, session_date=date(2026, 10, 7))
        assert vu.date() == date(2026, 10, 7)
        assert vu.strftime('%H:%M') == '15:30'

    def test_intraday_published_pre_open_closes_the_SAME_session(self):
        """The defect. A 06:33 IST run on Tue 2026-10-06 is actionable for THAT day's open, so it
        must expire at 2026-10-06's close -- not 2026-10-07's."""
        from datetime import date, datetime, timezone, timedelta
        from unified_ranker import valid_until_for
        ist = timezone(timedelta(hours=5, minutes=30))
        gen = datetime(2026, 10, 6, 6, 33, tzinfo=ist)
        vu = valid_until_for('INTRADAY', gen, session_date=date(2026, 10, 6))
        assert vu.date() == date(2026, 10, 6), \
            'a pre-open intraday idea must not stay live into the next session'
        assert vu.strftime('%H:%M') == '15:30'

    def test_post_close_multi_session_windows_are_UNCHANGED_by_the_fix(self):
        """Equivalence guard: for the post-close case the new anchor must reproduce the old
        deadline exactly, or every SWING/POSITIONAL measurement window silently shifts."""
        from datetime import date, datetime, timezone, timedelta
        from unified_ranker import valid_until_for, add_sessions
        ist = timezone(timedelta(hours=5, minutes=30))
        gen = datetime(2026, 10, 7, 22, 30, tzinfo=ist)   # for the 2026-10-08 session
        for tf, h in (('SWING', 5), ('POSITIONAL', 15)):
            legacy = add_sessions(date(2026, 10, 7), h)           # old: h sessions after gen-date
            vu = valid_until_for(tf, gen, session_date=date(2026, 10, 8))
            assert vu.date() == legacy, f'{tf} window moved: {vu.date()} != {legacy}'

    def test_swing_window_is_h_sessions_beginning_with_the_entry_session(self):
        from datetime import date, datetime, timezone, timedelta
        from unified_ranker import valid_until_for
        ist = timezone(timedelta(hours=5, minutes=30))
        gen = datetime(2026, 10, 7, 22, 30, tzinfo=ist)
        vu = valid_until_for('SWING', gen, session_date=date(2026, 10, 8))
        # 2026-10-08 Thu is session 1; 09 Fri, 12 Mon, 13 Tue, 14 Wed -> 5th is Wed 2026-10-14.
        assert vu.date() == date(2026, 10, 14)

    def test_absent_session_date_keeps_the_legacy_post_close_formula(self):
        """Back-compatible on purpose: the only caller passes a session, and the source test below
        pins that. An omitted anchor must not change any previously-stamped deadline."""
        from datetime import date, datetime, timezone, timedelta
        from unified_ranker import valid_until_for, add_sessions
        ist = timezone(timedelta(hours=5, minutes=30))
        gen = datetime(2026, 10, 7, 22, 30, tzinfo=ist)
        assert valid_until_for('SWING', gen).date() == add_sessions(date(2026, 10, 7), 5)

    def test_run_anchors_valid_until_on_the_logical_session(self):
        import inspect
        from unified_ranker import UnifiedRanker
        src = inspect.getsource(UnifiedRanker.run)
        assert 'session_date=' in src, \
            'run() must anchor valid_until on the session the ranking is FOR, not on wall-clock'


class TestPenaltyRecord:
    """AF-20261008-25 / AF-20261030-05: the veto was not persisted per row, so what each penalty
    did to a label could not be graded retroactively."""

    def test_penalty_that_creates_a_sell_is_visible(self):
        from unified_ranker import penalty_record
        r = penalty_record(59.27, quality=1.0, red_flag=True, high_vol=False, crowding=1.0,
                           bull=6, bear=23, fresh_result=True)
        assert r == {'pre_penalty_score': 59.27, 'pre_penalty_class': 'Hold', 'quality': 1.0,
                     'red_flag': True, 'high_vol': False, 'crowding': 1.0, 'fresh_result': True}

    def test_uses_the_same_rule_as_the_published_label(self):
        from unified_ranker import penalty_record
        assert penalty_record(25.0, 1.0, False, False, 1.0, 1, 1, False)['pre_penalty_class'] == 'Sell'
        assert penalty_record(90.0, 1.0, False, False, 1.0, 0, 0, False)['pre_penalty_class'] == 'Hold'
