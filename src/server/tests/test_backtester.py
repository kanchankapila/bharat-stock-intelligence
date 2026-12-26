import math
import sys
import os
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))
from src.server.backtester import Backtester, INITIAL_CAPITAL


def _bt() -> Backtester:
    """Construct a Backtester without opening a DB connection. simulate_trades / compute_atr
    are pure and never touch self.conn; the db_compat migration removed the old db_path
    constructor arg, so we skip __init__ rather than connect to a real database."""
    return Backtester.__new__(Backtester)


def _make_signals(symbol='AAPL', signal_date='2024-01-01', stop_loss=90.0, target_price=None, horizon_days=15):
    return pd.DataFrame([{
        'symbol': symbol,
        'signal_date': pd.Timestamp(signal_date),
        'signal_score': 5,
        'entry_price_ref': 100.0,
        'stop_loss': stop_loss,
        'target_price': target_price,
        'signals_json': '[]',
        'nifty_regime': 'BULL',
        'adx': 25.0,
        'horizon_days': horizon_days,
    }])


def _make_ohlcv(symbol='AAPL', dates=None, opens=None, highs=None, lows=None, closes=None):
    dates  = dates  or ['2024-01-01', '2024-01-02', '2024-01-20']
    opens  = opens  or [100.0, 102.0, 110.0]
    highs  = highs  or [105.0, 106.0, 115.0]
    lows   = lows   or [98.0,  100.0, 108.0]
    closes = closes or [104.0, 103.0, 112.0]
    df = pd.DataFrame({
        'symbol': symbol,
        'date':   pd.to_datetime(dates),
        'open':   opens,
        'high':   highs,
        'low':    lows,
        'close':  closes,
        'volume': [1_000_000] * len(dates),
    })
    return {symbol: df}


class TestPositionSizing:
    """Position size must be initial_capital / max_positions, not cash / remaining_slots."""

    def test_fixed_fraction_of_initial_capital(self):
        bt = _bt()
        signals = _make_signals(horizon_days=2)  # 3rd bar = 2nd session after the signal; horizons count sessions (AF-20261117)
        ohlcv = _make_ohlcv()
        max_pos = 10
        capital = 1_000_000.0

        trade_log, _ = bt.simulate_trades(
            signals, ohlcv, max_positions=max_pos, initial_capital=capital,
            slippage_bps=0, stop_loss_pct=7.0, commission_bps=0,
        )
        assert len(trade_log) == 1
        trade = trade_log[0]
        # entry is next-day open = 102.0; target allocation = 100_000
        expected_shares = math.floor(100_000.0 / 102.0)  # = 980
        # Allow ±1 share for rounding
        assert abs(trade['shares'] - expected_shares) <= 1

    def test_position_size_not_dependent_on_depleted_cash(self):
        """Open 5 positions; the 6th should still get initial_capital/max_positions allocation."""
        signals_rows = []
        ohlcv_dict = {}
        max_pos = 10
        capital = 1_000_000.0

        for i in range(6):
            sym = f'SYM{i}'
            signals_rows.append({
                'symbol': sym,
                'signal_date': pd.Timestamp('2024-01-01'),
                'signal_score': 5,
                'entry_price_ref': 100.0,
                'stop_loss': 90.0,
                'target_price': None,
                'signals_json': '[]',
                'nifty_regime': 'BULL',
                'adx': 25.0,
                'horizon_days': 2,  # 3rd bar = 2nd session after the signal; horizons count sessions (AF-20261117)
            })
            ohlcv_dict[sym] = pd.DataFrame({
                'symbol': sym,
                'date':   pd.to_datetime(['2024-01-01', '2024-01-02', '2024-02-15']),
                'open':   [100.0, 100.0, 105.0],
                'high':   [105.0, 105.0, 110.0],
                'low':    [95.0,  95.0,  100.0],
                'close':  [104.0, 104.0, 108.0],
                'volume': [1_000_000, 1_000_000, 1_000_000],
            })

        signals = pd.DataFrame(signals_rows)
        bt = _bt()
        trade_log, _ = bt.simulate_trades(
            signals, ohlcv_dict, max_positions=max_pos, initial_capital=capital,
            slippage_bps=0, stop_loss_pct=7.0, commission_bps=0,
        )
        shares_list = [t['shares'] for t in trade_log]
        # All allocations should be equal (same target capital, same entry price)
        assert len(set(shares_list)) == 1, f"Unequal position sizes: {shares_list}"


