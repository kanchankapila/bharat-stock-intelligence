"""The data dictionary: shape is valid offline; every live table and column has an entry live."""
import json

import pytest

from ontology import dictionary


def _doc(**over):
    d = {"table": "t", "purpose": "p", "grain": "(symbol, date)", "category": "price",
         "status": "live", "producers": [], "source": "s", "training_use": "allowed",
         "scoring": {"verdict": "candidate", "reason": "r"},
         "columns": {"c": {"meaning": "m", "unit": None, "terminology": None,
                           "reference": None, "caveat": None}}}
    d.update(over)
    return d


def test_valid_doc_passes():
    assert dictionary.validate({"t": _doc()}) == []


@pytest.mark.parametrize("over,needle", [
    ({"category": "nope"}, "unknown category"),
    ({"training_use": "maybe"}, "unknown training_use"),
    ({"scoring": {"verdict": "candidate"}}, "scoring needs"),
    ({"columns": {"c": {"meaning": ""}}}, "needs keys"),
    ({"table": "other"}, "differ"),
])
def test_bad_doc_is_reported(over, needle):
    issues = dictionary.validate({"t": _doc(**over)})
    assert any(needle in i for i in issues), issues


def test_live_gaps_names_missing_and_stale():
    gaps = dictionary.live_gaps({"t": _doc()}, {"t": ["c", "new_col"], "u": ["x"]})
    assert gaps["undocumented_tables"] == ["u"]
    assert gaps["undocumented_columns"] == ["t.new_col"]
    assert gaps["entries_without_live_column"] == []


def test_committed_dictionary_is_valid():
    assert dictionary.validate(dictionary.load()) == []
