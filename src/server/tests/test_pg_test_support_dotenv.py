import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pg_test_support as pts  # noqa: E402


def _env_file(tmp_path, body):
    f = tmp_path / ".env"
    f.write_text(body)
    return f


def test_load_pgtest_dotenv_sets_only_missing_pgtest_keys(tmp_path, monkeypatch):
    f = _env_file(tmp_path, "PGTEST_PORT=5432\nPGTEST_DB=from_file\nPOSTGRES_URL=postgresql://x@prod:1/real\n")
    # setenv first: delenv of an ABSENT key records nothing, so the 5432 the loader writes below
    # outlived this test and sent every later pg_db test to a closed port (40 errors, 2026-12-11).
    monkeypatch.setenv("PGTEST_PORT", "")
    monkeypatch.delenv("PGTEST_PORT")
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    monkeypatch.setenv("PGTEST_DB", "from_shell")

    pts.load_pgtest_dotenv(f)

    assert os.environ["PGTEST_PORT"] == "5432"
    assert os.environ["PGTEST_DB"] == "from_shell"
    assert "POSTGRES_URL" not in os.environ


def test_live_pg_params_take_port_from_dotenv_postgres_url(tmp_path, monkeypatch):
    f = _env_file(tmp_path, "POSTGRES_URL=postgresql://bharat:secret@localhost:5432/bharat_intel\n")
    monkeypatch.delenv("POSTGRES_URL", raising=False)

    params = pts.live_pg_params(f)

    assert params == dict(host="localhost", port=5432, user="bharat", password="secret", dbname="bharat_intel")
    assert "POSTGRES_URL" not in os.environ


def test_live_pg_params_fall_back_to_defaults_without_a_url(tmp_path, monkeypatch):
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    assert pts.live_pg_params(tmp_path / "missing.env") == pts.PG


@pytest.mark.parametrize("source", ["shell", "dotenv"])
@pytest.mark.parametrize("scheme", ["postgresql", "postgresql+psycopg2"])
def test_live_pg_params_accept_sqlalchemy_urls_without_losing_tls_options(tmp_path, monkeypatch, source, scheme):
    url = f"{scheme}://canary:p%40ss@db.example.test:5433/live_canary?sslmode=require"
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    if source == "shell":
        monkeypatch.setenv("POSTGRES_URL", url)
    f = _env_file(tmp_path, "POSTGRES_URL=" + (
        url if source == "dotenv" else "postgresql://ignored@other.example.test:5432/ignored"
    ) + "\n")

    params = pts.live_pg_params(f)

    assert params == dict(host="db.example.test", port=5433, user="canary",
                          password="p@ss", dbname="live_canary", sslmode="require")
    assert os.environ.get("POSTGRES_URL") == (url if source == "shell" else None)


@pytest.mark.parametrize("filename", [
    "test_live_datasource_mc_corporate_calendar.py",
    "test_live_datasource_stock_option_chain.py",
])
def test_live_canary_collection_does_not_export_database_settings(monkeypatch, filename):
    import pathlib
    import runpy

    live = dict(host="live.example.test", port=6543, user="canary",
                password="canary_dummy", dbname="live_canary")
    monkeypatch.setattr(pts, "live_pg_params", lambda: live)
    before = {}
    for key, value in (("HOST", "test.example.test"), ("PORT", "5433"), ("USER", "test"),
                       ("PASSWORD", "test_dummy"), ("DB", "test_isolated")):
        name = f"POSTGRES_{key}"
        monkeypatch.setenv(name, value)
        before[name] = value

    runpy.run_path(str(pathlib.Path(__file__).with_name(filename)))

    assert {key: os.environ[key] for key in before} == before


def test_import_disables_gss_encryption_by_default(monkeypatch):
    # 2026-12-08, Mac with a corporate Kerberos config: libpq tried GSSAPI first on every connect,
    # it failed, and the plaintext retry overran pg_available()'s 3 s timeout, so whole test files
    # skipped as "Postgres unreachable". A local test instance never uses GSS.
    import importlib
    monkeypatch.delenv("PGGSSENCMODE", raising=False)
    importlib.reload(pts)
    assert os.environ["PGGSSENCMODE"] == "disable"


def test_an_explicit_gssencmode_wins(monkeypatch):
    import importlib
    monkeypatch.setenv("PGGSSENCMODE", "prefer")
    importlib.reload(pts)
    assert os.environ["PGGSSENCMODE"] == "prefer"


_PGTEST_PORT_AT_IMPORT = os.environ.get("PGTEST_PORT")


def test_zz_no_earlier_test_in_this_file_leaked_pgtest_port():
    # Last in file order on purpose: every pg_db test after this module reads PGTEST_PORT.
    assert os.environ.get("PGTEST_PORT") == _PGTEST_PORT_AT_IMPORT
