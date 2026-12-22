"""factor_edge.py must not stamp USABLE on a panel that cannot support the estimate.

Measured live 2026-09-12 against factor_edge_history: of 895 current readings, 24 read USABLE.
Every one of those 24 failed at least one of two panel preconditions the harness never checked.

1. CROSS-SECTIONAL WIDTH. `pledge_chg_qoq`/`pledge_pct` read rank_IC +0.19 / AUC 0.605 on a
   universe of 26 SYMBOLS. `min_per_date` defaults to 10, so a 26-name panel sails through it.
   A rank IC across 26 names is not a cross-sectional factor reading, and factor_backtest.py --
   this repo's own arbiter -- forms top-50 portfolios, which that universe cannot fill.

2. OVERLAPPING FORWARD WINDOWS. `mf_big_fund_flow` read AUC 0.6203 on "33 dates" at h=21.
   Consecutive dates share 20 of their 21 forward days, so those 33 dates carry ~33/21 = 1.6
   INDEPENDENT observations, not 33. MIN_DATES_RELIABLE=20 was applied to the raw count, so the
   reading cleared a reliability bar it missed by more than a factor of ten. This is exactly why
   the same column reads AUC 0.4682 at h=10 and 0.6203 at h=21: the h=21 panel is noise with
   fewer effective points, not a longer-horizon signal.

Under the corrected count, 1 of those 24 survives -- `movement_probability`, which
ml-model-bugs.md already documents as a train/serve-skew artifact (AUC 0.894). So no legitimate
USABLE reading has ever been produced by this harness.

Negative control is the third test: a genuinely wide, genuinely long panel must STILL read
USABLE, or the guard is just a mute button (recurring-bugs.md: "a gate firing on ~100% of its
population carries zero information" -- an earlier draft of this guard keyed on within-symbol
variance and flagged 159 of ~165 columns, which is that defect).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np
import pandas as pd

import factor_edge as fe


def test_narrow_cross_section_is_not_usable():
    """26 symbols cannot produce a cross-sectional verdict, however good the numbers look."""
    vd = fe._verdict(mic=0.1915, ic_p=0.001, dates=45, symbols=26, horizon=21)
    assert vd != "USABLE", (
        f"a 26-symbol panel read {vd!r}; pledge_chg_qoq's real 2026-09-11 reading"
    )


def test_overlapping_windows_do_not_count_as_independent_dates():
    """33 daily dates at h=21 is ~1.6 independent observations, not 33."""
    vd = fe._verdict(mic=0.1877, ic_p=0.001, dates=33, symbols=1005, horizon=21)
    assert vd != "USABLE", (
        f"33 dates at h=21 read {vd!r}; that is 1.6 independent periods "
        f"against MIN_DATES_RELIABLE={fe.MIN_DATES_RELIABLE}"
    )
    assert fe._effective_dates(33, 21) < 2.0


def test_a_genuinely_powered_panel_still_reads_usable():
    """Non-vacuity control: the guard must not swallow a real result.

    500 daily dates at h=5 is 100 independent periods across 200 names -- if this reads
    anything but USABLE the guard has stopped discriminating and is a mute button.
    """
    vd = fe._verdict(mic=0.08, ic_p=0.001, dates=500, symbols=200, horizon=5)
    assert vd == "USABLE", f"a well-powered panel read {vd!r}"


def test_raw_date_count_alone_no_longer_clears_the_bar():
    """The exact shape of the bug: enough raw dates, nowhere near enough independent ones."""
    powered = fe._verdict(mic=0.08, ic_p=0.001, dates=500, symbols=200, horizon=5)
    same_dates_long_horizon = fe._verdict(mic=0.08, ic_p=0.001, dates=25, symbols=200, horizon=21)
    assert powered == "USABLE"
    assert same_dates_long_horizon == "LOW-DATA"


# AF-20261209-27 / -28: a session that yields no rank IC is not evidence, and the AUC is read per session.
def _panel(n_good, n_flat, n_syms=60, seed=0, level_shift=0.0):
    rng = np.random.default_rng(seed)
    out = []
    for i, d in enumerate(pd.bdate_range("2026-01-01", periods=n_good + n_flat)):
        fwd = rng.normal(size=n_syms)
        score = fwd * 0.5 + rng.normal(size=n_syms) if i < n_good else np.zeros(n_syms)
        out.append(pd.DataFrame({"date": d, "symbol": [f"S{j}" for j in range(n_syms)],
                                 "score": score + level_shift * i, "fwd_1": fwd}))
    df = pd.concat(out, ignore_index=True)
    df["xs_1"] = df.groupby("date")["fwd_1"].transform(lambda x: x - x.median())
    return df


def test_sessions_with_one_score_value_do_not_count_as_evidence():
    mic, _, _, dates, symbols, ic_p = fe._metrics(_panel(12, 20), "score", 1, 10, 100)
    assert dates == 12
    assert fe._verdict(mic, ic_p, dates, symbols, 1) == "LOW-DATA"


def test_every_session_counts_when_every_session_has_an_ic():
    mic, _, _, dates, symbols, ic_p = fe._metrics(_panel(32, 0), "score", 1, 10, 100)
    assert dates == 32
    assert fe._verdict(mic, ic_p, dates, symbols, 1) == "USABLE"


def test_auc_ignores_a_level_that_drifts_between_sessions():
    flat = fe._metrics(_panel(40, 0), "score", 1, 10, 100)
    drift = fe._metrics(_panel(40, 0, level_shift=5.0), "score", 1, 10, 100)
    assert abs(flat[0] - drift[0]) < 1e-9
    assert abs(flat[1] - drift[1]) < 1e-9
    assert flat[1] > 0.6