class TestGapDownStop:
    """When a stock opens below the stop-loss, fill at open (not the SL price)."""

    def test_stop_triggered_at_exact_sl(self):
        """Intraday low hits SL but open is above SL — fill at SL."""
        bt = _bt()
        signals = _make_signals(stop_loss=95.0)
        ohlcv = _make_ohlcv(
            dates=['2024-01-01', '2024-01-02', '2024-01-03'],
            opens=[100.0, 97.0,  97.0],   # open above SL on day 2
            highs=[105.0, 98.0,  98.0],
            lows= [98.0,  94.0,  94.0],   # low dips below SL on day 2
            closes=[104.0, 96.0, 96.0],
        )
        trade_log, _ = bt.simulate_trades(
            signals, ohlcv, max_positions=10, initial_capital=1_000_000,
            slippage_bps=0, stop_loss_pct=7.0, commission_bps=0,
        )
        stop_trades = [t for t in trade_log if t['outcome'] == 'STOP_LOSS']
        assert len(stop_trades) == 1
        assert stop_trades[0]['exit_price'] == pytest.approx(95.0, abs=0.01)

    def test_gap_down_stop_fills_at_open(self):
        """Stock gaps down below SL overnight — fill at open, not SL price."""
        bt = _bt()
        signals = _make_signals(stop_loss=95.0)
        ohlcv = _make_ohlcv(
            dates=['2024-01-01', '2024-01-02', '2024-01-03'],
            opens=[100.0, 88.0,  88.0],   # gap-down open at 88 (below SL of 95)
            highs=[105.0, 90.0,  90.0],
            lows= [98.0,  86.0,  86.0],
            closes=[104.0, 89.0, 89.0],
        )
        trade_log, _ = bt.simulate_trades(
            signals, ohlcv, max_positions=10, initial_capital=1_000_000,
            slippage_bps=0, stop_loss_pct=7.0, commission_bps=0,
        )
        stop_trades = [t for t in trade_log if t['outcome'] == 'STOP_LOSS']
        assert len(stop_trades) == 1
        # Must fill at 88 (open), NOT at 95 (stop price)
        assert stop_trades[0]['exit_price'] == pytest.approx(88.0, abs=0.01)


class TestCommission:
    """Commission is deducted on both entry and exit; PnL reflects it."""

    def test_commission_reduces_net_pnl(self):
        bt_no_comm  = _bt()
        bt_with_comm = _bt()
        signals  = _make_signals(horizon_days=2)  # 3rd bar = 2nd session after the signal; horizons count sessions (AF-20261117)
        ohlcv    = _make_ohlcv()

        log_no_comm, _  = bt_no_comm.simulate_trades(
            signals, ohlcv, max_positions=10, initial_capital=1_000_000,
            slippage_bps=0, stop_loss_pct=7.0, commission_bps=0,
        )
        log_with_comm, _ = bt_with_comm.simulate_trades(
            signals, ohlcv, max_positions=10, initial_capital=1_000_000,
            slippage_bps=0, stop_loss_pct=7.0, commission_bps=25,
        )
        assert log_no_comm, "Expected at least one trade"
        assert log_with_comm, "Expected at least one trade"
        # Net PnL with commission must be strictly less than without
        assert log_with_comm[0]['pnl'] < log_no_comm[0]['pnl']


def _run(bt, signals, ohlcv):
    return bt.simulate_trades(signals, ohlcv, max_positions=10, initial_capital=1_000_000,
                              slippage_bps=0, stop_loss_pct=7.0, commission_bps=0)[0]


