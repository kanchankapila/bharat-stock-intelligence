"""The pre-repair dump gate must establish that the dump holds the rows the repair writes.

AF-20261217-09: `pg_dump -t stock_ohlcv` dumps only the EMPTY parent of a hypertable (the rows live in
`_timescaledb_internal._hyper_*` chunks) and passed. AF-20261029-95 (reopened 2026-12-22): so did a dump of
an unrelated table, a plain-format parent-only dump, another hypertable's chunks and a 5-byte file.
"""
import importlib.util
import os
import sys

import pytest
from pg_test_support import write_fake_dump

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
_spec = importlib.util.spec_from_file_location('repair_common', os.path.join(REPO, 'scripts', 'repair', '_common.py'))
common = importlib.util.module_from_spec(_spec)
sys.modules['repair_common'] = common
_spec.loader.exec_module(common)


CHUNKS = [('_hyper_1_5_chunk', False), ('_hyper_1_6_chunk', True)]


class _Conn:
    """Serves the two catalog reads the gate makes; `chunks` maps hypertable -> chunk rows."""
    def __init__(self, chunks=None):
        self.chunks = chunks

    def execute(self, sql, params=()):
        self.rows = [('chunks' if self.chunks else None,)] if 'to_regclass' in sql else self.chunks.get(params[0], [])
        return self

    def fetchall(self):
        return self.rows


HYPER = _Conn({'stock_ohlcv': CHUNKS})


def _coverage(tmp_path, conn, tables, *held):
    return common.dump_coverage_problem(write_fake_dump(tmp_path, *held), conn, tables)


def test_dump_holding_every_written_table_and_chunk_is_accepted(tmp_path):
    assert _coverage(tmp_path, _Conn(), ['technical_signals'], 'technical_signals') is None
    assert _coverage(tmp_path, HYPER, ['stock_ohlcv'], 'stock_ohlcv', '_hyper_1_5_chunk', '_hyper_1_6_chunk',
                     'compress_hyper_2_7_chunk') is None


@pytest.mark.parametrize('held', [
    (),
    ('technical_signals',),
    ('stock_ohlcv',),
    ('stock_ohlcv', '_hyper_3_9_chunk', 'compress_hyper_2_7_chunk'),
    ('stock_ohlcv', '_hyper_1_6_chunk', 'compress_hyper_2_7_chunk'),
    ('stock_ohlcv', '_hyper_1_5_chunk', '_hyper_1_6_chunk'),
], ids=['nothing', 'unrelated-table', 'parent-only', 'other-hypertable', 'one-chunk-missing', 'no-compressed-data'])
def test_dump_without_the_affected_rows_is_refused(tmp_path, held):
    problem = _coverage(tmp_path, HYPER, ['stock_ohlcv'], *held)
    assert problem and 'stock_ohlcv' in problem


def test_chunk_created_after_the_dump_is_allowed(tmp_path):
    conn = _Conn({'stock_ohlcv': [('_hyper_1_5_chunk', False), ('_hyper_1_8_chunk', False)]})
    assert _coverage(tmp_path, conn, ['stock_ohlcv'], 'stock_ohlcv', '_hyper_1_5_chunk') is None


def test_plain_format_dump_is_refused(tmp_path):
    p = tmp_path / 'x.sql'
    p.write_text('--\n-- PostgreSQL database dump\n--\nCOPY public.stock_ohlcv (a) FROM stdin;\n')
    assert 'custom-format' in common.dump_problem(str(p))


def test_a_dump_backup_pg_did_not_verify_is_read_back(tmp_path, monkeypatch):
    sys.path.insert(0, os.path.join(REPO, 'scripts'))
    import backup_pg
    monkeypatch.setattr(backup_pg, '_verify_dump', lambda path: (False, 'end of file'))
    path = write_fake_dump(tmp_path, 'eps_surprise_history', name='eps.dump')
    assert 'end of file' in common.dump_coverage_problem(path, _Conn(), ['eps_surprise_history'])


def test_written_tables_come_from_the_write_sql():
    def op(sql):
        return common.Op('x', 'update', '', sql)
    assert common.written_tables([
        op('WITH d AS (SELECT 1) UPDATE technical_signals ts SET a = 1 FROM stock_ohlcv'),
        op('DELETE FROM market_breadth WHERE 1=1'),
        op('INSERT INTO ohlcv_adjustment_factors (a) VALUES (1) ON CONFLICT (a) DO UPDATE SET a = 2'),
    ]) == ['market_breadth', 'ohlcv_adjustment_factors', 'technical_signals']
