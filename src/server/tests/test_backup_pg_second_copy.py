"""AF-20261017-11: a verified copy of each backup outside the database's disk, and an outside alert."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import backup_pg  # noqa: E402


@pytest.fixture
def dump(tmp_path, monkeypatch):
    (tmp_path / "local").mkdir()
    (tmp_path / "usb").mkdir()
    monkeypatch.setattr(backup_pg, "COPY_DIR", tmp_path / "usb")
    monkeypatch.setattr(backup_pg, "COPY_RETENTION", 2)
    path = tmp_path / "local" / f"{backup_pg.PG_DB}_20261222_231500.dump"
    path.write_bytes(b"verified backup")
    return path


def test_copy_is_verified_and_only_the_newest_are_kept(dump):
    for day in ("19", "20", "21"):
        (backup_pg.COPY_DIR / f"{backup_pg.PG_DB}_202612{day}_231500.dump").write_bytes(b"old")
    (backup_pg.COPY_DIR / "holiday-photos.zip").write_bytes(b"not ours")
    assert backup_pg._copy_offsite(dump) is None
    assert (backup_pg.COPY_DIR / dump.name).read_bytes() == b"verified backup"
    assert sorted(p.name for p in backup_pg.COPY_DIR.iterdir()) == [
        f"{backup_pg.PG_DB}_20261221_231500.dump", dump.name, "holiday-photos.zip"]


def test_unplugged_drive_is_reported_and_never_created(dump, tmp_path, monkeypatch):
    monkeypatch.setattr(backup_pg, "COPY_DIR", tmp_path / "missing")
    assert "plugged in" in backup_pg._copy_offsite(dump)
    assert not (tmp_path / "missing").exists()


def test_damaged_copy_is_removed_and_older_copies_stay(dump, monkeypatch):
    older = [backup_pg.COPY_DIR / f"{backup_pg.PG_DB}_202612{d}_231500.dump" for d in ("19", "20", "21")]
    for path in older:
        path.write_bytes(b"old")
    monkeypatch.setattr(backup_pg.shutil, "copyfile", lambda _src, dst: Path(dst).write_bytes(b"verif"))
    assert "did not match" in backup_pg._copy_offsite(dump)
    assert sorted(backup_pg.COPY_DIR.iterdir()) == older


def test_outside_ping_reports_failure_and_never_leaks_or_raises(monkeypatch, capsys):
    calls = []

    def refuse(url, timeout):
        calls.append(url)
        raise OSError(f"cannot reach {url}")

    monkeypatch.setattr(backup_pg.urllib.request, "urlopen", refuse)
    monkeypatch.delenv("HEALTHCHECK_BACKUP_URL", raising=False)
    backup_pg._ping_outside(True)
    assert calls == []
    monkeypatch.setenv("HEALTHCHECK_BACKUP_URL", "https://hc-ping.com/secret-uuid")
    backup_pg._ping_outside(True)
    backup_pg._ping_outside(False)
    assert calls == ["https://hc-ping.com/secret-uuid", "https://hc-ping.com/secret-uuid/fail"]
    assert "secret-uuid" not in "".join(capsys.readouterr())


def test_failed_backup_pings_failure(tmp_path, monkeypatch):
    pings = []
    monkeypatch.setattr(sys, "argv", ["backup_pg.py", "--force"])
    monkeypatch.setattr(backup_pg, "BACKUP_DIR", tmp_path)
    monkeypatch.setattr(backup_pg, "_pre_cron_delay_seconds", lambda _now: 0)
    monkeypatch.setattr(backup_pg, "_ping_outside", pings.append)
    monkeypatch.setattr(backup_pg, "_backup_under_lock", lambda: sys.exit("container down"))
    with pytest.raises(SystemExit):
        backup_pg.backup()
    assert pings == [False]


def test_a_test_run_never_writes_to_the_configured_copy_folder(tmp_path):
    env = {**os.environ, "PG_BACKUP_COPY_DIR": str(tmp_path)}
    tests = Path(__file__).parent
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
         str(tests / "test_backup_pg_schema_scope.py"), str(tests / "test_backup_pg_atomic_publish.py")],
        env=env, cwd=tests.parents[2], capture_output=True, text=True, timeout=300)
    assert run.returncode == 0, run.stdout + run.stderr
    assert list(tmp_path.iterdir()) == []
