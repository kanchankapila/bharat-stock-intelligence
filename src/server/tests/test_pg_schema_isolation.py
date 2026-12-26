"""A throwaway-schema fixture must not let an unqualified name reach production.

Live incident 2026-09-17: a `pg_conn` test ran
`ALTER TABLE technical_signals ADD COLUMN IF NOT EXISTS fcf_yield_approx ...`.
Its schema held only the 2 tables the test created, so the unqualified name fell
through `public` and took an ACCESS EXCLUSIVE lock on PRODUCTION
public.technical_signals -- behind the nightly pg_dump, which stalled every
reader of the platform's main feature table until the backup finished.

`pg_memory_conn` already omits `public` for exactly this reason (see
pg_test_support.py); `pg_schema` did not, and its comment claimed
"schema FIRST, so an unqualified name can only ever shadow a production table,
never write to one" -- true only for a name the schema actually has.
"""
import pathlib
import pytest


def test_pg_schema_search_path_excludes_public(pg_schema):
    """Negative control: with `public` on the path this returns '...,public' and fails."""
    conn, schema = pg_schema
    cur = conn.cursor()
    cur.execute("SHOW search_path")
    path = cur.fetchone()[0]
    assert "public" not in path, (
        f"search_path={path!r} still contains public -- an unqualified name for a table "
        f"this test never created resolves to the PRODUCTION table"
    )


def test_unqualified_production_table_is_unreachable(pg_schema):
    """The functional half: production-only tables must not resolve at all."""
    conn, schema = pg_schema
    cur = conn.cursor()
    cur.execute(
        "SELECT count(*) FROM information_schema.tables "
        "WHERE table_schema=%s AND table_name='technical_signals'", (schema,))
    assert cur.fetchone()[0] == 0, "fixture unexpectedly created technical_signals"

    import psycopg2
    with pytest.raises(psycopg2.errors.UndefinedTable):
        cur.execute("SELECT 1 FROM technical_signals LIMIT 1")


def test_schema_local_table_still_resolves(pg_schema):
    """Non-vacuity: dropping public must not break the fixture's own tables."""
    conn, schema = pg_schema
    cur = conn.cursor()
    cur.execute("CREATE TABLE probe (x int)")
    cur.execute("INSERT INTO probe VALUES (1)")
    cur.execute("SELECT x FROM probe")
    assert cur.fetchone()[0] == 1


# --- pg_conn: the SECOND search_path, and the one that actually matters -------------------
# pg_conn opens its OWN SQLAlchemy connection, so it carries a search_path independent of
# pg_schema's. Fixing pg_schema on 2026-09-17 did NOT fix this one, and the tests above did
# not notice because they only exercise pg_schema. It is the more dangerous fixture: it is
# what fetcher tests use, and fetchers WRITE. Caught when post_exit_symbols(pg_conn) returned
# live production symbols from a throwaway schema holding no nse_universe_history at all.

def test_pg_conn_search_path_excludes_public(pg_conn):
    row = pg_conn.execute("SHOW search_path").fetchone()
    path = row[0] if not isinstance(row, str) else row
    assert "public" not in path, (
        f"pg_conn search_path={path!r} still contains public -- a fetcher test that forgets a "
        f"CREATE TABLE writes to the PRODUCTION table"
    )


def test_pg_conn_stays_in_its_schema_after_a_rollback(pg_conn):
    """A SET issued inside a transaction is undone by ROLLBACK, back to "$user", public. Code under test that
    rolled back then created nse_universe_history in public of the shared test database (AF-20261223-32)."""
    schema = pg_conn.execute("SELECT current_schema()").fetchone()[0]
    pg_conn.rollback()
    assert pg_conn.execute("SELECT current_schema()").fetchone()[0] == schema
    assert "public" not in pg_conn.execute("SHOW search_path").fetchone()[0]


def test_pg_conn_cannot_reach_a_production_only_table(pg_conn):
    """Negative control: with `public` on the path this returns real production rows."""
    try:
        rows = pg_conn.execute("SELECT symbol FROM nse_universe_history LIMIT 1").fetchall()
    except Exception:
        return  # correct: the table does not resolve at all
    assert not rows, f"pg_conn reached production nse_universe_history and got {rows!r}"


def test_pg_conn_schema_local_table_still_works(pg_conn):
    """Non-vacuity: dropping public must not break the fixture's own tables."""
    pg_conn.execute("CREATE TABLE probe2 (x int)")
    pg_conn.execute("INSERT INTO probe2 VALUES (?)", (7,))
    assert pg_conn.execute("SELECT x FROM probe2").fetchone()[0] == 7


