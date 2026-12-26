import os
import pathlib
import re
import uuid
from urllib.parse import quote_plus

import pytest

# Same cap as scripts/pytest_memory_guard.py, for a plain `python -m pytest`: numpy and scipy each reserve
# ~32 MB per OpenBLAS thread when they load, in this process and in every Python child a test starts.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")


def pytest_configure(config):
    # Fetcher tests use invented tickers; core_only() would drop them after reading the live flag.
    os.environ.setdefault("COLLECT_FULL_UNIVERSE", "1")
    # Empty, not removed: db_compat loads .env without overriding, so a removed variable comes back.
    # With the real values, the backup tests put fake dumps beside the real copies and ping the monitor.
    os.environ["PG_BACKUP_COPY_DIR"] = ""
    os.environ["HEALTHCHECK_BACKUP_URL"] = ""
    # Code under test that opens its own connection would otherwise get production from .env. A schema
    # that does not exist makes every unqualified table name fail; `pg_db` points it at a real one.
    if os.environ.get("RUN_LIVE_DATASOURCE_TESTS") != "1":
        os.environ["POSTGRES_URL"] = (
            _sa_url("pytest_no_schema") if os.environ.get("PGTEST_DB", "").strip()
            else "postgresql://no-db-for-unit-tests.invalid/none")
    config.addinivalue_line(
        "markers",
        "live_datasource: hits a real external API/URL for one real ticker/screener and "
        "checks the response + DB storage. Skipped by default (network-dependent, not run "
        "in CI) — opt in with RUN_LIVE_DATASOURCE_TESTS=1.",
    )
    config.addinivalue_line(
        "markers",
        "postgres: needs a real Postgres instance (uses the `pg_schema` fixture's throwaway "
        "schema). Skipped INDIVIDUALLY when Postgres is unreachable so the output stays "
        "readable, but the RUN then exits non-zero -- see pytest_sessionfinish. A skipped "
        "test is not a passed one.",
    )


# ─── Throwaway Postgres schema ──────────────────────────────
#
# Phase 2 of docs/SQLITE_DECOMMISSION_PLAN.md needs tests to run against real Postgres rather
# than SQLite, because the SQLite path is structurally incapable of reproducing whole classes of
# bug this repo has actually shipped: NaN is coerced to NULL on insert (so a NaN test passes
# against unfixed code), and STDDEV/DISTINCT ON/NOW() silently fail the entire query instead of
# erroring. Both are recorded in .claude/rules/recurring-bugs.md.
#
# The connection plumbing lives in pg_test_support (a UNIQUE module name -- see its docstring
# for why `from conftest import ...` is not safe here); this file owns the pytest surface.

from pg_test_support import (  # noqa: E402
    PG,
    PG_TEST_SCHEMA_LOCK_NS,
    SCHEMA_SQL,
    _MEM_NODE,
    _PG_UNAVAILABLE,
    _pg_dsn,
    _sa_url,
    drain_memory_conns,
    drop_throwaway_schema,
    reset_throwaway_schema,
    ensure_test_extensions,
    pg_available,
    pg_memory_conn,  # noqa: F401  -- re-exported for tests that import it from conftest
)


def conn_is_postgres(conn) -> bool:
    """True when `conn` is Postgres-backed.

    Several fetchers dialect-branch on `use_postgres()`, and their tests pin it to False to
    exercise the SQLite SQL -- but a `pg_memory_conn()` fixture hands back a Postgres
    ConnWrapper, so a hardcoded False would build SQLite-only SQL (`INSERT OR REPLACE`,
    `date(x, '-1 day')`) and fire it at Postgres. Keying the branch on the CONNECTION keeps
    one test correct whichever fixture built it.

    Do not replace this with an env-var read: the answer is per-connection, not per-process --
    five test files still use a deliberate temp-FILE sqlite fixture (see
    docs/SQLITE_DECOMMISSION_PLAN.md's "What is left").
    """
    return type(conn).__name__ == "ConnWrapper"


