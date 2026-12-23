"""
backup_pg.py — logical backup/restore for the TimescaleDB instance (P5 hardening).

Uses the running container's own `pg_dump`/`pg_restore` (version-matched to the server)
via `docker exec`, so no local Postgres client install is required. Custom format (-Fc):
compressed, and restorable selectively with pg_restore.

  Backup (default):   python scripts/backup_pg.py
                      -> backups/bharat_intel_YYYYMMDD_HHMMSS.dump  (keeps last N)
                      Runs near its 23:15 IST cron_restart fire, or catches up a backup
                      older than 26 hours outside market hours; --force bypasses the gate.
  List a dump's TOC:  python scripts/backup_pg.py --list <file>
  Restore (DESTRUCTIVE, requires --yes):
                      python scripts/backup_pg.py --restore <file> --yes

TimescaleDB note: hypertables (stock_ohlcv, feature_store, confluence_signals, ...) must
be restored with the extension in restore-mode, or chunk metadata is corrupted. The
--restore path wraps pg_restore in timescaledb_pre_restore()/_post_restore() automatically,
and drops+recreates the target database rather than using `pg_restore --clean` (the
timescaledb image preloads the extension into every database via template1, and --clean's
DROP EXTENSION + CREATE EXTENSION in one long pg_restore session always fails against a
preloaded extension — see the comment in restore() for the live-verified failure mode).
A plain `pg_restore` of this dump WILL break hypertables — use this script.

Each completed backup() run is fully read-back verified before its `.dump.partial` is
atomically published as `.dump`, then recorded in `job_heartbeat` under 'pg-backup'. Both exist because an unscheduled, unmonitored
backup script is indistinguishable from no backup at all: this file sat in the repo unreferenced
by queues.ts, jobRegistry.ts or ecosystem.config.cjs, so nothing ever ran it and nothing could
have noticed. A dump whose TOC cannot be read is a file, not a backup -- verifying at WRITE time
turns a silent restore-day failure into a same-day alert (dataQualityChecks' 'pg-backup-recency').
"""
import hashlib
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src", "server"))

CONTAINER = os.environ.get("PG_CONTAINER", "bharat_timescaledb")
PG_USER = os.environ.get("POSTGRES_USER", "bharat")
PG_PASS = os.environ.get("POSTGRES_PASSWORD", "bharat")
PG_DB = os.environ.get("POSTGRES_DB", "bharat_intel")
RETENTION = int(os.environ.get("PG_BACKUP_RETENTION", "7"))
BACKUP_DIR = Path(os.environ.get("PG_BACKUP_DIR") or (Path(__file__).resolve().parent.parent / "backups"))
HEARTBEAT_JOB = "pg-backup"
BACKUP_RESERVE_BYTES = 2 * 1024**3

# A dump on the same disk as the database survives corruption and deletion, not disk loss or
# host loss -- which are the failure modes a single-box deployment actually faces. PG_BACKUP_COPY_DIR
# names an existing folder on another disk (or one a cloud client syncs) that each verified dump is
# copied to. It is never created here: a missing folder means the drive is not plugged in.
COPY_DIR = Path(os.environ["PG_BACKUP_COPY_DIR"]) if os.environ.get("PG_BACKUP_COPY_DIR") else None
COPY_RETENTION = max(int(os.environ.get("PG_BACKUP_COPY_RETENTION", "3")), 1)
COPY_HEARTBEAT_JOB = "pg-backup-copy"

# Target: ecosystem.config.cjs's cron_restart '15 23 * * *' (23:15 IST daily).
_SCHEDULE_IST_HOUR, _SCHEDULE_IST_MINUTE = 23, 15
# 5 min, not generous: pm2's croner fires a cron_restart app at the exact scheduled minute (this
# guard runs before any DB/network work), and the nearest neighbouring job (gf-divergence-daily,
# 22:15 IST) is only 60 min away -- a wider tolerance would let a single off-schedule pm2 restart
# land inside BOTH jobs' acceptance windows at once. See the TS twin's isWithinScheduleWindow
# doc comment (market-calendar/session-calendar.ts) for the full reasoning.
_SCHEDULE_TOLERANCE_MINUTES = 5
_POST_CRON_SETTLE_SECONDS = 60  # observed PM2 launches as late as 23:15:17


