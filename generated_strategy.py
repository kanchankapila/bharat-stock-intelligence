"""9-EMA swing signals and a one-stock historical replay.

The inputs must use a consistent, corporate-action-correct price basis.
Gap-up candidates come from the existing local calc_gap_up snapshots. This
module does not fetch live data or place broker orders.
"""

import argparse
from typing import Any

import numpy as np
import pandas as pd

_REQUIRED_COLUMNS = (
    "Open", "High", "Low", "Close", "Volume", "Gap_Up_Pct"
)
_GAP_DATA_COLUMNS = ("source", "trade_date", "symbol", "metric_value")


def select_gap_up_candidates(
    gap_data: pd.DataFrame,
    *,
    min_gap_pct: float = 5.0,
) -> pd.DataFrame:
    """Select local computed opening-gap candidates from mover_snapshots rows."""
    if not isinstance(gap_data, pd.DataFrame):
        raise TypeError("gap_data must be a pandas DataFrame")
    missing = [column for column in _GAP_DATA_COLUMNS if column not in gap_data.columns]
    if missing:
        raise ValueError(f"Missing gap data columns: {', '.join(missing)}")
    if not np.isfinite(min_gap_pct) or min_gap_pct <= 0:
        raise ValueError("min_gap_pct must be finite and positive")

    candidates = gap_data.loc[
        gap_data["source"].eq("calc_gap_up"), list(_GAP_DATA_COLUMNS)
    ].copy()
    if candidates.empty:
        return pd.DataFrame(columns=["trade_date", "symbol", "Gap_Up_Pct"])

    trade_dates = pd.to_datetime(candidates["trade_date"], errors="raise")
    if trade_dates.isna().any():
        raise ValueError("calc_gap_up rows must have a trade date")
    candidates["trade_date"] = trade_dates.dt.strftime("%Y-%m-%d")
    candidates["symbol"] = candidates["symbol"].astype("string").str.strip().str.upper()
    if candidates["symbol"].isna().any() or candidates["symbol"].eq("").any():
        raise ValueError("calc_gap_up rows must have a symbol")

    candidates["Gap_Up_Pct"] = pd.to_numeric(
        candidates["metric_value"], errors="raise"
    )
    if candidates["Gap_Up_Pct"].isna().any() or not np.isfinite(
        candidates["Gap_Up_Pct"].to_numpy(dtype=float)
    ).all():
        raise ValueError("calc_gap_up percentages must be finite")
    if candidates.duplicated(["trade_date", "symbol"]).any():
        raise ValueError("gap data must be unique by session and symbol")

    candidates = candidates.loc[
        candidates["Gap_Up_Pct"] >= min_gap_pct,
        ["trade_date", "symbol", "Gap_Up_Pct"],
    ]
    return candidates.sort_values(["trade_date", "symbol"]).reset_index(drop=True)


def add_gap_up_candidates(
    bars: pd.DataFrame,
    gap_data: pd.DataFrame,
    *,
    symbol: str,
    min_gap_pct: float = 5.0,
) -> pd.DataFrame:
    """Attach selected calc_gap_up events to one stock's daily bars."""
    if not isinstance(bars, pd.DataFrame):
        raise TypeError("bars must be a pandas DataFrame")
    if not isinstance(bars.index, pd.DatetimeIndex):
        raise TypeError("The bars index must contain session dates")
    ticker = str(symbol).strip().upper()
    if not ticker:
        raise ValueError("symbol must be a non-empty NSE ticker")

    candidates = select_gap_up_candidates(gap_data, min_gap_pct=min_gap_pct)
    candidate_gaps = candidates.loc[candidates["symbol"].eq(ticker)].set_index(
        "trade_date"
    )["Gap_Up_Pct"]
    result = bars.copy()
    result["Gap_Up_Pct"] = (
        pd.Series(bars.index.strftime("%Y-%m-%d"), index=bars.index)
        .map(candidate_gaps)
        .fillna(0.0)
        .to_numpy(dtype=float)
    )
    return result


