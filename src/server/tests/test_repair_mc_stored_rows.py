"""AF-20270102-06, -09 and -21: the clean-ups of stored rows that wrong or late vendor answers left behind."""
import os
import sys
from datetime import date, timedelta

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "repair"))
DAYS = [str(d) for d in (date(2026, 11, 23) + timedelta(n) for n in range(40)) if d.weekday() < 5]  # 30 days, to 2027-01-01


def _quote(c, symbol, day, price, close, pe=20.5):
    c.execute("INSERT INTO mc_pricefeed_daily (symbol, date, price, pe, pb, consensus_pe, del_pct_3d) VALUES (?, ?, ?, ?, 2.5, 11.5, 40)",
              (symbol, day, price, pe))
    c.execute("INSERT INTO trendlyne_pe_history (symbol, date, pe_ttm) VALUES (?, ?, ?)", (symbol, day, pe))
    c.execute("INSERT INTO trendlyne_pb_history (symbol, date, pb_ratio) VALUES (?, ?, 2.5)", (symbol, day))
    c.execute("INSERT INTO technical_signals (symbol, date, mc_consensus_pe, mc_del_pct_3d, mc_del_acceleration, mc_circuit_dist_pct) "
              "VALUES (?, ?, 11.5, 40, 0.3, 5)", (symbol, day))
    if close is not None:
        c.execute("INSERT INTO nse_universe_history (date, symbol, series, close) VALUES (?, ?, 'EQ', ?)", (day, symbol, close))


def _left(c, symbol, table="mc_pricefeed_daily"):
    return [str(r[0])[:10] for r in c.execute(f"SELECT date FROM {table} WHERE symbol = ? ORDER BY date", (symbol,)).fetchall()]


def test_only_quotes_that_stood_still_while_the_stock_traded_are_removed(pg_db_conn):
    import repair_frozen_mc_quotes as m
    c = pg_db_conn
    for i, day in enumerate(DAYS[:30]):
        _quote(c, "ASTAR", day, 10 + i if i < 10 else 99, 200 + i)            # listed: moving quotes stay, the frozen ones go
        _quote(c, "LONG", day, 50, 200 + i)                                   # not listed, 30 sessions at one price
        _quote(c, "HALT", day, 50, 50 if i == 0 else None)                    # did not trade: an unchanged price is right
        _quote(c, "FLAT", day, 50, 50 + i % 2)                                # an illiquid stock between two prices
        _quote(c, "ZERO", day, 0 if i == 4 else 60 + i, 60 + i)
    for i, day in enumerate(DAYS[:19]):
        _quote(c, "SHORT", day, 50, 200 + i)
    c.execute("UPDATE trendlyne_pe_history SET pe_ttm = 33 WHERE symbol = 'LONG' AND date = ?", (DAYS[2],))
    c.execute("UPDATE technical_signals SET mc_consensus_pe = 12 WHERE symbol = 'LONG' AND date = ?", (DAYS[2],))
    c.commit()

    ops, _ = m.plan(c)
    counted = [c.execute(o.count_sql, o.params).fetchone()[0] for o in ops]
    assert counted == [50, 51, 51, 51]
    assert [c.execute(o.apply_sql, o.params).rowcount for o in ops] == counted

    assert _left(c, "ASTAR") == DAYS[:10]
    assert _left(c, "LONG") == []
    assert _left(c, "HALT") == _left(c, "FLAT") == DAYS[:30]
    assert _left(c, "ZERO") == [d for d in DAYS[:30] if d != DAYS[4]]
    assert _left(c, "SHORT") == DAYS[:19]
    assert _left(c, "LONG", "trendlyne_pe_history") == [DAYS[2]]              # that value came from elsewhere
    assert _left(c, "ASTAR", "trendlyne_pb_history") == DAYS[:10]
    ts = {(r[0], str(r[1])[:10]): tuple(r)[2:] for r in c.execute(
        "SELECT symbol, date, mc_consensus_pe, mc_del_pct_3d, mc_del_acceleration, mc_circuit_dist_pct FROM technical_signals").fetchall()}
    assert ts[("LONG", DAYS[0])] == (None, None, None, 5)
    assert ts[("LONG", DAYS[2])] == (12, None, None, 5)
    assert ts[("ASTAR", DAYS[0])] == pytest.approx((11.5, 40, 0.3, 5))
    assert m.plan(c)[0] == []