@pytest.fixture
def pg_schema():
    """Yield (connection, schema_name) for a private, empty Postgres schema.

    The connection's search_path is pinned to the throwaway schema, so unqualified CREATE
    TABLE / INSERT / SELECT in a test land there and never in `public`. Dropped CASCADE on
    teardown even if the test fails.

    Usage:
        def test_something(pg_schema):
            conn, schema = pg_schema
            cur = conn.cursor()
            cur.execute("CREATE TABLE unified_recommendations (symbol TEXT, ...)")
    """
    psycopg2 = pytest.importorskip("psycopg2")
    if not pg_available():
        pytest.skip("live Postgres not reachable — set PGTEST_* or start the container")

    # uuid4, not the test name: names collide across xdist workers and repeated runs, and a
    # leftover schema from a killed run would otherwise be silently reused as if it were empty.
    schema = f"t_{uuid.uuid4().hex[:12]}"
    conn = psycopg2.connect(**_pg_dsn())
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(f'CREATE SCHEMA "{schema}"')
    # See purge_orphan_schemas: claim ownership for this connection's whole lifetime before
    # this schema has any table (and hence any relation lock) of its own -- the window between
    # CREATE SCHEMA and the test's first CREATE TABLE is exactly the gap a lock-only orphan
    # check misreads as abandoned, and this fixture's schema sits in that gap the whole time
    # a test body hasn't run its own DDL yet.
    cur.execute("SELECT pg_advisory_lock(%s, hashtext(%s))", (PG_TEST_SCHEMA_LOCK_NS, schema))
    # NO `public` on the path -- the same rule pg_test_support.pg_memory_conn() already
    # applies, and for the same reason. "Schema FIRST" (what this comment used to claim)
    # only protects a name the throwaway schema actually HAS; a name it does not have falls
    # through to production. Measured live 2026-09-17: a pg_conn test ran
    # `ALTER TABLE technical_signals ADD COLUMN IF NOT EXISTS ...` against PRODUCTION
    # public.technical_signals and its queued ACCESS EXCLUSIVE lock stalled every reader of
    # that table behind the nightly pg_dump. Guarded by tests/test_pg_schema_isolation.py.
    cur.execute(f'SET search_path TO "{schema}"')
    try:
        yield conn, schema
    finally:
        try:
            drop_throwaway_schema(conn, schema)
        finally:
            conn.close()