def _pre_cron_delay_seconds(now_ist: datetime) -> float:
    """Hold an early PM2 launch past the cron boundary so cron_restart cannot kill a live dump."""
    target = now_ist.replace(hour=_SCHEDULE_IST_HOUR, minute=_SCHEDULE_IST_MINUTE,
                             second=0, microsecond=0)
    early = (target - now_ist).total_seconds()
    return early + _POST_CRON_SETTLE_SECONDS if 0 < early <= _SCHEDULE_TOLERANCE_MINUTES * 60 else 0.0


@contextmanager
def _backup_lock(path: Path, wait_seconds: float = 30):
    """OS-released, cross-process lock; a crashed backup cannot strand the next night."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with os.fdopen(os.open(path, os.O_RDWR | os.O_CREAT, 0o600), "r+b") as fh:
        if os.fstat(fh.fileno()).st_size == 0:
            fh.write(b"\0")
            fh.flush()
        deadline = time.monotonic() + wait_seconds
        while True:
            fh.seek(0)
            try:
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    yield False
                    return
                time.sleep(0.2)
        try:
            yield True
        finally:
            fh.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def _is_within_schedule_window() -> bool:
    """True near the intended 23:15 IST fire time (see the TS twin of this guard,
    market-calendar's isWithinScheduleWindow, for the live 2026-09-03 incident this fixes:
    a pm2 ecosystem restart at 09:20 IST fired every cron_restart app immediately, including
    this one -- a full pg_dump mid-morning during market hours, blocking a concurrent schema
    migration and every other session's job_heartbeat reads for ~12 minutes)."""
    now_ist = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
    target = now_ist.replace(hour=_SCHEDULE_IST_HOUR, minute=_SCHEDULE_IST_MINUTE, second=0, microsecond=0)
    diff_minutes = abs((now_ist - target).total_seconds()) / 60
    return min(diff_minutes, 1440 - diff_minutes) <= _SCHEDULE_TOLERANCE_MINUTES


CATCH_UP_AFTER_HOURS = 26      # nightly cadence + the ~15 min a dump takes + slack


def _newest_dump_age_hours(now: float | None = None) -> float | None:
    """Age of the last verified dump, never the newest nonempty (possibly partial) file.

    A killed pg_dump leaves a plausible-looking file but does not record success. Require
    both the durable success receipt and a dump written shortly before it. If either is
    unavailable, the off-schedule guard should permit a catch-up outside market hours.
    """
    if not BACKUP_DIR.exists():
        return None
    try:
        from db_compat import connect
        conn = connect()
        try:
            row = conn.execute(
                "SELECT last_success_at FROM job_heartbeat WHERE job_name = ?",
                (HEARTBEAT_JOB,),
            ).fetchone()
        finally:
            conn.close()
        if row is None or row[0] is None:
            return None
        success_at = float(row[0]) / 1000
        # pg_dump can run for over an hour; verification follows before the receipt.
        # An unrelated fresh, unfinished dump cannot match an older receipt.
        has_verified_artifact = any(
            path.is_file()
            and path.stat().st_size > 0
            and 0 <= success_at - path.stat().st_mtime <= 4 * 3600
            for path in BACKUP_DIR.glob(f"{PG_DB}_*.dump")
        )
        if not has_verified_artifact:
            return None
        return ((now if now is not None else time.time()) - success_at) / 3600
    except Exception as exc:  # noqa: BLE001
        print(f"[BACKUP] WARNING: verified dump age unavailable: {exc}", file=sys.stderr)
        return None


def _catch_up_due(now_ist: datetime | None = None, dump_age_hours: float | None = None) -> bool:
    """A nightly slot that never fired (host asleep or pm2 down at 23:15 IST, 2026-10-14) leaves
    the only chance at the next post-boot launch, which the off-schedule guard used to discard,
    stretching the recovery point past two days. Run it then -- but never inside market hours
    (09:00-17:00 IST), the reason the guard exists."""
    now_ist = now_ist or (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30))
    age = dump_age_hours if dump_age_hours is not None else _newest_dump_age_hours()
    if now_ist.weekday() < 5 and 9 <= now_ist.hour < 17:
        return False
    return age is None or age > CATCH_UP_AFTER_HOURS


