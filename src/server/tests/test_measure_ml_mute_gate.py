"""AF-20261227-25: planted cases for scripts/measure_ml_mute_gate.py."""
import importlib.util
import os

import numpy as np
import pandas as pd

_P = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'scripts', 'measure_ml_mute_gate.py')
_s = importlib.util.spec_from_file_location('measure_ml_mute_gate', _P)
m = importlib.util.module_from_spec(_s)
_s.loader.exec_module(m)
W = {'SIDEWAYS': {'confluence': 0.5, 'technical': 0.3, 'ml': 0.2}}


def _world(ml_knows, seed=7):
    rng, rows = np.random.default_rng(seed), []
    for d in range(30):
        ret = rng.normal(0, 0.03, 200)
        p = ret + rng.normal(0, 0.03, 200) if ml_knows else rng.normal(0, 1, 200)
        rows.append(pd.DataFrame({'d': f'2027-01-{d + 1:02d}', 'symbol': [f'S{i}' for i in range(200)], 'regime': 'SIDEWAYS',
                                  'conf': rng.normal(0, 1, 200), 'tech': rng.normal(0, 1, 200), 'p': p, 'ret': ret}))
    return pd.concat(rows, ignore_index=True)


def test_a_useful_ml_order_shows_as_a_gain_and_noise_does_not():
    good = m.compare(_world(True), W)
    assert m.nw_t(good.icB - good.icA) > 5 and (good.topB - good.topA).mean() > 0
    noise = [m.nw_t(r.icB - r.icA) for r in (m.compare(_world(False, s), W) for s in range(12))]
    assert abs(np.mean(noise)) < 1.2                                            # one draw has an sd of 1.4


def test_a_stock_without_an_ml_score_keeps_its_place_in_the_blend():
    day = pd.DataFrame({'conf': [1.0, 2.0, 3.0], 'tech': [1.0, 2.0, 3.0], 'p': [np.nan] * 3})
    assert list(m.blend(day, W['SIDEWAYS'], True)) == list(m.blend(day, W['SIDEWAYS'], False))
