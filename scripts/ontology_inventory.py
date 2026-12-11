"""Read-only facts for every live table, so the ontology dictionary is written from evidence.

Per base table: columns (type, nullability, null fraction, distinct estimate, sample values), row
estimate, symbol/date depth (distinct dates, symbols, median dates per symbol, span), and the
source files that write it and read it. Output is one JSON document; nothing is written to the
database (read-only session, server-side timeout per statement).

    backend-python/venv/Scripts/python.exe scripts/ontology_inventory.py --out inventory.json
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src", "server"))
import psycopg2  # noqa: E402
from db_compat import database_url  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SYMBOL_COLS = ("symbol", "nse_symbol", "ticker", "stock_symbol")
DATE_COLS = ("date", "trade_date", "as_of_date", "snapshot_date", "observed_session", "session_date",
             "computed_at", "captured_at", "fetched_at", "created_at", "updated_at")
WRITE_RE = r"(INSERT\s+INTO|UPDATE|COPY|DELETE\s+FROM|to_sql\(\s*['\"]|upsert\w*\(\s*['\"])\s*\"?{t}\b"


def source_files():
    out = subprocess.run(["git", "ls-files", "src", "scripts", "backend-python/*.py"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout.split()
    keep = []
    for f in out:
        if not f.endswith((".py", ".ts", ".tsx", ".mjs")):
            continue
        if re.search(r"(__tests__|/tests?/|\.test\.|test_)", f):
            continue
        try:
            with open(os.path.join(ROOT, f), encoding="utf-8", errors="ignore") as fh:
                keep.append((f, fh.read()))
        except OSError:
            pass
    return keep


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeout", type=int, default=30)
    ap.add_argument("--tables", default="", help="comma-separated subset")
    a = ap.parse_args()

    conn = psycopg2.connect(
        database_url().replace("postgresql+psycopg2://", "postgresql://", 1),
        options=f"-c default_transaction_read_only=on -c statement_timeout={a.timeout * 1000}",
        application_name="ontology-inventory-readonly")
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("""SELECT c.table_name, c.column_name, c.data_type, c.is_nullable,
                          col_description(format('%I', c.table_name)::regclass, c.ordinal_position)
                   FROM information_schema.columns c
                   JOIN information_schema.tables t USING (table_schema, table_name)
                   WHERE c.table_schema = current_schema() AND c.table_name NOT LIKE 'pg\\_%'
                     AND c.table_name NOT LIKE 'kg\\_%'
                   ORDER BY c.table_name, c.ordinal_position""")
    tables = {}
    for t, col, typ, nul, comment in cur.fetchall():
        tables.setdefault(t, []).append({"name": col, "type": typ, "nullable": nul == "YES",
                                         "comment": comment})
    if a.tables:
        want = set(a.tables.split(","))
        tables = {t: c for t, c in tables.items() if t in want}

    cur.execute("""SELECT s.tablename, s.attname, s.null_frac, s.n_distinct,
                          array_to_string((s.most_common_vals::text::text[])[1:5], ' | ')
                   FROM pg_stats s WHERE s.schemaname = current_schema()""")
    stats = {(t, c): (nf, nd, mcv) for t, c, nf, nd, mcv in cur.fetchall()}
    cur.execute("SELECT relname, reltuples::bigint FROM pg_class WHERE relkind IN ('r','p')")
    est = dict(cur.fetchall())
    files = source_files()

    result = {}
    for t, cols in sorted(tables.items()):
        for c in cols:
            s = stats.get((t, c["name"]))
            if s:
                c["null_frac"] = round(s[0], 3) if s[0] is not None else None
                c["n_distinct"] = s[1]
                c["sample"] = (s[2] or "")[:200]
        names = {c["name"] for c in cols}
        info = {"columns": cols, "row_estimate": est.get(t)}
        sym = next((c for c in SYMBOL_COLS if c in names), None)
        dcol = next((c for c in DATE_COLS if c in names), None)
        if dcol:
            try:
                cur.execute(f'SELECT min("{dcol}")::text, max("{dcol}")::text, '
                            f'count(DISTINCT "{dcol}"::date) FROM "{t}"')
                info["date_col"], (info["min_date"], info["max_date"], info["distinct_dates"]) = \
                    dcol, cur.fetchone()
                if sym:
                    cur.execute(f'SELECT count(*), percentile_cont(0.5) WITHIN GROUP (ORDER BY n) '
                                f'FROM (SELECT "{sym}", count(DISTINCT "{dcol}"::date) n FROM "{t}" '
                                f'GROUP BY 1) x')
                    info["symbols"], info["median_dates_per_symbol"] = cur.fetchone()
            except psycopg2.Error as exc:
                info["depth_error"] = str(exc).splitlines()[0][:160]
        pat = re.compile(r"\b" + re.escape(t) + r"\b")
        wpat = re.compile(WRITE_RE.format(t=re.escape(t)), re.I)
        info["writers"] = [f for f, txt in files if wpat.search(txt)]
        info["readers"] = [f for f, txt in files if pat.search(txt) and f not in info["writers"]]
        result[t] = info
        print(f"{t}: {len(cols)} cols, writers={len(info['writers'])} readers={len(info['readers'])}",
              file=sys.stderr)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1, default=str)
    print(f"[inventory] {len(result)} tables, {sum(len(v['columns']) for v in result.values())} "
          f"columns, {len(files)} source files scanned", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
