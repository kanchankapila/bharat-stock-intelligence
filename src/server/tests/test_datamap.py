"""The data map's hand-written lineage must match the code, and its completeness check must catch gaps. No database needed."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import build_datamap as bd  # noqa: E402

DICTIONARY = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (bd.SERVER / "ontology/dictionary").glob("*.json")}


def test_every_table_has_a_source_and_a_refresh_time_that_the_code_backs():
    line = bd.Lineage(DICTIONARY)
    for table in DICTIONARY:
        assert line.source(table).strip() and line.cadence(table).strip(), table


def test_a_citation_that_is_not_in_the_file_stops_the_build():
    with pytest.raises(SystemExit):
        bd.cite("nse_bhavcopy_fetcher.py~no-such-address.example")


CACHE = {"databases": [{"tables": {"public.t": {"columns": {"id": {}, "raw": {}}}},
                        "json": [{"schema": "public", "table": "t", "column": "raw", "shape_by": None,
                                  "shapes": {"": {"paths": {"a.b": {}, "[].c": {}}}}}]}]}


def _rows():
    row = dict.fromkeys(bd.FIELDS, "x") | {"schema.table": "public.t", "mapped_status": bd.UNUSED}
    return [row | {"column_or_json_path": c} for c in ("id", "raw", "raw.a.b", "raw[].c")]


def test_completeness_check_accepts_one_full_row_per_column_and_key():
    assert bd.verify(_rows(), CACHE) == []


@pytest.mark.parametrize("damage, said", [
    (lambda r: r.pop(), "missing"), (lambda r: r.append(r[0]), "2 rows"), (lambda r: r[0].update(unit_and_scale=" "), "empty unit_and_scale"),
    (lambda r: r[0].update(column_or_json_path="gone"), "not in the database"), (lambda r: r[0].update(mapped_status="Used"), "unknown status"),
])
def test_completeness_check_reports_each_kind_of_gap(damage, said):
    rows = _rows()
    damage(rows)
    assert any(said in b for b in bd.verify(rows, CACHE))


def test_sources_not_collected_have_a_verdict_and_a_meaning_and_no_vendor_value():
    rows, ends = bd.external()
    assert bd.verify_external(rows, ends) == []
    assert len(rows) == sum(len(e["paths"]) for e in ends)
    kinds = {"string", "number", "null", "boolean", "array", "object"}
    assert {k for e in ends for types in e["paths"].values() for k in types.split("|")} <= kinds, "types only: the repo is public"
    assert sum(bd.UNMAPPED in r["indian_market_meaning"] for r in rows) <= 1


def test_every_request_parameter_has_a_meaning_and_no_session_value():
    known, ends = bd.request_params()
    assert bd.verify_params(known, ends) == []
    assert "no meaning" in bd.verify_params(known, {"x.example/a": {"params": {"brandNew": {"examples": []}}}})[0]
    assert {k for k, _ in known.values()} == {"security", "filter", "time", "rows", "order", "format", "none", "session"}
    for e in ends.values():
        for name, q in e["params"].items():
            assert not (bd.param_name(name, known) in ("client", "user", "token", "deviceid") and q["examples"]), name


def test_standalone_and_consolidated_are_not_swapped():
    known, _ = bd.request_params()
    assert "S = standalone" in known["financialtype"][1] and "C = consolidated" in known["requesttype"][1]