def _validated_bars(data: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(data, pd.DataFrame):
        raise TypeError("data must be a pandas DataFrame")
    missing = [column for column in _REQUIRED_COLUMNS if column not in data.columns]
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")
    if not isinstance(data.index, pd.DatetimeIndex):
        raise TypeError("The index must contain session dates")
    if not data.index.is_unique or not data.index.is_monotonic_increasing:
        raise ValueError("Rows must have a unique, ascending date index")

    bars = data.copy()
    numeric_columns = ("Open", "High", "Low", "Close", "Volume", "Gap_Up_Pct")
    for column in numeric_columns:
        bars[column] = pd.to_numeric(bars[column], errors="raise")
    numeric_values = bars.loc[:, numeric_columns].to_numpy(dtype=float)
    if not np.isfinite(numeric_values).all():
        raise ValueError("OHLCV and gap percentages must be finite")
    if (bars.loc[:, ["Open", "High", "Low", "Close"]] <= 0).any().any():
        raise ValueError("OHLC prices must be positive")
    if (bars["Volume"] < 0).any():
        raise ValueError("Volume cannot be negative")
    if (
        (bars["High"] < bars[["Open", "Close", "Low"]].max(axis=1)).any()
        or (bars["Low"] > bars[["Open", "Close", "High"]].min(axis=1)).any()
    ):
        raise ValueError("OHLC values do not form valid daily bars")
    return bars


def swing_strategy_9ema(
    data: pd.DataFrame,
    *,
    min_gap_pct: float = 5.0,
    max_setup_age: int = 5,
    swing_lookback: int = 5,
    stop_buffer_pct: float = 1.0,
    near_ema_pct: float = 1.0,
    min_body_ratio: float = 0.6,
) -> pd.DataFrame:
    """Return end-of-day signals for a 9-EMA swing setup.

    Gap_Up_Pct must come from the existing calc_gap_up snapshots. Signals are
    decided at the close; use backtest_9ema for next-session entries and
    conservative stop fills.
    """
    if not np.isfinite(min_gap_pct) or min_gap_pct <= 0:
        raise ValueError("min_gap_pct must be finite and positive")
    if max_setup_age < 1 or swing_lookback < 1:
        raise ValueError("Setup age and swing lookback must be at least one")
    if not 0 <= stop_buffer_pct < 100:
        raise ValueError("stop_buffer_pct must be in [0, 100)")
    if near_ema_pct < 0 or not 0 <= min_body_ratio <= 1:
        raise ValueError("Invalid EMA proximity or candle body ratio")

    bars = _validated_bars(data)
    bars["EMA_9"] = bars["Close"].ewm(
        span=9, adjust=False, min_periods=9
    ).mean()
    prior_close = bars["Close"].shift(1)
    bars["Daily_Return_Pct"] = (bars["Close"] / prior_close - 1) * 100
    bars["Gap_Return_Pct"] = (bars["Open"] / prior_close - 1) * 100
    bars["Momentum_Event"] = bars["Gap_Up_Pct"].ge(min_gap_pct)
    bars["Signal"] = 0
    bars["Entry_Signal"] = 0
    bars["Exit_Signal"] = 0
    bars["Exit_Reason"] = ""
    bars["Position"] = 0
    bars["Stop_Loss"] = np.nan

    setup_deadline = -1
    in_position = False
    stop_loss = np.nan
    for i in range(len(bars)):
        ema = bars["EMA_9"].iloc[i]
        if in_position:
            if bars["Low"].iloc[i] <= stop_loss:
                bars.iloc[i, bars.columns.get_loc("Signal")] = -1
                bars.iloc[i, bars.columns.get_loc("Exit_Signal")] = 1
                bars.iloc[i, bars.columns.get_loc("Exit_Reason")] = "stop_loss"
                in_position = False
                stop_loss = np.nan
            elif bars["Close"].iloc[i] < ema:
                bars.iloc[i, bars.columns.get_loc("Signal")] = -1
                bars.iloc[i, bars.columns.get_loc("Exit_Signal")] = 1
                bars.iloc[i, bars.columns.get_loc("Exit_Reason")] = "ema_close"
                in_position = False
                stop_loss = np.nan
            else:
                bars.iloc[i, bars.columns.get_loc("Position")] = 1
                bars.iloc[i, bars.columns.get_loc("Stop_Loss")] = stop_loss
        elif setup_deadline >= i and pd.notna(ema):
            low = bars["Low"].iloc[i]
            open_price = bars["Open"].iloc[i]
            close = bars["Close"].iloc[i]
            high = bars["High"].iloc[i]
            candle_range = high - low
            body_ratio = (close - open_price) / candle_range if candle_range else 0
            touched_ema = low <= ema <= close
            strong_green_near_ema = (
                close > open_price
                and body_ratio >= min_body_ratio
                and abs(close - ema) / ema * 100 <= near_ema_pct
            )
            if i <= setup_deadline and (touched_ema or strong_green_near_ema):
                first_low = max(0, i - swing_lookback + 1)
                stop_loss = (
                    bars["Low"].iloc[first_low : i + 1].min()
                    * (1 - stop_buffer_pct / 100)
                )
                bars.iloc[i, bars.columns.get_loc("Signal")] = 1
                bars.iloc[i, bars.columns.get_loc("Entry_Signal")] = 1
                bars.iloc[i, bars.columns.get_loc("Position")] = 1
                bars.iloc[i, bars.columns.get_loc("Stop_Loss")] = stop_loss
                in_position = True
                setup_deadline = -1

        if not in_position and setup_deadline < i:
            setup_deadline = -1
        if bars["Momentum_Event"].iloc[i]:
            setup_deadline = i + max_setup_age

    return bars


def _record_trade(
    trades: list[dict[str, Any]],
    position: dict[str, Any],
    *,
    exit_date: Any,
    exit_price: float,
    exit_signal_date: Any,
    exit_reason: str,
    cost_bps_per_side: float,
) -> None:
    cost_fraction = cost_bps_per_side / 10_000
    gross_factor = exit_price / position["entry_price"]
    net_factor = gross_factor * (1 - cost_fraction) / (1 + cost_fraction)
    trades.append(
        {
            "entry_signal_date": position["entry_signal_date"],
            "entry_date": position["entry_date"],
            "entry_price": position["entry_price"],
            "exit_signal_date": exit_signal_date,
            "exit_date": exit_date,
            "exit_price": exit_price,
            "stop_loss": position["stop_loss"],
            "exit_reason": exit_reason,
            "gross_return_pct": (gross_factor - 1) * 100,
            "net_return_pct": (net_factor - 1) * 100,
        }
    )


def backtest_9ema(
    data: pd.DataFrame,
    *,
    cost_bps_per_side: float = 25.0,
    min_gap_pct: float = 5.0,
    max_setup_age: int = 5,
    swing_lookback: int = 5,
    stop_buffer_pct: float = 1.0,
    near_ema_pct: float = 1.0,
    min_body_ratio: float = 0.6,
) -> dict[str, Any]:
    """Replay one stock using next-open entries and conservative stop fills.

    A stop crossed at the open fills at the open; otherwise a touched stop fills
    at its level. EMA-close exits fill at the next session's open. Open trades
    are returned separately and excluded from closed-trade statistics.
    """
    if not 0 <= cost_bps_per_side < 10_000:
        raise ValueError("cost_bps_per_side must be in [0, 10000)")
    signals = swing_strategy_9ema(
        data,
        min_gap_pct=min_gap_pct,
        max_setup_age=max_setup_age,
        swing_lookback=swing_lookback,
        stop_buffer_pct=stop_buffer_pct,
        near_ema_pct=near_ema_pct,
        min_body_ratio=min_body_ratio,
    )
    trades: list[dict[str, Any]] = []
    skipped_entries: list[dict[str, Any]] = []
    position: dict[str, Any] | None = None
    pending_entry: dict[str, Any] | None = None
    pending_exit_date: Any = None

    for i, date in enumerate(signals.index):
        open_price = float(signals["Open"].iloc[i])
        low = float(signals["Low"].iloc[i])

        if position is not None and pending_exit_date is not None:
            _record_trade(
                trades,
                position,
                exit_date=date,
                exit_price=open_price,
                exit_signal_date=pending_exit_date,
                exit_reason="ema_close",
                cost_bps_per_side=cost_bps_per_side,
            )
            position = None
            pending_exit_date = None
            continue

        if position is None and pending_entry is not None:
            planned_entry = pending_entry
            pending_entry = None
            if open_price <= planned_entry["stop_loss"]:
                skipped_entries.append(
                    {
                        "entry_signal_date": planned_entry["entry_signal_date"],
                        "entry_date": date,
                        "reason": "open_at_or_below_stop",
                    }
                )
            else:
                position = {
                    **planned_entry,
                    "entry_date": date,
                    "entry_price": open_price,
                }
                if low <= position["stop_loss"]:
                    exit_price = (
                        open_price if open_price <= position["stop_loss"]
                        else position["stop_loss"]
                    )
                    _record_trade(
                        trades,
                        position,
                        exit_date=date,
                        exit_price=exit_price,
                        exit_signal_date=date,
                        exit_reason="stop_loss",
                        cost_bps_per_side=cost_bps_per_side,
                    )
                    position = None
                    continue

        if position is not None:
            if low <= position["stop_loss"]:
                exit_price = (
                    open_price if open_price <= position["stop_loss"]
                    else position["stop_loss"]
                )
                _record_trade(
                    trades,
                    position,
                    exit_date=date,
                    exit_price=exit_price,
                    exit_signal_date=date,
                    exit_reason="stop_loss",
                    cost_bps_per_side=cost_bps_per_side,
                )
                position = None
            elif signals["Exit_Reason"].iloc[i] == "ema_close":
                pending_exit_date = date
        elif signals["Entry_Signal"].iloc[i] == 1:
            pending_entry = {
                "entry_signal_date": date,
                "stop_loss": float(signals["Stop_Loss"].iloc[i]),
            }

    open_position = None
    if position is not None:
        open_position = {
            **position,
            "last_date": signals.index[-1],
            "last_close": float(signals["Close"].iloc[-1]),
            "exit_pending": pending_exit_date is not None,
        }
    return {
        "trades": trades,
        "skipped_entries": skipped_entries,
        "open_position": open_position,
        "pending_entry": pending_entry,
        "signals": signals,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Backtest the 9-EMA strategy on one stock's daily CSV."
    )
    parser.add_argument("csv_path", help="CSV with Date and OHLCV columns")
    parser.add_argument(
        "--gap-up-csv",
        required=True,
        help="mover_snapshots export; uses calc_gap_up.metric_value only",
    )
    parser.add_argument("--symbol", required=True, help="NSE ticker for the OHLCV CSV")
    parser.add_argument("--min-gap-pct", type=float, default=5.0)
    parser.add_argument("--cost-bps-per-side", type=float, default=25.0)
    args = parser.parse_args()

    bars = pd.read_csv(args.csv_path, parse_dates=["Date"]).set_index("Date")
    gap_data = pd.read_csv(args.gap_up_csv)
    bars = add_gap_up_candidates(
        bars, gap_data, symbol=args.symbol, min_gap_pct=args.min_gap_pct
    )
    result = backtest_9ema(
        bars,
        cost_bps_per_side=args.cost_bps_per_side,
        min_gap_pct=args.min_gap_pct,
    )
    print(
        "Input reminder: this tool does not verify price-adjustment basis or "
        "gap-snapshot completeness."
    )
    trades = pd.DataFrame(result["trades"])
    if trades.empty:
        print("No closed trades.")
    else:
        print(trades.to_string(index=False))
        returns = trades["net_return_pct"]
        print(f"Closed trades: {len(trades)}")
        print(f"Win rate: {(returns > 0).mean() * 100:.2f}%")
        print(f"Compounded net return: {((1 + returns / 100).prod() - 1) * 100:.2f}%")
    if result["open_position"] is not None:
        print(f"Open position: {result['open_position']}")
    if result["pending_entry"] is not None:
        print(f"Entry pending next session: {result['pending_entry']}")
    if result["skipped_entries"]:
        print(f"Skipped entries: {len(result['skipped_entries'])}")


if __name__ == "__main__":
    main()
