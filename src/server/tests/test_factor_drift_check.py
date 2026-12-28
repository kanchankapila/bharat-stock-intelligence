"""factor_drift_check must see what factor_backtest.py writes to stderr, and must not give a verdict on a few periods.

Since 2026-08-19 factor_backtest.py prints per-factor FAILED lines and skipped-data WARNINGs to stderr, while the
drift check read stdout only, so a crashed factor never appeared in RUN INTEGRITY (found 2026-12-21).
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

import factor_backtest  # noqa: E402
import factor_drift_check as fdc  # noqa: E402

STDOUT = '[FactorBacktest] price panel: 3037 symbols\n[\n  {\n    "factor": "momentum_12_1",\n    "excess_t_stat": 1.1\n  }\n]\n'
STDERR = ('[FactorBacktest] WARNING: insider_trades unavailable (relation does not exist); skipped.\n'
          '[FactorBacktest] insider_net: FAILED -- \'insider_net\'\n')


def test_failed_and_warning_lines_on_stderr_are_reported(monkeypatch):
    monkeypatch.setattr(fdc.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=STDOUT, stderr=STDERR))
    results, problems = fdc.run_panel()
    assert results == [{"factor": "momentum_12_1", "excess_t_stat": 1.1}]
    assert any("insider_net: FAILED" in p for p in problems), problems
    assert any("insider_trades unavailable" in p for p in problems), problems


def row(t, periods):
    return {"factor": "f", "excess_t_stat": t, "net_excess_vs_universe_pct": 0.0, "periods": periods}


def test_period_floor_is_the_one_factor_backtest_uses():
    assert fdc.MIN_PERIODS == factor_backtest.MIN_PERIODS_FOR_VERDICT


def test_too_few_periods_gets_no_verdict():
    bonf = fdc.bonferroni_t(89)
    assert fdc.verdict(-4.0, bonf, periods=4) == "LOW_DATA"
    assert fdc.verdict(-4.0, bonf, periods=19) == "LOW_DATA"
    assert fdc.verdict(-4.0, bonf, periods=20) == "BONFERRONI_NEG"
    assert fdc.verdict(-4.0, bonf) == "BONFERRONI_NEG"


def test_low_data_factor_reaching_the_floor_is_a_verdict_change():
    pad = [{"factor": f"x{i}", "excess_t_stat": 0.0, "net_excess_vs_universe_pct": 0.0, "periods": 60} for i in range(88)]
    changes, _, _ = fdc.diff([row(-4.0, 4), *pad], [row(-4.0, 20), *pad])
    assert len(changes) == 1 and "LOW_DATA -> BONFERRONI_NEG" in changes[0], changes
    changes, drifts, _ = fdc.diff([row(-4.0, 4), *pad], [row(1.0, 5), *pad])
    assert not changes and not drifts, (changes, drifts)
