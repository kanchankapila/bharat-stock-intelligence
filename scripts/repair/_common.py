"""Shared runner for the AF-20261008-13 history-repair scripts.

Contract (spec 2026-10-08 sub-project B.4): DRY-RUN by default -- only SELECT count(*) runs and
per-table counts are printed. `--apply` performs the writes in ONE transaction, and is refused
(exit 2) unless `--dump-path` names a custom-format pg_dump made within MAX_DUMP_AGE_HOURS that holds the
rows of every table the ops write. Running with --apply is a production write and NEEDS user approval.

Each script builds a list of Op: the count SQL and the write SQL share the same predicate, so the
dry-run number is the number the write would touch.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from dataclasses import dataclass

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "server"))

MAX_DUMP_AGE_HOURS = 24


@dataclass
class Op:
    label: str          # what is printed, e.g. a table name
    verb: str           # delete / update / change / reattribute
    count_sql: str
    apply_sql: str
    params: tuple = ()


def parser(description: str) -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--apply", action="store_true", help="perform the writes (default: dry-run)")
    ap.add_argument("--dump-path", help="pg_dump -Fc file holding every table the repair writes, required with --apply")
    return ap


_TOC_SCAN_BYTES = 64 * 1024 * 1024  # a -Fc dump lists its TOC (plain strings) before any data block
_COPY = re.compile(rb'COPY (?:[\w"]+)\."?(\w+)"? \(')     # one per TABLE DATA entry: the tables whose ROWS are in the file
_WRITES = re.compile(r"\b(?:UPDATE(?!\s+SET\b)|DELETE\s+FROM|INSERT\s+INTO)\s+(?:ONLY\s+)?([a-z_][a-z0-9_.]*)", re.I)


def dump_problem(path: str | None) -> str | None:
    """Why `path` cannot be a pre-repair dump of anything, or None. What it holds: dump_coverage_problem."""
    if not path:
        return "--apply requires --dump-path (run pg_dump -Fc first)"
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        return f"dump file {path!r} does not exist or is empty"
    with open(path, "rb") as f:
        if not f.read(5) == b"PGDMP":
            return f"{path!r} does not look like a custom-format pg_dump file (use pg_dump -Fc)"
    age_h = (time.time() - os.path.getmtime(path)) / 3600
    if age_h > MAX_DUMP_AGE_HOURS:
        return f"dump {path!r} is {age_h:.0f}h old; take a fresh one (max {MAX_DUMP_AGE_HOURS}h)"
    return None


def written_tables(ops) -> list[str]:
    return sorted({t.split(".")[-1].lower() for op in ops for t in _WRITES.findall(op.apply_sql)})


def _chunks(conn, table: str) -> list[tuple[str, bool]]:
    if conn.execute("SELECT to_regclass('timescaledb_information.chunks')").fetchall()[0][0] is None:
        return []
    return [(r[0], bool(r[1])) for r in conn.execute(
        "SELECT chunk_name, is_compressed FROM timescaledb_information.chunks "
        "WHERE hypertable_schema = current_schema() AND hypertable_name = ?", (table,)).fetchall()]


def _chunk_id(name: str) -> int:
    m = re.search(r"_(\d+)_chunk$", name)
    return int(m.group(1)) if m else 0


def dump_coverage_problem(path: str, conn, tables) -> str | None:
    """Why `path` cannot restore the rows of `tables`, or None. A hypertable's rows live in its chunks, not in
    the parent `pg_dump -t` selects (AF-20261217-09); a chunk newer than every chunk in the dump is allowed."""
    with open(path, "rb") as f:
        held = {m.decode() for m in _COPY.findall(f.read(_TOC_SCAN_BYTES))}
    newest = max(map(_chunk_id, held), default=0)
    for t in tables:
        if t not in held:
            return f"{path!r} holds no data for {t}, which this repair writes"
        chunks = _chunks(conn, t)
        missing = [c for c, _ in chunks if c not in held and _chunk_id(c) <= newest]
        if chunks and (missing or not any(c in held for c, _ in chunks)):
            return (f"{path!r} is missing {len(missing) or len(chunks)} of {len(chunks)} chunks of hypertable {t}; "
                    "take a whole-database dump (scripts/backup_pg.py)")
        if any(z for _, z in chunks) and not any(h.startswith("compress_hyper_") for h in held):
            return f"{path!r} holds no compressed chunk data, where compressed rows of {t} live; take a whole-database dump"
    # backup_pg publishes a bharat_intel_*.dump only after reading every block back; any other file may be cut short.
    if tables and not re.fullmatch(r"bharat_intel_.*\.dump", os.path.basename(path)):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
        from pathlib import Path

        from backup_pg import _verify_dump
        ok, why = _verify_dump(Path(path))
        if not ok:
            return f"{path!r} cannot be read back in full: {why}"
    return None


def table_exists(conn, table: str) -> bool:
    return bool(conn.execute(
        "SELECT 1 FROM information_schema.tables WHERE table_schema = current_schema() AND table_name = ?",
        (table,)).fetchall())


def column_exists(conn, table: str, column: str) -> bool:
    return bool(conn.execute(
        "SELECT 1 FROM information_schema.columns "
        "WHERE table_schema = current_schema() AND table_name = ? AND column_name = ?",
        (table, column)).fetchall())


def run(args, conn, plan) -> int:
    """Dry-run or apply the ops `plan(conn)` returns as (ops, notes); returns the exit code.
    `conn` None opens a production connection AFTER the --apply refusal check. An `--auto` run is refused only
    when it has something to write: a missed nightly backup is not a failure on a night with nothing to repair."""
    problem = dump_problem(args.dump_path) if args.apply else None
    if problem and not getattr(args, "auto", False):
        print(f"REFUSED: {problem}")
        return 2
    own = conn is None
    if own:
        from db_compat import connect
        conn = connect()
    try:
        ops, notes = plan(conn)
        for n in notes:
            print(n)
        if args.apply and not problem:
            problem = dump_coverage_problem(args.dump_path, conn, written_tables(ops))
        if problem and ops:
            conn.rollback()
            print(f"REFUSED: {problem}")
            return 2
        totals: dict[tuple[str, str], int] = {}
        for op in ops:
            if args.apply:
                n = conn.execute(op.apply_sql, op.params).rowcount
            else:
                n = conn.execute(op.count_sql, op.params).fetchall()[0][0]
            totals[(op.label, op.verb)] = totals.get((op.label, op.verb), 0) + int(n)
        for (label, verb), n in totals.items():
            print(f"{label}: {'would ' + verb if not args.apply else verb + ' (done)'} {n}")
        if args.apply:
            conn.commit()
            print("APPLIED (committed)")
        else:
            conn.rollback()
            print("DRY-RUN: nothing written. Re-run with --apply --dump-path <pg_dump file> to write.")
        return 0
    except Exception:
        conn.rollback()
        raise
    finally:
        if own:
            conn.close()