def _record_heartbeat(ok: bool, detail: str, job: str = HEARTBEAT_JOB) -> None:
    """Stamp job_heartbeat so an unrun or failing backup is visible to existing monitoring.

    Never raises: a DB blip must not turn a SUCCESSFUL dump into a failed exit code. The dump
    on disk is the thing that matters; the heartbeat is how anyone finds out about it.
    """
    now_ms = int(time.time() * 1000)
    try:
        from db_compat import connect
        conn = connect()
        try:
            conn.execute(
                """INSERT INTO job_heartbeat
                       (job_name, last_status, last_run_at, last_success_at, last_error,
                        run_count, fail_count)
                   VALUES (?, ?, ?, ?, ?, 1, ?)
                   ON CONFLICT (job_name) DO UPDATE SET
                       last_status     = excluded.last_status,
                       last_run_at     = excluded.last_run_at,
                       last_success_at = COALESCE(excluded.last_success_at,
                                                  job_heartbeat.last_success_at),
                       last_error      = excluded.last_error,
                       run_count       = job_heartbeat.run_count + 1,
                       fail_count      = job_heartbeat.fail_count + ?""",
                (job, "success" if ok else "failed", now_ms,
                 now_ms if ok else None, None if ok else detail[:2000],
                 0 if ok else 1, 0 if ok else 1),
            )
            conn.commit()
        finally:
            conn.close()
    except Exception as exc:                                       # noqa: BLE001
        print(f"[BACKUP] WARNING: could not record heartbeat: {exc}", file=sys.stderr)


def _ping_outside(ok: bool) -> None:
    """Tell the outside monitor (HEALTHCHECK_BACKUP_URL) how the backup went. It alerts when no ping
    arrives, which is the only way to hear about a backup that never started. Never raises."""
    url = os.environ.get("HEALTHCHECK_BACKUP_URL", "").strip().rstrip("/")
    if not url:
        return
    if not url.startswith("https://"):
        print("[BACKUP] WARNING: HEALTHCHECK_BACKUP_URL is not an https URL; no outside alert", file=sys.stderr)
        return
    try:
        with urllib.request.urlopen(url if ok else f"{url}/fail", timeout=10) as res:
            # Healthchecks.io answers 200 "OK (not found)" for a URL that matches no check.
            if b"not found" in res.read(200).lower():
                print("[BACKUP] WARNING: HEALTHCHECK_BACKUP_URL matches no check; no outside alert", file=sys.stderr)
    except Exception as exc:                                       # noqa: BLE001
        # The URL works as a password for the check, so only the error type is printed.
        print(f"[BACKUP] WARNING: outside ping not delivered: {type(exc).__name__}", file=sys.stderr)