@pytest.fixture
def pg_conn(pg_schema):
    """Like `pg_schema`, but wraps the connection in db_compat.ConnWrapper -- the same
    sqlite3.Connection-shaped surface (execute/executemany/cursor/commit/rollback) that every
    fetcher's `conn` parameter already expects.

    This is what makes a Phase 2 conversion a ONE-LINE fixture swap rather than a rewrite: a
    function written against `?` placeholders and `ON CONFLICT` still works unmodified, because
    ConnWrapper is production's own translation layer, not test-only shimming. Postgres-specific
    behaviour (e.g. a real `ON CONFLICT DO UPDATE`, a real multi-row upsert) is exercised for
    real, which the bare-sqlite3 fixture it replaces could not do -- SQLite accepts the same
    `ON CONFLICT` syntax but is not the dialect production actually runs.

    Usage: identical to a raw sqlite3.connect(':memory:') swapped 1:1 -- test bodies calling
    the function under test don't change at all, only how the connection is constructed.
    """
    # ConnWrapper wraps a SQLAlchemy Connection (that is what production's own db_compat.connect()
    # passes it), not a raw psycopg2 connection -- `pg_schema` deliberately stays psycopg2-based
    # for tests that want plain SQL, so this fixture opens its own SQLAlchemy connection into the
    # SAME throwaway schema `pg_schema` already created, rather than trying to reuse the DBAPI
    # object across two different client libraries.
    #
    # translate() reads use_postgres() (== os.environ["USE_POSTGRES"] inside pytest, per
    # sql_translate.py's Postgres-only guarantee) to decide whether to apply PG-only
    # function/syntax mapping. This fixture IS a real Postgres connection regardless of the
    # ambient env var, so it must force that branch for its own lifetime -- otherwise `?`
    # placeholders reach psycopg2 untranslated and every query fails. Restored on teardown so
    # this fixture can't leak the dialect into an unrelated test that runs afterward.
    from sqlalchemy import create_engine
    from db_compat import ConnWrapper

    _, schema = pg_schema
    # The schema is a connection option, not a SET: a rollback in the code under test undoes a SET made
    # in the same transaction and puts "$user", public back (AF-20261223-32).
    engine = create_engine(_sa_url(schema), future=True)
    sa_conn = engine.connect()
    # NO `public` -- same rule and same reason as pg_schema above. This fixture is the MORE
    # dangerous of the two: it is what fetcher tests use, and fetchers WRITE. `pg_schema`'s
    # path was corrected first and this one was missed, because it opens its own SQLAlchemy
    # connection and therefore carries a SECOND, independent search_path that a fix to
    # pg_schema does not touch -- and the isolation test asserted only on pg_schema, so it
    # passed while this path still reached production. Caught 2026-09-17 when
    # `post_exit_symbols(pg_conn)` returned live production symbols from a schema that had no
    # nse_universe_history at all. Both fixtures are now asserted by
    # tests/test_pg_schema_isolation.py.

    previous = os.environ.get("USE_POSTGRES")
    os.environ["USE_POSTGRES"] = "true"
    try:
        yield ConnWrapper(sa_conn)
    finally:
        if previous is None:
            os.environ.pop("USE_POSTGRES", None)
        else:
            os.environ["USE_POSTGRES"] = previous
        sa_conn.close()
        engine.dispose()


# ─── Full production schema in a throwaway schema (Phase 2, 2026-08-16) ───────
#
# `pg_schema`/`pg_conn` above hand a test an EMPTY schema, so each one still builds the tables it
# needs. That is the right tool for most conversions, because the existing fixtures do bare
# `INSERT ... VALUES (?, ?, ?)` with no column list, which only lines up against a table of
# exactly the width the test declared.
#
# `pg_db` is for the other case: it applies db/schema.postgres.sql -- generated FROM live -- once
# per session, so a converted test can delete its own DDL entirely and assert against the real
# production shape. Hand-rolled DDL is how db.ts's schema-of-record drifted from production and
# hid three live bugs (see .claude/rules/recurring-bugs.md).