class TestCircuitLocks:
    """AF-20261117: a lock was detected only when O=H=L AND volume == 0, but a locked NSE stock
    still trades volume at the limit, so the check almost never fired and the backtest filled
    buys at limit-up opens and exited stops through limit-down bars."""

    def test_upper_lock_with_volume_blocks_entry(self):
        ohlcv = _make_ohlcv(dates=['2024-01-01', '2024-01-02', '2024-01-03'],
                            opens=[100.0, 105.0, 106.0], highs=[101.0, 105.0, 107.0],
                            lows=[99.0, 105.0, 105.0], closes=[100.0, 105.0, 106.0])
        signals = _make_signals(stop_loss=90.0)
        signals['horizon_days'] = 1  # an entered trade closes inside the fixture
        assert _run(_bt(), signals, ohlcv) == []

    def test_lower_lock_with_volume_defers_the_stop(self):
        ohlcv = _make_ohlcv(dates=['2024-01-01', '2024-01-02', '2024-01-03', '2024-01-04'],
                            opens=[100.0, 100.0, 90.0, 88.0], highs=[101.0, 101.0, 90.0, 89.0],
                            lows=[99.0, 99.0, 90.0, 86.0], closes=[100.0, 100.0, 90.0, 88.0])
        stops = [t for t in _run(_bt(), _make_signals(stop_loss=95.0), ohlcv) if t['outcome'] == 'STOP_LOSS']
        assert len(stops) == 1
        assert stops[0]['exit_date'].startswith('2024-01-04')
        assert stops[0]['exit_price'] == pytest.approx(88.0, abs=0.01)

    def test_flat_bar_below_prior_close_still_fills_a_buy(self):
        ohlcv = _make_ohlcv(dates=['2024-01-01', '2024-01-02', '2024-01-03'],
                            opens=[100.0, 96.0, 97.0], highs=[101.0, 96.0, 98.0],
                            lows=[99.0, 96.0, 96.0], closes=[100.0, 96.0, 97.0])
        signals = _make_signals(stop_loss=90.0)
        signals['horizon_days'] = 1
        log = _run(_bt(), signals, ohlcv)
        assert len(log) == 1 and log[0]['entry_price'] == pytest.approx(96.0, abs=0.1)


def test_horizon_counts_trading_sessions_not_calendar_days():
    """AF-20261117: the live resolver exits on the h-th session after the signal
    (_nth_session_after); the backtester counted calendar days, so a 10-day hold ended on
    the 8th session and backtest and live win rates were not comparable."""
    dates = [d.strftime('%Y-%m-%d') for d in pd.bdate_range('2024-01-01', '2024-01-26')]
    n = len(dates)
    ohlcv = _make_ohlcv(dates=dates, opens=[100.0] * n, highs=[101.0] * n,
                        lows=[99.0] * n, closes=[100.0] * n)
    signals = _make_signals(stop_loss=90.0)
    signals['horizon_days'] = 10
    log = _run(_bt(), signals, ohlcv)
    assert len(log) == 1
    assert log[0]['exit_date'].startswith('2024-01-15')  # 10th session after 2024-01-01
    assert log[0]['holding_days'] == 10


@pytest.mark.parametrize('h', [5, 15, 30])
def test_exit_pad_covers_a_session_horizon_opened_on_the_last_day(h):
    """AF-20261117: horizons count sessions, so the history pad past a window must span h
    sessions plus a holiday cluster; `h + 10` calendar days left 30-session holds unclosed."""
    from src.server.backtester import _exit_pad_days
    for start in pd.date_range('2024-01-01', '2024-12-31', freq='7D'):
        holidays = 5  # e.g. a Diwali/Holi week inside the hold
        last = pd.bdate_range(start, periods=h + holidays + 1)[-1]
        assert (last - start).days <= _exit_pad_days(h)


# ── AF-20261227-05: cost, timing and metric definitions ──────────────────────

FLAT = dict(max_positions=10, initial_capital=1_000_000, stop_loss_pct=50.0)


def _sim(ohlcv, commission=0, slippage=0, horizon=2, bt=None):
    return (bt or _bt()).simulate_trades(_make_signals(stop_loss=1.0, horizon_days=horizon), ohlcv,
                                         commission_bps=commission, slippage_bps=slippage, **FLAT)


