"""scripts/measure_two_day_probability.py: arm A is the higher of this and the previous SESSION, arm B this session."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'scripts'))
from measure_two_day_probability import arms  # noqa: E402


def test_the_previous_session_is_used_across_a_weekend_and_older_ones_are_not():
    days = ['2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22']
    p = pd.DataFrame([('X', d, v) for d, v in zip(days, [.9, .6, .5, .7])], columns=['symbol', 'd', 'p'])
    x = arms(p, days).set_index('d')
    assert list(x.a) == [.9, .9, .6, .7]
    assert list(x.p) == [.9, .6, .5, .7]
    assert list(x.older) == [False, True, True, False]