def _apply_schema(cur, schema: str) -> None:
    ddl = SCHEMA_SQL.read_text(encoding="utf-8")
    # schema.postgres.sql qualifies its 219 index statements `ON public.foo` while leaving every
    # CREATE TABLE unqualified. Applied as-is with search_path elsewhere it creates the tables
    # here and then indexes the REAL production tables -- caught on the TypeScript side the first
    # time globalSetup ran it. Rewrite, then assert nothing survived.
    ddl = ddl.replace("public.", f'"{schema}".')
    assert "public." not in ddl, "schema rewrite missed a public.-qualified reference"
    # 2026-08-29: create_hypertable/add_compression_policy/add_retention_policy use a bare,
    # unqualified table-name string (never "public.xxx"), so the rewrite above never touches
    # them -- they resolve via search_path into THIS throwaway schema correctly, but the
    # resulting TimescaleDB background job is registered GLOBALLY (_timescaledb_config.bgw_job
    # has no schema scoping), not scoped to the throwaway schema the hypertable lives in. A
    # clean per-test teardown (drop_throwaway_schema) drops the hypertable fine, but a run that
    # crashes before its own teardown leaves the schema for purge_orphan_schemas() to reap later
    # via a plain `DROP SCHEMA ... CASCADE` -- which does not reliably fire TimescaleDB's own
    # hypertable-drop cleanup hook, orphaning the job independently of the schema. Confirmed
    # live: two historical incidents left 16 orphaned compression/retention jobs (5 hypertables
    # x up to 2 policies each) pointing at hypertable_ids with zero chunks. A throwaway test
    # schema has no use for real compression/retention behavior anyway (it lives seconds to
    # minutes), so the durable fix is to never create these in the first place here, not to rely
    # on every teardown path (including crash recovery) cleaning them up correctly.
    ddl = re.sub(
        r"^SELECT (create_hypertable|add_compression_policy|add_retention_policy)\(.*?\);\s*$"
        r"|^ALTER TABLE \w+ SET \(timescaledb\..*?\);\s*$",
        "", ddl, flags=re.MULTILINE,
    )
    # Extension pre-flight. `CREATE EXTENSION` is DB-GLOBAL state while everything else here is
    # schema-local: `IF NOT EXISTS` no-ops when the extension is installed ANYWHERE, and a
    # relocatable extension (pg_trgm) created by an earlier apply landed in THAT apply's
    # throwaway schema — the first search_path entry at its creation time — not in `public`.
    # tests/chatbot re-execs this conftest through _pg_support.py, so pytest builds a SECOND
    # session-scoped _pg_session_schema instance and the full DDL is applied twice per run; the
    # second apply then died with `operator class "gin_trgm_ops" does not exist for access
    # method "gin"` — ERROR at setup of every pg_db test there (17x in
    # tests/chatbot/test_market_tool.py, CI 2026-09-27; reproduced by pointing PGTEST_DB at a
    # fresh database). So: create any MISSING extension while `public` is the creation schema
    # (a schema every apply can see), and put the homes of the already-installed ones on the
    # apply path below. The DDL's own CREATE EXTENSION lines then no-op safely.
    # search-path-public-exempt: DDL APPLICATION ONLY -- this bare-public path exists only to
    # give the CREATE EXTENSION statements a creation schema every apply can see; the
    # schema-first DDL path is re-pinned immediately below, before any DDL runs, and this
    # connection executes nothing else. The test-body connections are untouched.
    ext_schemas = ensure_test_extensions(cur, ddl)
    # search-path-public-exempt: DDL APPLICATION ONLY -- the schema creates GIN trigram
    # indexes and `gin_trgm_ops` is the pg_trgm extension's operator class, which lives in
    # `public`; without it every apply dies with `operator class "gin_trgm_ops" does not exist`
    # (measured 2026-09-17: removing it errored 23 tests at fixture setup). This is NOT the
    # hazard the other two fixtures had: nothing but the CREATE/ALTER/INDEX statements runs on
    # this connection, the throwaway schema is first so every CREATE lands there, and the test
    # BODY path already excludes public (asserted by test_current_schema_is_never_public).
    # The extra entries are for an extension installed somewhere else entirely (another live
    # apply's throwaway schema, a non-default image layout): its opclasses must be on the path
    # or every CREATE INDEX ... gin_trgm_ops above fails.
    path = [f'"{schema}"', '"public"'] + sorted(f'"{s}"' for s in ext_schemas - {"public"})
    cur.execute(f'SET search_path TO {", ".join(path)}')
    cur.execute(ddl)


@pytest.fixture(scope="session")
def _pg_session_schema():
    """One throwaway schema holding the whole production schema, for the entire session.

    Session-scoped because applying 212 tables + 219 indexes costs seconds; per-test isolation
    comes from `pg_db` truncating rather than recreating.
    """
    psycopg2 = pytest.importorskip("psycopg2")
    if not pg_available():
        pytest.skip("live Postgres not reachable — set PGTEST_* or start the container")

    schema = f"pytest_{uuid.uuid4().hex[:12]}"
    conn = psycopg2.connect(**_pg_dsn())
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(f'CREATE SCHEMA "{schema}"')
    # Claim ownership for this connection's whole lifetime (see purge_orphan_schemas'
    # matching check) -- a session advisory lock survives idle/no-transaction gaps
    # between DDL/DML statements, unlike a relation lock. `_apply_schema` below runs
    # 400+ individually-autocommitted statements, and this schema then sits idle
    # between every later test that uses it -- a relation-lock-only "in use" check
    # reads either state as orphaned and reaps its own owning session's schema.
    cur.execute("SELECT pg_advisory_lock(%s, hashtext(%s))", (PG_TEST_SCHEMA_LOCK_NS, schema))
    try:
        _apply_schema(cur, schema)
        cur.execute("SELECT count(*) FROM pg_tables WHERE schemaname = %s", (schema,))
        (n,) = cur.fetchone()
        assert n >= 200, f"throwaway schema {schema} has only {n} tables — DDL did not apply"
        yield schema
    finally:
        try:
            drop_throwaway_schema(conn, schema)
        finally:
            conn.close()


