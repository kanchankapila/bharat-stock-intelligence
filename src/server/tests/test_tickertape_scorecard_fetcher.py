import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import tickertape_scorecard_fetcher as tsf
from pg_test_support import pg_memory_conn


def _score_category(name, tag):
    return {"name": name, "tag": tag, "type": "score", "score": {"value": None}}


def _non_score_category(name, tag):
    return {"name": name, "tag": tag, "type": "entryPoint"}


class TestComputeOrdinalScores:
    def test_maps_low_avg_high_to_0_1_2(self):
        data = [_score_category("Performance", "Low"), _score_category("Valuation", "Avg"), _score_category("Growth", "High")]
        result = tsf.compute_ordinal_scores(data)

        assert result["performance"] == {"score_value": 0, "score_label": "Low"}
        assert result["valuation"] == {"score_value": 1, "score_label": "Avg"}
        assert result["growth"] == {"score_value": 2, "score_label": "High"}

    def test_ignores_non_score_type_categories(self):
        data = [_score_category("Performance", "Low"), _non_score_category("Entry point", "Good"), _non_score_category("Red flags", "Low")]
        result = tsf.compute_ordinal_scores(data)

        assert "entry point" not in result
        assert "red flags" not in result
        assert "performance" in result

    def test_unrecognized_tag_gets_none_score_value_but_keeps_label(self):
        data = [_score_category("Growth", "Unusual")]
        result = tsf.compute_ordinal_scores(data)

        assert result["growth"] == {"score_value": None, "score_label": "Unusual"}

    def test_empty_input_returns_empty_dict(self):
        assert tsf.compute_ordinal_scores([]) == {}
        assert tsf.compute_ordinal_scores(None) == {}

    def test_category_name_is_lowercased_for_score_type_key(self):
        data = [_score_category("Profitability", "High")]
        result = tsf.compute_ordinal_scores(data)
        assert "profitability" in result
        assert "Profitability" not in result


# proprietary_scores_history is shared by four vendors. The weekly skip read it without a
# source filter, so any vendor's fresh row marked a stock done and Tickertape was never fetched.
@pytest.mark.parametrize("row_source,expected", [("niftytrader", ["RELIANCE"]), ("tickertape", [])])
def test_weekly_skip_counts_only_tickertapes_own_rows(monkeypatch, row_source, expected):
    conn = pg_memory_conn()
    conn.execute("CREATE TABLE proprietary_scores_history (symbol TEXT, date TEXT, source TEXT)")
    conn.execute("INSERT INTO proprietary_scores_history VALUES (?, ?, ?)",
                 ("RELIANCE", date.today().isoformat(), row_source))
    conn.commit()
    fetched = []
    monkeypatch.setattr(tsf, "connect", lambda: conn)
    monkeypatch.setattr(tsf, "load_stocks", lambda *_: [("RELIANCE", "RELI")])
    monkeypatch.setattr(tsf, "fetch_scorecard", lambda sid, session: fetched.append("RELIANCE"))
    monkeypatch.setattr(sys, "argv", ["tickertape_scorecard_fetcher.py"])
    tsf.main()
    assert fetched == expected
