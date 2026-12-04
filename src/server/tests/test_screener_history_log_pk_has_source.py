"""AF-20261203-17: screener_history_log stores `source` but was keyed (symbol, screener_id,
entry_date), so a same-day entry from a second provider with the same screener id would be
dropped by INSERT OR IGNORE. data-sources.md: a provider-issued id needs the provider in the key.
`source` goes last so the existing symbol-led index prefix keeps serving symbol lookups."""
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "..")
MIGRATION_PREFIX = "20261204083000_screener-history-log-source-in-pk."


def test_screener_history_log_primary_key_includes_source():
    text = open(os.path.join(ROOT, "db", "schema.postgres.sql"), encoding="utf-8").read()
    block = re.search(r'CREATE TABLE IF NOT EXISTS "screener_history_log" \((.*?)\n\);', text, re.S)
    assert block, "screener_history_log missing from the schema snapshot"
    pk = re.search(r"PRIMARY KEY \(([^)]*)\)", block.group(1))
    assert [c.strip().strip('"') for c in pk.group(1).split(",")] == \
        ["symbol", "screener_id", "entry_date", "source"]


def test_screener_history_log_pk_migration_swaps_under_a_concurrent_index():
    mdir = os.path.join(ROOT, "migrations")
    name = next(n for n in os.listdir(mdir) if n.startswith(MIGRATION_PREFIX))
    migration = open(os.path.join(mdir, name), encoding="utf-8").read()
    assert "pgm.noTransaction()" in migration
    assert re.search(r"CREATE UNIQUE INDEX CONCURRENTLY", migration, re.I)
    assert re.search(r"PRIMARY KEY USING INDEX", migration, re.I)
    assert "lock_timeout" in migration