def _flat(n=3, closes=None):
    c = closes or [100.0] * n
    o = _make_ohlcv(dates=[str(d.date()) for d in pd.bdate_range('2024-01-01', periods=len(c))],
                       opens=[100.0] * len(c), highs=[max(101.0, x + 1) for x in c],
                       lows=[min(99.0, x - 1) for x in c], closes=c)
    return {s: d.assign(volume=10**9) for s, d in o.items()}      # deep market: no impact charge


def test_commission_is_one_round_trip_not_two():
    log, _ = _sim(_flat(), commission=40)
    assert log[0]['return_pct'] == pytest.approx(-0.40, abs=0.01)


def test_slippage_is_paid_on_the_exit_too():
    log, _ = _sim(_flat(), slippage=15)
    assert log[0]['return_pct'] == pytest.approx(-0.30, abs=0.01)


def test_equity_does_not_move_before_the_entry_session():
    """Bought at Tuesday's open (100); Monday's close of 150 is not this position's price."""
    _, eq = _sim(_flat(closes=[150.0, 100.0, 100.0]))
    assert eq.iloc[0] == pytest.approx(1_000_000)


def test_a_day_without_a_bar_is_marked_at_the_last_close():
    o = _flat(closes=[100.0, 120.0, 120.0, 120.0])
    o['CAL'] = _flat(4)[next(iter(o))].assign(symbol='CAL')       # keeps the calendar complete
    sym = next(s for s in o if s != 'CAL')
    o[sym] = o[sym].drop(index=2).reset_index(drop=True)
    _, eq = _sim(o, horizon=5)
    assert eq.iloc[2] == pytest.approx(eq.iloc[1])


def test_a_position_still_open_at_the_end_is_in_the_trade_log():
    log, eq = _sim(_flat(closes=[100.0, 100.0, 80.0]), horizon=30)
    assert len(log) == 1 and log[0]['return_pct'] == pytest.approx(-20.0)
    assert eq.iloc[-1] == pytest.approx(1_000_000 + log[0]['pnl'])


def test_shares_bought_on_the_ex_date_do_not_earn_the_dividend(pg_db_conn):
    pg_db_conn.execute("INSERT INTO corporate_actions (symbol, ex_date, action_type, amount) VALUES (?, '2024-01-02', 'DIVIDEND', 5)",
                       (next(iter(_flat())),))
    pg_db_conn.commit()
    bt = _bt()
    bt.conn = pg_db_conn
    log, _ = _sim(_flat(), bt=bt)
    assert log[0]['return_pct'] == pytest.approx(0.0, abs=0.01)


def _stats(rets, equity=None):
    log = [{'return_pct': r, 'holding_days': 5} for r in rets]
    eq = equity if equity is not None else pd.Series(
        [100.0, 101.0, 100.5, 102.0], index=pd.bdate_range('2024-01-01', periods=4))
    return Backtester.compute_stats(log, eq, pd.Series(dtype=float), 100.0)


def test_win_rate_and_profit_factor_count_every_trade():
    s = _stats([0.5, 0.5, 2.0, -0.6])
    assert s['win_rate'] == 0.75 and s['win_count'] == 3 and s['loss_count'] == 1
    assert s['profit_factor'] == pytest.approx(5.0)


def test_profit_factor_is_unknown_without_a_loss():
    assert _stats([0.5, 2.0])['profit_factor'] is None


def test_sortino_uses_the_whole_window(monkeypatch):
    monkeypatch.setattr(sys.modules[Backtester.__module__], 'get_risk_free_annual', lambda: 0.0)
    eq = pd.Series(100 * np.cumprod([1, 1.01, 0.99, 1.01, 1.01]), index=pd.bdate_range('2024-01-01', periods=5))
    r = np.array([0.01, -0.01, 0.01, 0.01])
    want = r.mean() / math.sqrt((np.minimum(r, 0) ** 2).mean()) * math.sqrt(252)
    assert _stats([1.0, -1.0], eq)['sortino_ratio'] == pytest.approx(want, rel=1e-3)
