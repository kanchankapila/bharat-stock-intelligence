import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import ownership_relative as own


def _rows():
    return pd.DataFrame([
        {"symbol": "A", "date": "2026-06-30", "mf_flow": 10.0, "sector": "IT"},
        {"symbol": "B", "date": "2026-06-30", "mf_flow": -5.0, "sector": "IT"},
        {"symbol": "C", "date": "2026-06-30", "mf_flow": 2.0, "sector": "BANK"},
        {"symbol": "D", "date": "2026-06-30", "mf_flow": 0.0, "sector": "BANK"},
    ])


def test_ranks_and_sector_demeans(monkeypatch):
    monkeypatch.setattr(own, "MIN_UNIVERSE", 3)
    monkeypatch.setattr(own, "MIN_SECTOR_SIZE", 2)
    out = own.build_ownership_features(_rows()).set_index("symbol")

    assert out.loc["A", "mf_flow_rank"] == 1.0        # highest flow that day
    assert out.loc["B", "mf_flow_rank"] == 0.25       # lowest of 4
    assert out.loc["A", "mf_flow_vs_sector"] == 7.5   # 10 - mean(10,-5)=2.5
    assert out.loc["B", "mf_flow_vs_sector"] == -7.5
    assert out.loc["C", "mf_flow_vs_sector"] == 1.0   # 2 - mean(2,0)=1


def test_one_huge_flow_does_not_move_the_whole_sector(monkeypatch):
    # A fund's first purchase is a change of thousands of percent; the sector mean read -4,200 for everyone else (AF-20261229-12).
    monkeypatch.setattr(own, "MIN_UNIVERSE", 3)
    monkeypatch.setattr(own, "MIN_SECTOR_SIZE", 3)
    rows = pd.DataFrame([{"symbol": s, "date": "2026-06-30", "mf_flow": f, "sector": "IT"}
                         for s, f in (("A", 1.0), ("B", 2.0), ("C", 400000.0))])
    out = own.build_ownership_features(rows).set_index("symbol")
    assert out.loc["A", "mf_flow_vs_sector"] == -1.0


def test_thin_day_and_small_sector_leave_features_na(monkeypatch):
    monkeypatch.setattr(own, "MIN_UNIVERSE", 5)     # only 4 names → rank NaN
    monkeypatch.setattr(own, "MIN_SECTOR_SIZE", 5)  # sectors of 2 → vs_sector NaN
    out = own.build_ownership_features(_rows())
    assert out.empty                                # nothing survives the how='all' dropna


def test_empty_input_returns_empty():
    assert own.build_ownership_features(pd.DataFrame()).empty
    assert own.build_ownership_features(pd.DataFrame(columns=["symbol", "date"])).empty


class TestOnlyChanged:
    """AF-20261217-13: the nightly step re-UPDATEd all ~29,700 stamped rows one at a time (152 s of a 300 s
    budget) although nearly every value already stored was identical."""

    def test_rewrites_only_rows_whose_stored_value_differs(self):
        import numpy as np
        from ownership_relative import only_changed

        feats = pd.DataFrame({
            "symbol": ["A", "B", "C", "D"],
            "date": ["2026-12-16"] * 4,
            "mf_flow_vs_sector": [0.1234567, 1.5, pd.NA, 2.0],
            "mf_flow_rank": [0.25, 0.5, 0.75, 1.0],
        })
        stored = pd.DataFrame({
            "symbol": ["A", "B", "C", "D"],
            "date": ["2026-12-16"] * 4,
            # A: identical once stored as float32 (REAL); B: differs; C: both NULL; D: stored NULL, computed value
            "cur_vs": [float(np.float32(0.1234567)), 9.9, None, None],
            "cur_rank": [0.25, 0.5, 0.75, 1.0],
        })
        out = only_changed(feats, stored)
        assert list(out["symbol"]) == ["B", "D"]

    def test_a_row_with_nothing_stored_yet_is_written(self):
        from ownership_relative import only_changed

        feats = pd.DataFrame({"symbol": ["A"], "date": ["2026-12-17"],
                              "mf_flow_vs_sector": [0.5], "mf_flow_rank": [0.5]})
        stored = pd.DataFrame({"symbol": [], "date": [], "cur_vs": [], "cur_rank": []})
        assert list(only_changed(feats, stored)["symbol"]) == ["A"]