def test_values_calculated_from_removed_quotes_are_ranked_again(pg_db_conn):
    import repair_values_from_frozen_mc_quotes as m
    c = pg_db_conn
    days = [str(date(2026, 11, 2) + timedelta(n)) for n in range(40)]      # VASWANI lost its quotes up to 20 November
    for symbol in ("VASWANI", "OTHER"):
        for i, day in enumerate(days):
            c.execute("INSERT INTO technical_signals (symbol, date, pe_ttm, pe_pct_rank_252d, pb_pct_rank_252d, mc_ind_pe, mc_circuit_dist_pct) "
                      "VALUES (?, ?, 5, 99, 99, 30, 4)", (symbol, day))
            c.execute("INSERT INTO feature_store (symbol, date, timeframe, price_to_book) VALUES (?, ?, '1d', 9)", (symbol, day))
            if day > "2026-11-20":
                c.execute("INSERT INTO trendlyne_pe_history (symbol, date, pe_ttm) VALUES (?, ?, ?)", (symbol, day, 50 - i))
                c.execute("INSERT INTO trendlyne_pb_history (symbol, date, pb_ratio) VALUES (?, ?, ?)", (symbol, day, 1 + i))
    c.execute("INSERT INTO mc_pricefeed_daily (symbol, date, price) VALUES ('VASWANI', '2026-11-12', 70)")   # a quote that was right
    c.commit()
    if c.execute("SELECT 1 FROM pg_extension WHERE extname = 'timescaledb'").fetchall():
        # Production's feature_store is compressed by stock: naming no stock unpacked all of it and the repair was refused
        if not c.execute("SELECT 1 FROM timescaledb_information.hypertables WHERE hypertable_name = 'feature_store' "
                         "AND hypertable_schema = current_schema()").fetchall():
            c.execute("SELECT public.create_hypertable('feature_store', 'date', migrate_data => true)")
        c.execute("ALTER TABLE feature_store SET (timescaledb.compress, timescaledb.compress_segmentby = 'symbol', "
                  "timescaledb.compress_orderby = 'date DESC, timeframe')")
        c.execute("SELECT public.compress_chunk(x) FROM public.show_chunks('feature_store') x")
        c.commit()
        c.execute("SET LOCAL timescaledb.max_tuples_decompressed_per_dml_transaction = 60")   # 40 rows a stock, 80 in all

    ops, _ = m.plan(c)
    counted = [c.execute(o.count_sql, o.params).fetchone()[0] for o in ops]
    assert counted == [18, 40, 24]
    assert [c.execute(o.apply_sql, o.params).rowcount for o in ops] == counted

    def row(symbol, day):
        return tuple(c.execute("SELECT pe_ttm, pe_pct_rank_252d, pe_vs_median_1yr, pb_pct_rank_252d, mc_ind_pe, mc_circuit_dist_pct, "
                               "(SELECT price_to_book FROM feature_store f WHERE f.symbol = t.symbol AND f.date = t.date) "
                               "FROM technical_signals t WHERE symbol = ? AND date = ?", (symbol, day)).fetchone())
    assert row("VASWANI", "2026-11-20") == (None, None, None, None, None, 4, None)
    assert row("VASWANI", "2026-11-12")[4] == 30
    assert row("VASWANI", "2026-11-21") == (31, None, None, None, 30, 4, 20)                  # fewer than five figures: no rank yet
    assert row("VASWANI", "2026-12-01") == pytest.approx((21, 0, -19.23, 100, 30, 4, 9))
    assert row("OTHER", "2026-11-20") == (5, 99, None, 99, 30, 4, 9)
    assert not any(c.execute(o.count_sql, o.params).fetchone()[0] for o in m.plan(c)[0])


