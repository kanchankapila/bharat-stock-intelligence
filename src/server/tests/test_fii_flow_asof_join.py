"""AF-20270102-26: a day needs only the flows published before it, not a flow row of its own."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import feature_engineering as fe


def _merged(monkeypatch, flow_days, days):
    flows = pd.DataFrame({"date": flow_days, "fii_net": [float(10 ** i) for i in range(len(flow_days))],
                          "dii_net": [1.0] * len(flow_days)})
    monkeypatch.setattr(fe, "_read_global", lambda sql: flows.copy())
    eng = fe.FeatureEngineer.__new__(fe.FeatureEngineer)
    return eng._merge_fii(pd.DataFrame(index=pd.to_datetime(days)))


def test_day_without_its_own_flow_row_still_gets_the_flows_before_it(monkeypatch):
    out = _merged(monkeypatch, ["2026-12-28", "2026-12-29", "2026-12-30"], ["2026-12-30", "2026-12-31"])
    assert out.loc["2026-12-31", "fii_3d_net"] == 111.0
    assert out.loc["2026-12-31", "dii_3d_net"] == 3.0
    assert pd.isna(out.loc["2026-12-30", "fii_3d_net"])  # only two earlier rows, and its own must not count


def test_a_stopped_flow_feed_reads_as_missing_not_current(monkeypatch):
    out = _merged(monkeypatch, ["2026-12-01", "2026-12-02", "2026-12-03"], ["2026-12-04", "2026-12-31"])
    assert out.loc["2026-12-04", "fii_3d_net"] == 111.0
    assert pd.isna(out.loc["2026-12-31", "fii_3d_net"])
