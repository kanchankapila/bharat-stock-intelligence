import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import measure_retired_cs_ranker as M  # noqa: E402


def _panel(dates, signal):
    rng = np.random.default_rng(1)
    days = pd.date_range("2026-07-01", periods=dates, freq="B").strftime("%Y-%m-%d")
    d = pd.DataFrame([(f"S{i}", x) for x in days for i in range(150)], columns=["symbol", "date"])
    real, noise = rng.normal(size=len(d)), rng.normal(size=len(d))
    pred = d.assign(real=real, shuffled=rng.normal(size=len(d)))
    return pred, d.assign(ret=signal * real + noise)


def test_a_planted_signal_passes_and_noise_fails():
    assert M.grade(*_panel(110, 0.3))["verdict"] == "PASS"
    assert M.grade(*_panel(110, 0.0))["verdict"] == "FAIL"


def test_few_dates_are_low_data_even_with_a_signal():
    assert M.grade(*_panel(60, 0.3))["verdict"] == "LOW-DATA"