def test_no_test_fixture_puts_public_on_the_search_path():
    """Derived from source, so a THIRD fixture cannot reintroduce the class.

    The two tests above name `pg_schema` and `pg_conn`. That is exactly how the second one was
    missed: the guard was asserted per-fixture, and the fixture nobody named kept `public`.
    Scanning the fixture modules instead means a new throwaway-schema fixture fails here rather
    than silently reaching production. Written without a regex on purpose -- plain substring
    checks have no escaping to get wrong.
    """
    root = pathlib.Path(__file__).resolve().parents[1]
    offenders = []
    for name in ("conftest.py", "pg_test_support.py"):
        f = root / name
        if not f.exists():
            continue
        src = f.read_text(encoding="utf-8", errors="replace").splitlines()
        for n, line in enumerate(src, 1):
            low = line.lower()
            if line.lstrip().startswith("#"):
                continue
            if "search_path" not in low or "public" not in low or "set " not in low:
                continue
            # Line-level exemption with a STATED REASON, never a file-level allowlist -- a
            # file-level one would blind this scan to a future real instance in the same file.
            # The marker may sit on the line itself or in the comment block just above it.
            window = "\n".join(src[max(0, n - 9):n])
            if "search-path-public-exempt" in window:
                continue
            offenders.append(f"{name}:{n}: {line.strip()}")
    assert not offenders, (
        "a throwaway-schema fixture put `public` on the search_path -- an unqualified name for "
        "a table the fixture forgot to create resolves to PRODUCTION:\n  "
        + "\n  ".join(offenders))


def test_the_scan_above_is_not_vacuous():
    """The scan must be looking at real fixture files that really do set a search_path."""
    root = pathlib.Path(__file__).resolve().parents[1]
    body = (root / "conftest.py").read_text(encoding="utf-8", errors="replace")
    assert "SET search_path TO" in body, "scan target no longer contains any search_path line"
    assert "search-path-public-exempt" in body, (
        "the DDL-application exemption marker vanished -- either it was removed (good: drop "
        "this assertion) or the scan is now silently exempting nothing it should"
    )


# --- pg_memory_conn: the URL the pooled engine is built from (AF-20260928-05) ---------------
# The 2026-09-17 fixes covered pg_schema and pg_conn, both of which pin the path with an
# explicit SET on THE connection they hand out. pg_memory_conn instead builds a POOLED
# SQLAlchemy engine whose URL carried `-c search_path=<schema>,public`: the first checked-out
# connection got the schema-only `SET search_path`, but every connection the pool created
# afterwards carried the URL option -- schema first, public behind it -- and so resolved
# production tables. Invisible while `regime_edge_status` was empty; the writer built
# 2026-09-27 gave it rows and test_ml_calibration's missing-table test read them. The source
# scan above did not catch it because it greps `SET ... search_path` LINES, and the leak was a
# URL OPTION -- which is why this file pins both the URL string and the pooled behavior.


def test_a_plain_connect_cannot_reach_production():
    """AF-20261227-03: code under test that opens its own db_compat connection fell back to
    POSTGRES_URL from .env, so a test that forgot `pg_db` read and wrote the production tables."""
    import db_compat
    assert db_compat.query_one("SELECT current_schema()")[0] is None
    assert db_compat.query_one("SELECT to_regclass('nse_stocks')")[0] is None


def test_pg_memory_conn_url_excludes_public():
    from pg_test_support import _sa_url
    url = _sa_url("t_probe")
    assert "public" not in url, (
        f"_sa_url still puts public on the pooled-engine path: {url!r} -- every pooled "
        f"connection after the first resolves throwaway-schema misses against PRODUCTION"
    )


def test_pg_memory_conn_second_pooled_connection_cannot_reach_production_only_table():
    """Behavioral half, on a connection that is NOT the one the schema-only SET ran on."""
    import pg_test_support as pts
    from sqlalchemy import text
    pts.pg_memory_conn()
    engine = pts._MEM_OPEN[-1][1]
    raw = engine.connect()
    try:
        path = raw.execute(text("SHOW search_path")).scalar()
        assert "public" not in path, (
            f"a pooled pg_memory_conn connection carries search_path={path!r} -- an unqualified "
            f"name for a table the throwaway schema lacks resolves to the PRODUCTION table"
        )
        try:
            rows = raw.execute(
                text("SELECT regime, auc FROM regime_edge_status LIMIT 1")).fetchall()
        except Exception:
            return  # correct: a production-only table does not resolve at all
        assert not rows, (
            f"a pooled pg_memory_conn connection reached production regime_edge_status: {rows!r}"
        )
    finally:
        raw.close()