def _sha256(path: Path) -> str:
    with open(path, "rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def _copy_offsite(dump: Path) -> str | None:
    """Copy a verified dump to COPY_DIR and read it back. Returns the problem, or None when it worked.

    The newest COPY_RETENTION copies are kept, and older ones go only after the new copy is proven."""
    pending = COPY_DIR / f"{dump.name}.partial"
    try:
        if not COPY_DIR.is_dir():
            return f"copy folder {COPY_DIR} is not there (is the drive plugged in?)"
        if COPY_DIR.resolve() == dump.parent.resolve():
            return "PG_BACKUP_COPY_DIR is the backup folder itself"
        if COPY_DIR.stat().st_dev == dump.stat().st_dev:
            print("[BACKUP] WARNING: the copy folder is on the same drive as the backup; it survives a disk "
                  "failure only if a cloud client syncs it", file=sys.stderr)
        for stale in COPY_DIR.glob(f"{PG_DB}_*.dump.partial"):
            stale.unlink()
        shutil.copyfile(dump, pending)
        if _sha256(pending) != _sha256(dump):
            pending.unlink()
            return "the copy did not match the original and was removed"
        os.replace(pending, COPY_DIR / dump.name)
        copies = sorted(COPY_DIR.glob(f"{PG_DB}_*.dump"), key=lambda p: p.name, reverse=True)
        for old in copies[COPY_RETENTION:]:
            old.unlink()
        return None
    except OSError as exc:
        try:
            pending.unlink(missing_ok=True)
        except OSError:
            pass
        return f"{type(exc).__name__}: {exc}"


def _docker_base(interactive: bool) -> list[str]:
    flag = "-i" if interactive else ""
    cmd = ["docker", "exec"]
    if flag:
        cmd.append(flag)
    cmd += ["-e", f"PGPASSWORD={PG_PASS}", CONTAINER]
    return cmd


def _check_container() -> None:
    r = subprocess.run(
        ["docker", "ps", "--filter", f"name=^{CONTAINER}$", "--format", "{{.Names}}"],
        capture_output=True, text=True,
    )
    if CONTAINER not in r.stdout:
        sys.exit(f"[BACKUP] container '{CONTAINER}' is not running. `docker compose up -d timescaledb` first.")


def backup() -> None:
    if "--force" not in sys.argv[1:] and not _is_within_schedule_window() and not _catch_up_due():
        print(
            "[BACKUP] off-schedule invocation (expected ~23:15 IST daily) -- likely a pm2 "
            "registration/restart launch, not the real cron fire. Skipping (pass --force to run manually)."
        )
        return
    with _backup_lock(BACKUP_DIR / f".{PG_DB}.backup.lock") as acquired:
        if not acquired:
            print("[BACKUP] another backup holds the lock; duplicate launch skipped")
            return
        delay = _pre_cron_delay_seconds(datetime.now(timezone.utc) + timedelta(hours=5, minutes=30))
        if delay:
            print(f"[BACKUP] early cron-boundary launch; waiting {delay:.1f}s before dumping")
            time.sleep(delay)
        try:
            _backup_under_lock()
        except SystemExit:
            _ping_outside(False)
            raise


def _required_bytes(prior_size: int) -> int:
    return 2 * prior_size + BACKUP_RESERVE_BYTES


def _capacity_problem() -> str | None:
    """Keep room for a new archive plus observed concurrent disk consumption."""
    archives = sorted(BACKUP_DIR.glob(f"{PG_DB}_*.dump"),
                      key=lambda path: path.stat().st_mtime, reverse=True)
    prior_size = archives[0].stat().st_size if archives else 0
    free = shutil.disk_usage(BACKUP_DIR).free
    required = _required_bytes(prior_size)
    if free < required:
        return (f"Insufficient backup disk free space: {free} bytes available; "
                f"need {required} bytes (twice latest archive plus reserve).")
    return None


def _make_room_for_backup() -> list[Path]:
    """Delete the archives _prune would remove after this dump, but only when that alone makes it fit."""
    archives = sorted(BACKUP_DIR.glob(f"{PG_DB}_*.dump"),
                      key=lambda path: path.stat().st_mtime, reverse=True)
    if not archives:
        return []
    required = _required_bytes(archives[0].stat().st_size)
    free = shutil.disk_usage(BACKUP_DIR).free
    candidates = archives[max(RETENTION - 1, 1):]
    if free >= required or free + sum(p.stat().st_size for p in candidates) < required:
        return []
    for old in candidates:
        old.unlink()
        print(f"[BACKUP] pruned old backup {old.name} to make room for the next dump")
    return candidates


def _backup_under_lock() -> None:
    _check_container()
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    _make_room_for_backup()
    capacity_error = _capacity_problem()
    if capacity_error:
        _record_heartbeat(False, capacity_error)
        sys.exit(f"[BACKUP] {capacity_error}")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    for attempt in range(1000):
        suffix = "" if attempt == 0 else f"_{attempt:03d}"
        out = BACKUP_DIR / f"{PG_DB}_{ts}{suffix}.dump"
        pending = out.with_name(f"{out.name}.partial")
        if not out.exists() and not pending.exists():
            break
    else:
        raise RuntimeError(f"No free backup filename for {ts}")

    cmd = _docker_base(interactive=False) + [
        "pg_dump", "-U", PG_USER, "-d", PG_DB, "-Fc", "--no-owner",
        # AF-20260917-06: disposable test schemas can disappear between dump
        # enumeration and locking. Exclude only the UUID-shaped fixture names;
        # never use --schema=public (that would omit TimescaleDB chunk data).
        "--exclude-schema=pytest_[0-9a-f]{12}",
        "--exclude-schema=vitest_[0-9a-f]{12}",
    ]
    print(f"[BACKUP] dumping {PG_DB} -> {pending.name} ...")
    with open(pending, "wb") as fh:
        proc = subprocess.run(cmd, stdout=fh, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        pending.unlink(missing_ok=True)
        # Keep the TAIL, not the head: TimescaleDB's circular-FK warnings on its own catalog
        # tables (hypertable/chunk/continuous_agg) are benign boilerplate that pg_dump repeats
        # for every affected table, and they front-load enough text that a head-truncated
        # message cuts off exactly where the real fatal "pg_dump: error: ..." line starts --
        # found 2026-08-27 diagnosing a live 5/31 pg-backup failure rate: job_heartbeat's
        # stored error read "...pg_dump: er" with the actual cause never recorded anywhere.
        stderr_text = proc.stderr.decode(errors='replace')
        msg = f"pg_dump failed: {stderr_text[-2000:]}"
        _record_heartbeat(False, msg)
        sys.exit(f"[BACKUP] {msg}")

    size_mb = pending.stat().st_size / 1_048_576

    # Verify at WRITE time. pg_dump can exit 0 having produced a truncated file (disk filling
    # mid-write is the realistic case on a single box), and a dump whose TOC cannot be read is
    # a file, not a backup. Reading it back is the only check that distinguishes the two, and
    # restore day is the worst possible moment to find out.
    ok, toc_err = _verify_dump(pending)
    if not ok:
        pending.unlink(missing_ok=True)
        msg = f"dump failed verification and was deleted (corrupt/truncated): {toc_err[:1000]}"
        _record_heartbeat(False, msg)
        sys.exit(f"[BACKUP] {msg}")

    # A PM2/host kill during pg_dump leaves only .partial. Publish into the retained
    # *.dump set in one same-directory rename, after the full data-block readback.
    os.replace(pending, out)
    print(f"[BACKUP] wrote {out} ({size_mb:.1f} MB), TOC verified")
    _prune()
    _record_heartbeat(True, f"{out.name} ({size_mb:.1f} MB)")
    # The local dump is good whatever happens here, so a failed copy never fails the backup itself.
    problem = _copy_offsite(out) if COPY_DIR else None
    if COPY_DIR:
        _record_heartbeat(problem is None, problem or out.name, COPY_HEARTBEAT_JOB)
        print(f"[BACKUP] WARNING: second copy failed: {problem}" if problem
              else f"[BACKUP] second copy verified in {COPY_DIR}", file=sys.stderr if problem else sys.stdout)
    _ping_outside(problem is None)


def _verify_dump(path: Path) -> tuple[bool, str]:
    """True when the dump's table of contents AND every data block read back.

    The TOC check alone cannot see truncation: a -Fc dump streamed to stdout writes its TOC
    first, so 2026-09-10's dump, cut off at 1.55GB of ~4.3GB when the WSL2 VM died mid-dump,
    listed 496 TABLE DATA entries and read as valid. `pg_restore -f /dev/null` reads every
    block and failed it with "could not read from input file: end of file" (~5 min on a
    complete 4.2GB dump).
    """
    cmd = _docker_base(interactive=True) + ["pg_restore", "--list"]
    with open(path, "rb") as fh:
        r = subprocess.run(cmd, stdin=fh, capture_output=True, text=True)
    if r.returncode != 0:
        return False, r.stderr
    if "TABLE DATA" not in r.stdout:
        return False, "TOC readable but contains no TABLE DATA entries — dump is effectively empty"
    cmd = _docker_base(interactive=True) + ["pg_restore", "-f", "/dev/null"]
    with open(path, "rb") as fh:
        r = subprocess.run(cmd, stdin=fh, capture_output=True, text=True)
    if r.returncode != 0:
        return False, f"data blocks unreadable (truncated?): {r.stderr[-1000:]}"
    return True, ""


# A killed run (pm2/host/VM death) leaves its ~5.8 GB `.dump.partial` behind; the `*.dump` glob below
# never sees it. Dump + full read-back verification measured ~25 min and the script itself bounds
# dump-to-receipt at 4h (_newest_dump_age_hours), so 6h is safely past any live run yet well inside
# the 24h cadence: a dead run's partial is gone by the next successful backup.
PARTIAL_MAX_AGE_HOURS = 6


def _prune_stale_partials() -> None:
    """Only called from _prune(), i.e. while this process holds the cross-process backup lock, so no
    OTHER dump can be in flight and this run's own partial was already renamed. mtime age is the
    belt-and-braces guard for a partial that is not yet old enough to be a corpse."""
    cutoff = time.time() - PARTIAL_MAX_AGE_HOURS * 3600
    for part in BACKUP_DIR.glob(f"{PG_DB}_*.dump.partial"):
        if part.stat().st_mtime < cutoff:
            part.unlink()
            print(f"[BACKUP] pruned stale partial dump {part.name}")


def _prune() -> None:
    _prune_stale_partials()
    dumps = sorted(BACKUP_DIR.glob(f"{PG_DB}_*.dump"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in dumps[RETENTION:]:
        old.unlink()
        print(f"[BACKUP] pruned old backup {old.name}")


def list_toc(path: str) -> None:
    _check_container()
    p = Path(path)
    if not p.exists():
        sys.exit(f"[BACKUP] no such file: {path}")
    cmd = _docker_base(interactive=True) + ["pg_restore", "--list"]
    with open(p, "rb") as fh:
        r = subprocess.run(cmd, stdin=fh, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"[BACKUP] pg_restore --list failed (corrupt dump?):\n{r.stderr}")
    print(r.stdout)


def restore(path: str) -> None:
    _check_container()
    p = Path(path)
    if not p.exists():
        sys.exit(f"[BACKUP] no such file: {path}")

    # Drop and recreate the database rather than `pg_restore --clean` on top of it. The
    # timescaledb Docker image installs the extension into template1, so every database on
    # this container -- fresh or existing -- already has it. --clean's DROP EXTENSION then
    # CREATE EXTENSION run inside ONE long-lived pg_restore session, but TimescaleDB's .so is
    # already loaded into that backend at fork time (shared_preload_libraries) and requires
    # CREATE EXTENSION to be the literal first statement of a *fresh* session -- so the
    # CREATE EXTENSION always fails ("already been loaded with another version"),
    # _timescaledb_internal (just dropped by the CASCADE) is never recreated, and every
    # compressed-hypertable chunk table restore fails with "schema does not exist".
    # Live-verified 2026-08-20: the naive --clean restore aborted with 7-8 errors and
    # post_restore() itself then failed non-zero. DROP+CREATE DATABASE (the new DB still gets
    # the extension via template1) plus a plain pg_restore with no --clean restores cleanly:
    # 215/215 tables, 24/24 hypertables, exact row-count match against the source. This is
    # also just what "restore" should mean for a script already gated behind --yes as
    # DESTRUCTIVE -- replace the database outright, not patch objects inside it.
    maint = _docker_base(interactive=False) + ["psql", "-U", PG_USER, "-d", "postgres", "-c"]
    print(f"[RESTORE] dropping and recreating database {PG_DB} ...")
    subprocess.run(maint + [f"DROP DATABASE IF EXISTS {PG_DB} WITH (FORCE);"], check=True)
    subprocess.run(maint + [f"CREATE DATABASE {PG_DB};"], check=True)

    psql = _docker_base(interactive=False) + ["psql", "-U", PG_USER, "-d", PG_DB, "-c"]
    print("[RESTORE] timescaledb_pre_restore() ...")
    subprocess.run(psql + ["SELECT timescaledb_pre_restore();"], check=True)

    print(f"[RESTORE] pg_restore {p.name} ...")
    cmd = _docker_base(interactive=True) + ["pg_restore", "-U", PG_USER, "-d", PG_DB, "--no-owner"]
    with open(p, "rb") as fh:
        r = subprocess.run(cmd, stdin=fh, stderr=subprocess.PIPE)
    if r.returncode != 0:
        print(f"[RESTORE] pg_restore reported issues:\n{r.stderr.decode(errors='replace')[:2000]}")

    print("[RESTORE] timescaledb_post_restore() ...")
    subprocess.run(psql + ["SELECT timescaledb_post_restore();"], check=True)
    print("[RESTORE] done.")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args == ["--force"]:
        backup()
    elif args[0] == "--list" and len(args) == 2:
        list_toc(args[1])
    elif args[0] == "--restore" and len(args) >= 2:
        if "--yes" not in args:
            sys.exit("[RESTORE] refusing to overwrite the live DB without --yes.")
        restore(args[1])
    else:
        sys.exit(__doc__)