@pytest.fixture
def pg_db(_pg_session_schema, monkeypatch):
    """Point db_compat's engine at the throwaway schema, empty, for one test.

    Production code under test needs no changes: it calls `get_engine()`/`connect()`, which
    resolve `POSTGRES_URL`, which this fixture rewrites to carry the search_path. db_compat caches
    engines per-URL, so the test URL and any real one never share a pool.
    """
    psycopg2 = pytest.importorskip("psycopg2")
    schema = _pg_session_schema

    conn = psycopg2.connect(**_pg_dsn())
    conn.autocommit = True
    cur = conn.cursor()
    reset_throwaway_schema(cur, schema)
    conn.close()

    monkeypatch.setenv("USE_POSTGRES", "true")
    monkeypatch.setenv("POSTGRES_URL", _sa_url(schema))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    yield schema


@pytest.fixture
def pg_db_conn(pg_db):
    """`pg_db` plus an open db_compat connection into it — the 1:1 replacement for a test's
    `sqlite3.connect(':memory:')`, with the production schema already present."""
    import db_compat

    conn = db_compat.connect()
    try:
        yield conn
    finally:
        try:
            conn.close()
        except Exception:
            pass


@pytest.fixture(autouse=True)
def _pg_memory_lifecycle(request):
    """Name the current test for skip reporting, and drop every schema it opened."""
    _MEM_NODE["id"] = request.node.nodeid.split("::")[0]
    yield
    drain_memory_conns()


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    if _PG_UNAVAILABLE:
        terminalreporter.write_line(
            f"[sqlite-decommission] FAILING THIS RUN: {len(_PG_UNAVAILABLE)} test files were "
            f"SKIPPED because Postgres was unreachable, so this run did not test them. "
            f"Start the container or set PGTEST_*."
        )


def pytest_sessionfinish(session, exitstatus):
    """Refuse to exit 0 when tests were skipped because Postgres was unreachable.

    A printed WARNING is not enough. CI, git hooks, and `verify-gate.mjs` read the EXIT CODE,
    so a run that skipped 90 files for want of a database still reported success -- the exact
    "green while protecting nothing" failure this repo keeps paying for, reintroduced by the
    very mechanism meant to guard against it.

    vitest already gets this right: `vitest.globalSetup.ts` THROWS when it cannot reach
    Postgres, so the unit project cannot silently degrade. pytest was the odd one out, and the
    asymmetry was the bug -- same repo, same hard requirement, two different answers.

    Deliberately keyed on `_PG_UNAVAILABLE` (populated only when a test actually asked for a
    connection and could not get one) rather than probing at session start: a run of tests that
    never touch a database should still pass on a machine with no container.
    """
    if _PG_UNAVAILABLE and exitstatus == 0:
        session.exitstatus = 1


def pytest_collection_modifyitems(config, items):
    if os.environ.get("RUN_LIVE_DATASOURCE_TESTS") == "1":
        return
    skip_live = pytest.mark.skip(
        reason="live_datasource test skipped — set RUN_LIVE_DATASOURCE_TESTS=1 to run "
               "(hits a real external URL, not run by default or in CI)"
    )
    for item in items:
        if "live_datasource" in item.keywords:
            item.add_marker(skip_live)
