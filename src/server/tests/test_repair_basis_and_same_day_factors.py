"""AF-20261224-97 and AF-20261224-61: the two one-off repairs, run end to end on a throwaway schema."""
import importlib.util
import os
import sys

import pytest

from pg_test_support import write_fake_dump

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))


def _load(name):
    sys.path.insert(0, os.path.join(REPO, 'scripts', 'repair'))
    spec = importlib.util.spec_from_file_location(name, os.path.join(REPO, 'scripts', 'repair', f'{name}.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _factors(conn):
    return {r[0]: round(r[1], 5) for r in conn.execute("SELECT symbol, factor FROM ohlcv_adjustment_factors").fetchall()}


def test_only_a_factor_that_misses_one_of_two_same_day_actions_becomes_the_product(pg_conn, tmp_path, capsys):
    m = _load('repair_same_day_action_factors')
    pg_conn.execute("CREATE TABLE ohlcv_adjustment_factors (symbol TEXT, ex_date TEXT, factor REAL, source TEXT, PRIMARY KEY (symbol, ex_date))")
    pg_conn.execute("CREATE TABLE stock_corporate_action_history (symbol TEXT, action_type TEXT, record_date DATE, ratio_text TEXT, ratio_factor REAL)")
    pg_conn.execute("CREATE TABLE nse_universe_history (symbol TEXT, date DATE, close REAL, prev_close REAL)")
    d = '2026-12-23'
    for sym, split, bonus, stored, source, move in [
            ('BOSCHLTD', 0.2, 0.25, 0.2, 'mc_corporate_action', 0.06),        # the split alone is stored
            ('RIGHT', 0.2, 0.25, 0.05, 'mc_corporate_action', 0.05),
            ('OTHERSRC', 0.2, 0.25, 0.2, 'tej_action', 0.05),
            ('SPLITONLY', 0.2, 0.25, 0.2, 'mc_corporate_action', 0.2),        # prices moved by the split alone
            ('OLDTWICE', 0.5, 0.5, 0.5, 'mc_corporate_action', None),         # may be one action listed twice
            ('OLDPAIR', 0.1, 0.5, 0.1, 'mc_corporate_action', None)]:
        pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES (?,?,?,?)", (sym, d, stored, source))
        pg_conn.execute("INSERT INTO stock_corporate_action_history VALUES (?,'split',?,'s',?), (?,'bonus',?,'b',?)", (sym, d, split, sym, d, bonus))
        if move:
            pg_conn.execute("INSERT INTO nse_universe_history VALUES (?,?,?,1000)", (sym, d, 1000 * move))
    pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('TEMBO','2026-08-05',0.10398,'declared_action_seam')")
    pg_conn.commit()
    before = _factors(pg_conn)
    sets = ['--set', 'TEMBO:2026-08-05:0.10398:0.1']
    assert m.main(sets, conn=pg_conn) == 0
    assert _factors(pg_conn) == before                                      # a dry-run writes nothing
    apply = [*sets, '--apply', '--dump-path', write_fake_dump(tmp_path, 'ohlcv_adjustment_factors')]
    assert m.main(apply, conn=pg_conn) == 0
    assert _factors(pg_conn) == {**before, 'BOSCHLTD': 0.05, 'OLDPAIR': 0.05, 'TEMBO': 0.1}
    capsys.readouterr()
    assert m.main(apply, conn=pg_conn) == 0
    assert 'nothing to correct' in capsys.readouterr().out                  # a second run finds nothing


def test_a_reviewed_factor_can_be_added_and_a_false_one_is_out_of_the_weekly_scans_reach(pg_conn, tmp_path):
    """GRAUWEIL 2026-04-20: 0.6 is the price after 30 months off NSE, not an action. The weekly scan rewrites every row
    whose source is still its own, so a row set to 1 without a new source would be 0.6 again on Saturday."""
    m = _load('repair_same_day_action_factors')
    pg_conn.execute("CREATE TABLE ohlcv_adjustment_factors (symbol TEXT, ex_date DATE, factor REAL, source TEXT, PRIMARY KEY (symbol, ex_date))")
    pg_conn.execute("CREATE TABLE stock_corporate_action_history (symbol TEXT, record_date DATE, ratio_factor REAL, ratio_text TEXT, action_type TEXT)")
    pg_conn.execute("CREATE TABLE nse_universe_history (symbol TEXT, date DATE, close REAL, prev_close REAL)")
    pg_conn.execute("INSERT INTO ohlcv_adjustment_factors VALUES ('GRAUWEIL','2026-04-20',0.6,'bhavcopy_prev_close'), "
                    "('HELD','2021-09-27',0.5,'tej_action')")
    pg_conn.commit()
    args = ['--set', 'GRAUWEIL:2026-04-20:0.6:1:reviewed_no_action', '--set', 'BHARTIARTL:2021-09-27:none:0.981571:nse_rights_terp',
            '--set', 'HELD:2021-09-27:none:0.9:nse_rights_terp', '--apply', '--dump-path', write_fake_dump(tmp_path, 'ohlcv_adjustment_factors')]
    for _ in range(2):
        assert m.main(args, conn=pg_conn) == 0
        got = {r[0]: (str(r[1])[:10], round(r[2], 6), r[3]) for r in pg_conn.execute(
            "SELECT symbol, ex_date, factor, source FROM ohlcv_adjustment_factors").fetchall()}
        assert got == {'GRAUWEIL': ('2026-04-20', 1.0, 'reviewed_no_action'), 'BHARTIARTL': ('2021-09-27', 0.981571, 'nse_rights_terp'),
                       'HELD': ('2021-09-27', 0.5, 'tej_action')}


def test_basis_is_rebuilt_from_the_next_contract_and_a_row_without_a_future_goes(pg_conn, tmp_path):
    m = _load('repair_nifty_basis_history')
    pg_conn.execute("CREATE TABLE macro_asset_prices (date DATE, symbol TEXT, close DOUBLE PRECISION, PRIMARY KEY (date, symbol))")
    pg_conn.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE, close DOUBLE PRECISION)")
    pg_conn.execute("CREATE TABLE stock_futures_eod_history (symbol TEXT, trade_date DATE, expiry DATE, instrument TEXT, close DOUBLE PRECISION, settle DOUBLE PRECISION)")
    for day, basis in [('2026-12-24', -59.2), ('2026-11-24', 9.0), ('2026-08-03', 3.0), ('2026-12-28', 7.0)]:
        for sym, v in (('NIFTY_BASIS_PCT', basis), ('NIFTY_CONTANGO', 0.0), ('INDIA_VIX', 14.0)):
            pg_conn.execute("INSERT INTO macro_asset_prices VALUES (?,?,?)", (day, sym, v))
        pg_conn.execute("INSERT INTO stock_ohlcv VALUES ('NIFTY50',?,25000)", (day,))
    for day, expiry, settle in [('2026-12-24', '2026-12-29', 25050), ('2026-12-24', '2027-01-26', 25200),
                                ('2026-11-24', '2026-11-24', 25000), ('2026-11-24', '2026-12-29', 24900)]:  # expiry day: next contract
        pg_conn.execute("INSERT INTO stock_futures_eod_history VALUES ('NIFTY',?,?,'IDX',1,?)", (day, expiry, settle))
    pg_conn.commit()
    args = ['--apply', '--dump-path', write_fake_dump(tmp_path, 'macro_asset_prices')]
    assert m.main(args, conn=pg_conn) == 0
    got = {(str(r[0]), r[1]): r[2] for r in pg_conn.execute("SELECT date, symbol, close FROM macro_asset_prices").fetchall()}
    assert got[('2026-12-24', 'NIFTY_BASIS_PCT')] == pytest.approx(0.2 * 365 / 5)
    assert got[('2026-11-24', 'NIFTY_BASIS_PCT')] == pytest.approx(-0.4 * 365 / 35, abs=1e-4)
    assert got[('2026-12-24', 'NIFTY_CONTANGO')] == 1.0 and got[('2026-11-24', 'NIFTY_CONTANGO')] == 0.0
    assert ('2026-08-03', 'NIFTY_BASIS_PCT') not in got and ('2026-08-03', 'NIFTY_CONTANGO') not in got
    assert got[('2026-12-28', 'NIFTY_BASIS_PCT')] == 7.0                    # written by the corrected fetcher
    assert sum(1 for k in got if k[1] == 'INDIA_VIX') == 4


def test_rescale_changes_only_the_reviewed_range_and_only_once(pg_conn, tmp_path, capsys):
    m = _load('repair_rescale_segment')
    pg_conn.execute("CREATE TABLE stock_ohlcv (symbol TEXT, date DATE, open DOUBLE PRECISION, high DOUBLE PRECISION, "
                    "low DOUBLE PRECISION, close DOUBLE PRECISION, volume BIGINT)")
    for sym, day, close in [('TEMBO', '2021-02-01', 5.0), ('TEMBO', '2026-08-04', 59.7), ('TEMBO', '2026-08-05', 65.9), ('OTHER', '2026-08-04', 59.7)]:
        pg_conn.execute("INSERT INTO stock_ohlcv VALUES (?,?,?,?,?,?,1000)", (sym, day, close, close, close, close))
    pg_conn.commit()
    args = ['--segment', 'TEMBO:2020-01-01:2026-08-04:0.5:2026-08-04:59.70', '--apply', '--dump-path', write_fake_dump(tmp_path, 'stock_ohlcv')]
    for _ in range(2):                                                      # the second run must find the anchor moved
        assert m.main(args, conn=pg_conn) == 0
        rows = {(r[0], str(r[1])): (r[2], r[3]) for r in pg_conn.execute("SELECT symbol, date, close, volume FROM stock_ohlcv").fetchall()}
        assert rows == {('TEMBO', '2021-02-01'): (2.5, 2000), ('TEMBO', '2026-08-04'): (29.85, 2000),
                        ('TEMBO', '2026-08-05'): (65.9, 1000), ('OTHER', '2026-08-04'): (59.7, 1000)}
    assert 'skipped' in capsys.readouterr().out
    with pytest.raises(ValueError):
        m.parse_segment('TEMBO:2020-01-01:2026-08-04:0.5:2026-08-05:65.9')
