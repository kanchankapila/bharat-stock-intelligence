"""AF-20261217-09: the repair gate accepted a header-only dump of a TimescaleDB hypertable.

`pg_dump -t stock_ohlcv` dumps only the EMPTY parent table (the rows live in `_timescaledb_internal._hyper_*`
chunks), so the file passed "exists, fresh, starts with PGDMP" and rolled nothing back.
"""
import importlib.util
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
_spec = importlib.util.spec_from_file_location('repair_common', os.path.join(REPO, 'scripts', 'repair', '_common.py'))
common = importlib.util.module_from_spec(_spec)
sys.modules['repair_common'] = common
_spec.loader.exec_module(common)

HEAD = b'PGDMP\x01\x0e\x00'


def _dump(tmp_path, toc: bytes):
    p = tmp_path / 'x.dump'
    p.write_bytes(HEAD + b'\x00' * 16 + toc + b'\x00' * 64)
    return str(p)


def test_parent_only_dump_of_a_hypertable_is_refused(tmp_path):
    problem = common.dump_problem(_dump(tmp_path, b'TABLE DATA\x00public\x00stock_ohlcv\x00'))
    assert problem and 'hypertable' in problem and 'stock_ohlcv' in problem


def test_dump_with_chunk_data_is_accepted(tmp_path):
    toc = b'TABLE DATA\x00public\x00stock_ohlcv\x00TABLE DATA\x00_timescaledb_internal\x00_hyper_1_5_chunk\x00'
    assert common.dump_problem(_dump(tmp_path, toc)) is None


def test_dump_of_plain_tables_is_unaffected(tmp_path):
    assert common.dump_problem(_dump(tmp_path, b'TABLE DATA\x00public\x00technical_signals\x00')) is None
