"""The CLI is the documented entry point; its exit codes are the contract.

A CI job cannot read a printed "OK". `python -m ontology verify` must return non-zero on
drift, `export` must not half-succeed, and the query surfaces must work without a database
(the ontology is static, so a laptop with Postgres down should still be able to read it).
"""
import os
import subprocess
import sys

import pytest

SERVER_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if SERVER_DIR not in sys.path:
    sys.path.insert(0, SERVER_DIR)

from ontology import build_ontology  # noqa: E402
from ontology.cli import main  # noqa: E402


def test_offline_build_never_opens_database_and_is_reproducible(monkeypatch, tmp_path):
    import db_compat

    def forbidden(*args, **kwargs):
        pytest.fail("offline build attempted database access")

    monkeypatch.setattr(db_compat, "connect", forbidden)
    first = tmp_path / "Windows path with spaces"
    second = tmp_path / "unix-output"
    assert main(["build", "--no-store", "--out", str(first)]) == 0
    assert main(["build", "--no-store", "--out", str(second)]) == 0
    assert {p.name: p.read_bytes() for p in first.iterdir()} == {
        p.name: p.read_bytes() for p in second.iterdir()
    }


def test_requested_coverage_failure_does_not_export_or_materialize(monkeypatch, tmp_path):
    from ontology import cli

    def unavailable(*args, **kwargs):
        raise RuntimeError("fixture database unavailable")

    def forbidden(*args, **kwargs):
        pytest.fail("failed coverage must stop the build")

    monkeypatch.setattr(cli.introspect, "coverage", unavailable)
    monkeypatch.setattr(cli.store, "sync", forbidden)
    assert main(["build", "--coverage", "--out", str(tmp_path)]) == 1
    assert list(tmp_path.iterdir()) == []


def test_requested_coverage_drift_is_failure_but_report_is_exported(monkeypatch, tmp_path):
    from ontology import cli

    monkeypatch.setattr(cli.introspect, "coverage", lambda *a, **k: {"ok": False})
    assert main(["export", "--coverage", "--out", str(tmp_path)]) == 1
    assert (tmp_path / "coverage.json").exists()


def test_materialization_requires_installed_schema(monkeypatch):
    from ontology import cli

    monkeypatch.setattr(cli, "sync_ontology_contracts",
                        lambda **kwargs: {"status": "unavailable", "datasets": 0, "features": 0})
    monkeypatch.setattr(cli, "sync_identity", lambda: {"status": "unavailable"})
    assert main(["contracts"]) == 1
    assert main(["identity"]) == 1


def test_identity_drift_is_read_only_and_returns_nonzero_for_a_gap(monkeypatch):
    from ontology import cli

    def forbidden():
        pytest.fail("Identity drift audit must not synchronize or repair mappings")

    monkeypatch.setattr(cli, "sync_identity", forbidden)
    monkeypatch.setattr(cli, "audit_identity_drift", lambda: {"status": "partial", "missing_count": 1})
    assert main(["identity", "--audit-drift"]) == 1
    monkeypatch.setattr(cli, "audit_identity_drift", lambda: {"status": "complete", "missing_count": 0})
    assert main(["identity", "--audit-drift"]) == 0


def _run(*args):
    return subprocess.run(
        [sys.executable, "-m", "ontology", *args],
        cwd=SERVER_DIR, capture_output=True, text=True, timeout=180,
    )


def test_verify_exits_zero():
    proc = _run("verify")
    assert proc.returncode == 0, proc.stderr
    assert "OK" in proc.stdout or "no integrity" in proc.stdout


def test_stats_reports_counts():
    proc = _run("stats")
    assert proc.returncode == 0, proc.stderr
    assert "classes" in proc.stdout


def test_export_writes_everything(tmp_path):
    proc = _run("export", "--out", str(tmp_path))
    assert proc.returncode == 0, proc.stderr
    names = {p.name for p in tmp_path.iterdir()}
    assert {"ontology.ttl", "ontology.jsonld", "ontology.shacl.ttl", "manifest.json"} <= names


def test_export_to_a_missing_directory_fails_cleanly(tmp_path):
    proc = _run("export", "--out", str(tmp_path / "nope" / "deeper"))
    # Either it creates the path or it reports the error — it must not traceback.
    assert "Traceback" not in proc.stderr, proc.stderr


def test_the_query_surfaces_need_no_database(monkeypatch):
    """`ask`/`context`/`card`/`show` read the static definitions, not Postgres.

    Forcing the DB unavailable proves the layer is usable as documentation even when the
    database is down — which is exactly when someone needs to read the caveats.
    """
    import db_compat

    def _boom(*a, **k):
        raise RuntimeError("database intentionally unavailable")

    monkeypatch.setattr(db_compat, "connect", _boom)
    monkeypatch.setattr(db_compat, "query_all", _boom)
    onto = build_ontology()
    assert onto.validate() == []
    from ontology.cli import cmd_ask, cmd_card, cmd_context, cmd_show

    import argparse

    ns = argparse.Namespace(query="delivery", limit=5, max_chars=800)
    assert cmd_ask(onto, ns) == 0
    assert cmd_context(onto, ns) == 0
    assert cmd_card(onto, argparse.Namespace(table="block_deals")) == 0
    assert cmd_show(onto, argparse.Namespace(name="close_price")) == 0


def test_unknown_command_is_a_usage_error():
    proc = _run("definitely-not-a-command")
    assert proc.returncode != 0
    assert "invalid choice" in proc.stderr or "usage" in proc.stderr


def test_show_of_an_unknown_concept_is_reported():
    proc = _run("show", "NoSuchConcept")
    # A miss is a legitimate answer, not a crash; the message must say so.
    assert proc.returncode in (0, 1)
    assert "Traceback" not in proc.stderr


def test_standards_command_lists_licenses():
    proc = _run("standards")
    assert proc.returncode == 0
    for expected in ("SKOS", "FIBO", "QUDT"):
        assert expected in proc.stdout, expected


def test_default_export_dir_is_the_committed_docs_ontology():
    # Run from src/server (the documented cwd), a cwd-relative "../docs/ontology" lands in
    # src/docs/ontology, a directory nothing reads, while the committed docs go stale.
    from ontology.cli import DEFAULT_OUT

    repo_root = os.path.abspath(os.path.join(SERVER_DIR, "..", ".."))
    assert os.path.abspath(DEFAULT_OUT) == os.path.join(repo_root, "docs", "ontology")