def test_list_features_are_counted_as_of_the_day(pg_db_conn):
    import repair_list_features_after_empty_download as m
    c = pg_db_conn
    for sid, name in (("1", "Bullish breakout"), ("2", "Strong momentum")):
        c.execute("INSERT INTO screener_master (scan_id, source, name, inferred_sentiment) VALUES (?, 'moneycontrol', ?, 'bullish')", (sid, name))
    for symbol, sid, came, left in (("AAA", "1", "2026-12-29", None), ("AAA", "2", "2027-01-01", None),
                                    ("OLD", "1", "2026-12-01", None), ("GONE", "1", "2026-12-29", "2026-12-30")):
        c.execute("INSERT INTO screener_appearances (screener_id, source, symbol, appeared_date, exited_date) VALUES (?, 'moneycontrol', ?, ?, ?)",
                  (sid, symbol, came, left))
        c.execute("INSERT INTO screener_history_log (screener_id, source, symbol, entry_date, exit_date) VALUES (?, 'moneycontrol', ?, ?, ?)",
                  (sid, symbol, came, left))
    for day in ("2026-12-30", *m.DAYS):
        for symbol in ("AAA", "OLD", "GONE"):
            c.execute("INSERT INTO technical_signals (symbol, date, screener_bull_count, screener_streak_days) VALUES (?, ?, 9, 9)", (symbol, day))
        c.execute("INSERT INTO technical_signals (symbol, date) VALUES ('NEVER', ?)", (day,))
    c.commit()

    ops, _ = m.plan(c)
    counted = [c.execute(o.count_sql, o.params).fetchone()[0] for o in ops]
    assert counted == [3, 3]
    assert [c.execute(o.apply_sql, o.params).rowcount for o in ops] == counted

    got = {(r[0], str(r[1])[:10]): tuple(r)[2:] for r in c.execute(
        "SELECT symbol, date, screener_bull_count, screener_streak_days FROM technical_signals").fetchall()}
    assert got[("AAA", "2026-12-31")] == (1, 2)          # the list joined on 1 January is not known yet
    assert got[("AAA", "2027-01-01")] == (2, 3)
    assert got[("OLD", "2026-12-31")] == got[("GONE", "2026-12-31")] == got[("NEVER", "2026-12-31")] == (None, None)
    assert got[("AAA", "2026-12-30")] == (9, 9)          # another day is left alone
    assert [c.execute(o.count_sql, o.params).fetchone()[0] for o in m.plan(c)[0]] == [0, 0]


def test_option_values_of_the_next_session_are_removed_with_their_copies(pg_db_conn):
    import repair_option_rows_of_the_next_session as m
    c = pg_db_conn
    for symbol, day, fetched in (("LATE", "2026-08-24", "2026-08-25T09:50:48"), ("LATE", "2026-12-16", "2026-12-17T06:04:12"),
                                 ("GOOD", "2026-12-16", "2026-12-16T15:48:27"),          # the same evening
                                 ("LATE", "2026-12-17", "2026-12-17T14:52:00")):
        c.execute("INSERT INTO stock_option_features (symbol, date, spot, atm_iv, fetched_at) VALUES (?, ?, 100, 0.3, ?)", (symbol, day, fetched))
        c.execute("INSERT INTO stock_options_oi (symbol, date, expiry, call_oi, atm_iv, fetched_at) VALUES (?, ?, '2026-12-29', 7, 0.3, ?)",
                  (symbol, day, "2026-08-24 15:07+00" if day == "2026-08-24" else fetched + "+00"))   # August's own row is right
        c.execute("INSERT INTO technical_signals (symbol, date, expected_move_pct, stock_gex_proxy, call_wall_dist_pct, atm_iv, iv_rank, "
                  "iv_hv_ratio, pcr_oi) VALUES (?, ?, 1, 2, 3, 0.3, 0.5, 1.5, 6)", (symbol, day))
        c.execute("INSERT INTO feature_store (symbol, date, timeframe, iv_rank, call_wall_dist_pct, pcr_oi) VALUES (?, ?, '1d', 0.5, 3, 6)", (symbol, day))
    c.commit()
    ops, _ = m.plan(c)
    counted = [c.execute(o.count_sql, o.params).fetchone()[0] for o in ops]
    assert [c.execute(o.apply_sql, o.params).rowcount for o in ops] == counted and sum(counted) == 7

    def row(symbol, day):
        return tuple(c.execute(
            "SELECT t.expected_move_pct, t.stock_gex_proxy, t.call_wall_dist_pct, t.atm_iv, t.iv_rank, t.iv_hv_ratio, t.pcr_oi, f.iv_rank, "
            "f.call_wall_dist_pct, f.pcr_oi, o.atm_iv, o.call_oi, (SELECT count(*) FROM stock_option_features x WHERE x.symbol = t.symbol "
            "AND x.date = t.date) FROM technical_signals t JOIN feature_store f USING (symbol, date) JOIN stock_options_oi o USING (symbol, date) "
            "WHERE t.symbol = ? AND t.date = ?", (symbol, day)).fetchone())
    whole = pytest.approx((1, 2, 3, 0.3, 0.5, 1.5, 6, 0.5, 3, 6, 0.3, 7, 1))
    assert row("LATE", "2026-08-24") == pytest.approx((None, None, None, 0.3, 0.5, 1.5, 6, 0.5, None, 6, 0.3, 7, 0))
    assert row("LATE", "2026-12-16") == (None, None, None, None, None, None, 6, None, None, 6, None, 7, 0)
    assert row("GOOD", "2026-12-16") == whole and row("LATE", "2026-12-17") == whole
    assert not m.plan(c)[0]


