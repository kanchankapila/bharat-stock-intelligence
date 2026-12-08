import numpy as np
import pandas as pd
import pytest

from generated_strategy import (
    add_gap_up_candidates,
    backtest_9ema,
    select_gap_up_candidates,
    swing_strategy_9ema,
)
from reel_to_strategy import clean_generated_code


def _bars() -> pd.DataFrame:
    data = pd.DataFrame(
        {
            "Open": np.full(14, 100.0),
            "High": np.full(14, 101.0),
            "Low": np.full(14, 99.0),
            "Close": np.full(14, 100.0),
            "Volume": np.full(14, 100_000),
            "Gap_Up_Pct": np.zeros(14),
        },
        index=pd.date_range("2026-01-01", periods=14, freq="B"),
    )
    data.loc[data.index[9], ["High", "Close"]] = [107.0, 106.0]
    data.loc[data.index[10], ["Open", "High", "Low", "Close"]] = [101.5, 103.0, 100.0, 102.5]
    return data


def test_entry_requires_five_percent_gap_candidate_and_waits_for_pullback():
    bars = _bars()
    bars.loc[bars.index[9], "Gap_Up_Pct"] = 5.0

    result = swing_strategy_9ema(bars)

    assert result["Signal"].iloc[9] == 0
    assert result["Signal"].iloc[10] == 1
    assert result["Position"].iloc[10] == 1


def test_close_momentum_without_five_percent_gap_candidate_does_not_start_setup():
    bars = _bars()
    bars.loc[bars.index[9], ["High", "Close"]] = [107.0, 106.0]

    result = swing_strategy_9ema(bars)

    assert result["Signal"].eq(1).sum() == 0


def test_five_percent_opening_gap_candidate_qualifies_as_momentum():
    bars = _bars()
    bars.loc[bars.index[9], ["Open", "Close"]] = [106.0, 100.0]
    bars.loc[bars.index[9], "Gap_Up_Pct"] = 6.0

    result = swing_strategy_9ema(bars)

    assert result["Daily_Return_Pct"].iloc[9] == 0
    assert result["Gap_Return_Pct"].iloc[9] == pytest.approx(6)
    assert bool(result["Momentum_Event"].iloc[9])
    assert result["Entry_Signal"].iloc[10] == 1


def test_existing_five_percent_gap_candidate_runs_without_news_input():
    bars = _bars()
    bars.loc[bars.index[9], ["Open", "High", "Low", "Close"]] = [
        105.2, 107.0, 104.0, 106.0
    ]
    gap_data = pd.DataFrame(
        [
            {
                "source": "calc_gap_up",
                "trade_date": bars.index[9].strftime("%Y-%m-%d"),
                "symbol": "TEST",
                "metric_value": 5.2,
            },
            {
                "source": "calc_gap_up",
                "trade_date": bars.index[9].strftime("%Y-%m-%d"),
                "symbol": "OTHER",
                "metric_value": 8.0,
            },
            {
                "source": "calc_gap_up",
                "trade_date": bars.index[10].strftime("%Y-%m-%d"),
                "symbol": "TEST",
                "metric_value": 4.99,
            },
            {
                "source": "nteod_gap_up",
                "trade_date": bars.index[10].strftime("%Y-%m-%d"),
                "symbol": "TEST",
                "metric_value": 99.0,
            },
        ]
    )
    bars = add_gap_up_candidates(bars, gap_data, symbol="test")

    result = swing_strategy_9ema(bars)

    assert bars["Gap_Up_Pct"].iloc[9] == 5.2
    assert bars["Gap_Up_Pct"].iloc[10] == 0.0
    assert bool(result["Momentum_Event"].iloc[9])
    assert result["Entry_Signal"].iloc[10] == 1


def test_gap_candidate_selector_uses_calc_metric_and_inclusive_threshold():
    gap_data = pd.DataFrame(
        [
            {"source": "calc_gap_up", "trade_date": "2026-01-02", "symbol": "test", "metric_value": 5.0},
            {"source": "calc_gap_up", "trade_date": "2026-01-02", "symbol": "LOW", "metric_value": 4.99},
            {"source": "nteod_gap_up", "trade_date": "2026-01-02", "symbol": "VENDOR", "metric_value": 25.0},
        ]
    )

    candidates = select_gap_up_candidates(gap_data)

    assert candidates.to_dict("records") == [
        {"trade_date": "2026-01-02", "symbol": "TEST", "Gap_Up_Pct": 5.0}
    ]


def test_pullback_setup_expires_after_five_sessions():
    bars = _bars()
    extra_dates = pd.bdate_range(bars.index[-1] + pd.offsets.BDay(1), periods=2)
    extra = pd.DataFrame(
        {
            "Open": [100.0, 99.0],
            "High": [101.0, 102.0],
            "Low": [99.0, 90.0],
            "Close": [100.0, 101.0],
            "Volume": [100_000, 100_000],
            "Gap_Up_Pct": [0.0, 0.0],
        },
        index=extra_dates,
    )
    bars = pd.concat([bars, extra])
    bars.loc[bars.index[10:15], ["Open", "High", "Low", "Close"]] = [
        [100.0, 101.0, 99.0, 100.0]
    ] * 5

    result = swing_strategy_9ema(bars)

    assert result["Entry_Signal"].sum() == 0


def test_backtest_enters_next_open_and_fills_gapped_stop_at_open():
    bars = _bars()
    bars.loc[bars.index[9], "Gap_Up_Pct"] = 5.0
    bars.loc[bars.index[11], ["Open", "High", "Low", "Close"]] = [102.0, 103.0, 100.0, 102.0]
    bars.loc[bars.index[12], ["Open", "High", "Low", "Close"]] = [98.0, 100.0, 97.0, 98.5]

    result = backtest_9ema(bars, cost_bps_per_side=25)

    assert len(result["trades"]) == 1
    trade = result["trades"][0]
    assert trade["entry_date"] == bars.index[11]
    assert trade["entry_price"] == 102.0
    assert trade["exit_date"] == bars.index[12]
    assert trade["exit_price"] == 98.0
    assert trade["exit_reason"] == "stop_loss"
    net_factor = (98.0 / 102.0) * (1 - 0.0025) / (1 + 0.0025)
    assert trade["net_return_pct"] == pytest.approx((net_factor - 1) * 100)


def test_ema_close_exit_fills_at_the_following_open():
    bars = _bars()
    bars.loc[bars.index[9], "Gap_Up_Pct"] = 5.0
    bars.loc[bars.index[11], ["Open", "High", "Low", "Close"]] = [102.0, 103.0, 100.0, 102.0]
    bars.loc[bars.index[12], ["Open", "High", "Low", "Close"]] = [101.0, 102.0, 99.0, 99.5]
    bars.loc[bars.index[13], ["Open", "High", "Low", "Close"]] = [98.5, 100.0, 98.4, 99.0]

    result = backtest_9ema(bars)

    assert len(result["trades"]) == 1
    trade = result["trades"][0]
    assert trade["exit_signal_date"] == bars.index[12]
    assert trade["exit_date"] == bars.index[13]
    assert trade["exit_price"] == 98.5
    assert trade["exit_reason"] == "ema_close"


def test_generator_strips_only_real_code_fences_and_rejects_invalid_python():
    code = "```python\nimport pandas as pd\n```"

    assert clean_generated_code(code) == "import pandas as pd"
    with pytest.raises(SyntaxError):
        clean_generated_code("import pandas as pd\nthis is not valid python")
