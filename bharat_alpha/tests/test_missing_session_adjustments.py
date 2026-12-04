"""AF-20261203-14: a session alpha does not hold must not become thousands of corporate actions.

`derive_adjustments` compares NSE's PREV_CLOSE with the instrument's last STORED bar, so when a session
is missing every stock's next bar "implies" a factor equal to the missing day's move, which then erases
that day from history. Live 2026-12-03: 9,906 of 10,153 `nse_prev_close` rows sat on six such dates (91% of
all names on 2026-09-16). A real ex-date touches about 1% of names at most. The upsert never deleted, so storing the
missing session afterwards would have left the false rows and applied the move twice.
"""
import pytest

SKIP = 20


def _sim():
    from bharat_alpha.sim import simulate
    return simulate(n_stocks=40, n_days=30, seed=13)


def _ingest(conn, sim, dates):
    from bharat_alpha.ingest.base import run_connector
    from bharat_alpha.ingest.sources.nse_bhavcopy import NseBhavcopy
    for d in dates:
        run_connector(conn, NseBhavcopy(), d, raw=sim.bhavcopies[d])


def _derive(conn):
    from bharat_alpha.marketdata import derive_adjustments, flag_suspect_bars
    flag_suspect_bars(conn)
    derive_adjustments(conn)
    conn.commit()


def _per_date(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT ex_date, count(*) FROM alpha.adjustment GROUP BY 1")
        return dict(cur.fetchall())


def test_a_missing_session_derives_nothing_and_a_real_split_still_does(conn):
    sim = _sim()
    gap_next = sim.dates[SKIP + 1]
    _ingest(conn, sim, [d for d in sim.dates if d != sim.dates[SKIP]])
    _derive(conn)
    got = _per_date(conn)
    assert got.get(gap_next, 0) == 0, f"{got.get(gap_next)} factors invented after a missing session"
    split_day = sim.events["split"][1]
    assert split_day != gap_next and got.get(split_day) == 1


def test_rows_the_bars_no_longer_support_are_purged_and_other_sources_survive(conn):
    sim = _sim()
    _ingest(conn, sim, sim.dates)
    day = sim.dates[SKIP + 1]
    with conn.cursor() as cur:
        cur.execute("SELECT instrument_id FROM alpha.daily_bar WHERE trade_date = %s ORDER BY 1 LIMIT 3", (day,))
        a, b, c = [r[0] for r in cur.fetchall()]
        for iid, src in ((a, "nse_prev_close"), (b, "legacy_ohlcv_implied"), (c, "nse_pr_bc_observed_gap")):
            cur.execute("INSERT INTO alpha.adjustment (instrument_id, ex_date, factor, source) VALUES (%s, %s, 0.9, %s)",
                        (iid, day, src))
    _derive(conn)
    with conn.cursor() as cur:
        cur.execute("SELECT source FROM alpha.adjustment WHERE ex_date = %s ORDER BY 1", (day,))
        assert [r[0] for r in cur.fetchall()] == ["legacy_ohlcv_implied", "nse_pr_bc_observed_gap"]


def test_a_windowed_run_leaves_older_rows_alone(conn):
    from bharat_alpha.marketdata import derive_adjustments
    sim = _sim()
    _ingest(conn, sim, sim.dates)
    with conn.cursor() as cur:
        cur.execute("SELECT instrument_id FROM alpha.daily_bar WHERE trade_date = %s ORDER BY 1 LIMIT 1", (sim.dates[5],))
        iid = cur.fetchone()[0]
        cur.execute("INSERT INTO alpha.adjustment (instrument_id, ex_date, factor, source) VALUES (%s, %s, 0.9, 'nse_prev_close')",
                    (iid, sim.dates[5]))
    derive_adjustments(conn, sim.dates[10])
    conn.commit()
    assert _per_date(conn).get(sim.dates[5]) == 1


def test_one_stock_missing_one_bar_gets_no_factor_and_adjacent_split_still_does(conn):
    # The per-instrument form of the same gap, far under the 2% share: live 2026-12-04, 149 of the 155
    # surviving rows compared PREV_CLOSE with a bar 1 to 92 sessions old.
    sim = _sim()
    _ingest(conn, sim, sim.dates)
    split_iid_day = sim.events["split"][1]
    day, after = sim.dates[SKIP], sim.dates[SKIP + 1]
    with conn.cursor() as cur:
        cur.execute("""SELECT b.instrument_id FROM alpha.daily_bar b WHERE b.trade_date = %s
                       AND NOT EXISTS (SELECT 1 FROM alpha.daily_bar x WHERE x.instrument_id = b.instrument_id
                                        AND x.trade_date = %s AND abs(x.prev_close / b.close - 1) > 0.002)
                       ORDER BY 1 LIMIT 1""", (day, after))
        iid = cur.fetchone()[0]
        cur.execute("DELETE FROM alpha.daily_bar WHERE instrument_id = %s AND trade_date = %s", (iid, day))
        cur.execute("""UPDATE alpha.daily_bar SET prev_close = 1.05 * (SELECT close FROM alpha.daily_bar
                       WHERE instrument_id = %s AND trade_date = %s), close = 1.05 * close, open = 1.05 * open,
                       high = 1.05 * high, low = 1.05 * low WHERE instrument_id = %s AND trade_date = %s""",
                    (iid, sim.dates[SKIP - 1], iid, after))
        assert cur.rowcount == 1
    _derive(conn)
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM alpha.adjustment WHERE instrument_id = %s AND ex_date = %s", (iid, after))
        assert cur.fetchone()[0] == 0, "a factor was inferred across a bar this stock is missing"
    assert _per_date(conn).get(split_iid_day) == 1


def test_a_large_prev_close_gap_the_ex_date_close_ignores_is_not_a_factor(conn):
    # Live TVVISION 2023-10-12: closes 4.00 then 4.05, NSE PREV_CLOSE 2.55, no action anywhere. A real
    # action puts the ex-date close on the new basis (near PREV_CLOSE), not on the old one.
    sim = _sim()
    _ingest(conn, sim, sim.dates)
    day = sim.dates[SKIP]
    with conn.cursor() as cur:
        cur.execute("""SELECT b.instrument_id FROM alpha.daily_bar b WHERE b.trade_date = %s
                       AND NOT EXISTS (SELECT 1 FROM alpha.adjustment a WHERE a.instrument_id = b.instrument_id)
                       ORDER BY 1 LIMIT 1""", (day,))
        iid = cur.fetchone()[0]
        cur.execute("UPDATE alpha.daily_bar SET prev_close = prev_close * 0.64 WHERE instrument_id = %s AND trade_date = %s",
                    (iid, day))
    _derive(conn)
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM alpha.adjustment WHERE instrument_id = %s AND ex_date = %s", (iid, day))
        assert cur.fetchone()[0] == 0, "an exchange PREV_CLOSE typo became a 0.64 factor"
    assert _per_date(conn).get(sim.events["split"][1]) == 1
