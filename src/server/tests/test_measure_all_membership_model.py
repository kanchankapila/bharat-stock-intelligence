import importlib.util
import os

import numpy as np
import pandas as pd

_p = os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts", "measure_all_membership_model.py")
_s = importlib.util.spec_from_file_location("measure_all_membership_model", _p)
T = importlib.util.module_from_spec(_s)
_s.loader.exec_module(T)


def test_arm_values_replace_the_stored_ones_and_missing_is_blank():
    rows = pd.DataFrame({"symbol": ["A", "A", "B"], "signal_date": ["2026-08-03", "2026-06-01", "2026-08-03"],
                         **{c: [9.0] * 3 for c in T.COLS}})
    hist = pd.DataFrame([{"symbol": "A", "date": "2026-08-03", "arm": arm, **{c: v for c in T.COLS}}
                         for arm, v in (("old", 1.0), ("all", 5.0))])
    got = T.with_arm(rows, hist, "all")[T.COLS[0]].tolist()
    assert got[0] == 5.0 and np.isnan(got[1]) and np.isnan(got[2])


def test_grading_finds_a_planted_better_arm_and_no_difference_for_a_copy():
    rng = np.random.default_rng(0)
    days = pd.bdate_range("2026-09-01", periods=60).strftime("%Y-%m-%d")
    ret = pd.DataFrame([(f"S{i}", d, r) for d in days for i, r in enumerate(rng.normal(size=150))], columns=["symbol", "date", "ret"])
    old = rng.normal(size=len(ret))
    res = T.grade(ret[["symbol", "date"]].assign(old=old, all=old + 0.3 * ret["ret"], no_et=old), ret)
    assert res["all_minus_old"]["eligible"] and res["all_minus_old"]["t"] > 5
    assert res["no_et_minus_old"]["mean"] == 0 and not res["no_et_minus_old"]["eligible"]


def test_blocks_are_the_second_half_in_order():
    days = pd.bdate_range("2026-06-01", periods=120).strftime("%Y-%m-%d").tolist()
    b = T.blocks(days)
    kept = [d for d in days if d >= "2026-07-01"]
    assert len(b) == 5 and b[0][0] == kept[len(kept) // 2] and b[-1][1] == kept[-1] and all(x[1] < y[0] for x, y in zip(b, b[1:]))
