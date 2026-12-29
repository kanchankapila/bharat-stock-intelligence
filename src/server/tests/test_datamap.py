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