def _foreign_setup(c):
    """ALIEN carries another company's quotes on 20 days, near its own price on the 4th and 5th, its own price from the 21st on."""
    for i, day in enumerate(DAYS):
        c.execute("INSERT INTO nse_universe_history (date, symbol, series, prev_close, low, high, close) "
                  "VALUES (?, 'ALIEN', 'EQ', 100, 98, 102, 100)", (day,))
        near = 1 if i == 3 else 1.1 if i == 4 else None
        _quote(c, "ALIEN", day, 100 if i >= 20 else 100 * (near or 3), None, pe=20 + i)
        _quote(c, "RIGHT", day, 100 + i, 100 + i, pe=20 + i)
        c.execute("UPDATE technical_signals SET pe_ttm = 99, pe_pct_rank_252d = 99 WHERE date = ?", (day,))
    _quote(c, "EARLY", "2026-06-29", 300, 100)                                # before the period the owner approved
    c.execute("UPDATE trendlyne_pe_history SET pe_ttm = 7 WHERE symbol = 'ALIEN' AND date = ?", (DAYS[2],))
    c.execute("INSERT INTO nse_stocks (symbol, name, mcsymbol) VALUES ('SELMC', 'SEL', 'SMC01'), ('ASHIKA', 'Ashika', 'NEW')")
    c.commit()


def _apply(c, ops):
    return [c.execute(o.apply_sql, o.params).rowcount for o in ops]


def test_only_quotes_far_from_the_exchange_price_are_removed_by_default(pg_db_conn):
    import repair_another_companys_mc_quotes as m
    c = pg_db_conn
    _foreign_setup(c)
    ops, _ = m.plan(c)
    counted = [c.execute(o.count_sql, o.params).fetchone()[0] for o in ops]
    assert counted == [17, 18, 18, 18]
    assert _apply(c, ops) == counted
    assert _left(c, "ALIEN") == [DAYS[3], DAYS[4], *DAYS[20:]]
    assert _left(c, "ALIEN", "trendlyne_pe_history") == [*DAYS[2:5], *DAYS[20:]]     # the third day's value came from elsewhere
    assert _left(c, "RIGHT") == DAYS and _left(c, "EARLY") == ["2026-06-29"]
    assert tuple(c.execute("SELECT mc_consensus_pe, mc_circuit_dist_pct FROM technical_signals WHERE symbol = 'ALIEN' AND date = ?",
                           (DAYS[0],)).fetchone()) == (None, 5)
    assert m.plan(c)[0] == []


def test_the_whole_wrong_stretch_its_values_and_its_code_are_corrected(pg_db_conn):
    import repair_another_companys_mc_quotes as m
    c = pg_db_conn
    _foreign_setup(c)
    _apply(c, m.plan(c, rest=True)[0])
    assert _left(c, "ALIEN") == DAYS[20:] and _left(c, "RIGHT") == DAYS
    rows = {(r[0], str(r[1])[:10]): tuple(r)[2:] for r in c.execute(
        "SELECT symbol, date, pe_ttm, pe_pct_rank_252d, mc_consensus_pe, mc_circuit_dist_pct FROM technical_signals").fetchall()}
    assert rows[("ALIEN", DAYS[0])] == (None, None, None, 5)
    assert rows[("ALIEN", DAYS[2])][0] == 7                                   # a value from elsewhere still counts
    assert rows[("ALIEN", DAYS[24])] == (44, 100, 11.5, 5)                    # ranked over what is left
    assert rows[("RIGHT", DAYS[24])] == (99, 99, 11.5, 5)
    assert dict(map(tuple, c.execute("SELECT symbol, mcsymbol FROM nse_stocks").fetchall())) == {"SELMC": "SMC05", "ASHIKA": "NEW"}
    assert not any(c.execute(o.count_sql, o.params).fetchone()[0] for o in m.plan(c, rest=True)[0])


@pytest.mark.parametrize("name", ["repair_another_companys_mc_quotes", "repair_frozen_mc_quotes", "repair_list_features_after_empty_download",
                                  "repair_values_from_frozen_mc_quotes", "repair_option_rows_of_the_next_session"])
def test_apply_is_refused_without_a_dump(pg_db_conn, name):
    assert __import__(name).main(["--apply"], conn=pg_db_conn) == 2
