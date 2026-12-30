"""AF-20261230-22: the ranker filled a blank sector on the served table only, after the history rows were written."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import unified_ranker as U


def test_a_blank_sector_is_filled_and_a_known_one_is_kept():
    rows = [{"symbol": "A", "sector": None}, {"symbol": "B", "sector": "Unknown"}, {"symbol": "C", "sector": "Energy"},
            {"symbol": "D", "sector": None}, {"symbol": "E", "sector": ""}]
    U.fill_missing_sectors(rows, {"A": "Materials", "B": "Financials", "C": "Utilities", "E": "Unknown"})
    assert [r["sector"] for r in rows] == ["Materials", "Financials", "Energy", None, None]


def test_the_fill_runs_before_either_table_is_written():
    src = open(U.__file__, encoding="utf-8").read()
    body = src[src.index("def run("):] if "def run(" in src else src
    at = body.index("fill_missing_sectors(results, sector_map)")
    assert at < body.index("INSERT INTO unified_recommendations\n") < body.index("INSERT INTO unified_recommendations_history\n")
