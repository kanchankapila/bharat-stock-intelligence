"""Flatten every JSON-bearing column of the live database to leaf paths (read-only).

    backend-python/venv/Scripts/python.exe scripts/datamap_extract.py --out <cache.json>

A column counts as JSON when its type is json/jsonb, or when any of its first 400 text values parses to an
object or array: 15 of the columns that hold JSON do not say so in their name.

Paths: `a.b` for objects, `a[]` for array elements. Keys that are DATA rather than field names (dates,
symbols, ids) collapse to one placeholder such as `{SYMBOL}`, otherwise one map becomes thousands of "fields".
Dates and numbers collapse on sight; symbols only where most keys of that object are symbols (BSE is itself an
NSE ticker, so a BSE/NSE pair of fields must survive); the other data-keyed maps are listed in DATA_KEYED.
A string leaf that is itself JSON is parsed too.
A table sent as rows of cells keeps each cell apart: `list[][#3 ltp]`, named from the payload's own header row
where it has one. A name/value list keeps each name apart where the name is a fixed vocabulary (NAMED_LISTS):
`sma_parameters[name=SMA20].value`.
Small columns are read in full; large ones are sampled per payload shape (endpoint, setting key, signal source)
over a hash of the row key, and the report says how many rows were read and how many paths appeared only
in the last half of them (0 = the sample had stopped finding new keys).
"""
import argparse
import json
import os
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "server"))
import psycopg2  # noqa: E402
from db_compat import database_url  # noqa: E402

# Column that says which payload shape a row holds; paths are kept apart per value.
SHAPE = {
    ("extra_endpoint_responses", "response_json"): "endpoint_name",
    ("url_fetches", "raw_json"): "endpoint_id",
    ("app_settings", "value"): "key",
    ("fundamental_observations", "values_json"): "source_table",
    ("market_evidence", "content"): "source_type",
    ("market_decision_evidence", "value_json"): "metric",
    ("market_claim", "object_value"): "predicate",
    ("market_graph_node", "attributes"): "node_type",
    ("mover_snapshots", "payload_json"): "source",
    ("stock_corporate_action_history", "detail"): "source",
    ("investsights_announcement_intel", "extra_json"): "source",
    ("market_data_contract", "contract"): None,
}
SECRET = re.compile(r"token|secret|passw|cookie|authori[sz]ation|api[-_]?key|chat_id|session[-_]?id|bearer|jwt|email|x-csrf|signature", re.I)
SECRET_VALUE = re.compile(r"eyJ[\w-]{10,}\.|Bearer\s+\S+|\b\d{8,10}:[\w-]{30,}|[\w.+-]+@[\w-]+\.\w{2,}"
                          r"|[?&](token|api_?key|key|crumb|auth|sig|signature|password|pwd|access_token|session)=[^&\s]+", re.I)
# Personal rows: the holdings, notes and sessions of the person who runs this platform. No sample is ever taken.
PERSONAL = {"users", "user_sessions", "portfolio_holdings", "mf_portfolio_holdings", "watchlist", "trade_journal",
            "todos", "price_alerts", "telegram_report_log"}
# Objects whose keys are data. (table, column, shape or None, parent path) -> placeholder. Found by listing every
# parent with more than 40 distinct keys and reading them.
DATA_KEYED = {
    ("confluence_signals", "screener_weights_json", None, ""): "{SCREENER_ID}",
    ("screener_weight_history", "screener_overrides_json", None, ""): "{SCREENER_ID}",
    ("app_settings", "value", "job_digest_last_state", ""): "{CHECK_OR_JOB}",
    ("job_sweep_results", "tables_written", None, ""): "{TABLE}",
    ("model", "cv_report", None, "feature_coverage"): "{FEATURE}",
}
FULL_SCAN_MB = 60
SAMPLE_ROWS = 6000

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ].*)?$|^\d{4}-\d{2}$|^\d{1,2}[-/ ]?[A-Za-z]{3}[-/ ,]*\d{2,4}$|^[A-Z][a-z]{2}[- ,']*\d{2,4}$|^\d{8}$|^\d{6}$|^\d{2}[-/]\d{2}[-/]\d{4}$")
NUMERIC = re.compile(r"^-?\d+(\.\d+)?$")
TICKER = re.compile(r"^[A-Z0-9][A-Z0-9&\-]{1,19}$")


def key_kind(k):
    return "{DATE}" if DATE.match(k) else "{N}" if NUMERIC.match(k) else None


SEP = "\x1f"  # between path segments while walking: vendor keys contain dots ("Book Value (Rs.)")


def collapse(paths, symbols, table, column, shape):
    """Merge data-keyed objects into one placeholder path; see the module docstring."""
    changed = True
    while changed:
        changed = False
        kids = defaultdict(set)
        for p in paths:
            seg = p.split(SEP)
            for i in range(len(seg)):
                kids[SEP.join(seg[:i])].add(seg[i])
        for parent, ks in kids.items():
            dotted = parent.replace(SEP, ".")
            ph = DATA_KEYED.get((table, column, shape, dotted)) or DATA_KEYED.get((table, column, None, dotted))
            real = {re.sub(r"\[.*$", "", k) for k in ks if not k.startswith("{")}
            if not ph and len(real) >= 3 and sum(k in symbols and bool(TICKER.match(k)) for k in real) > 0.6 * len(real):
                ph = "{SYMBOL}"
            if not ph or not real or (table, column) == ("$", "$"):
                continue
            pre, out = parent + SEP if parent else "", {}
            for p, e in paths.items():
                if p.startswith(pre) and not p[len(pre):].startswith("{") and p != "$":
                    k, _, rest = p[len(pre):].partition(SEP)
                    arr = k[len(re.sub(r"\[.*$", "", k)):]
                    p = pre + ph + arr + (SEP + rest if rest else "")
                    changed = True
                o = out.get(p)
                if o is None:
                    out[p] = e
                else:
                    o["types"] |= e["types"]
                    o["n"] += e["n"]
                    o["sample"] = o["sample"] if o["sample"] is not None else e["sample"]
                    o["first_row"] = min(o["first_row"], e["first_row"])
            paths = out
            if changed:
                break
    return {p.replace(SEP, "."): e for p, e in paths.items()}


def redact(key_path, v):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, default=str)
    key_path = key_path.replace(SEP, ".")
    if SECRET.search(key_path) or SECRET_VALUE.search(s):
        return "[redacted]"
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= 80 else s[:77] + "..."


def jtype(v):
    return ("null" if v is None else "boolean" if isinstance(v, bool) else "number" if isinstance(v, (int, float))
            else "string" if isinstance(v, str) else "array" if isinstance(v, list) else "object")


HEADER_KEYS = ("tableHeaders", "tableHeader", "header", "headers")
# Lists of {name, value} whose names are a fixed vocabulary, so each name is its own field.
NAMED_LISTS = [(re.compile(p), k) for p, k in (
    (r"(sma|ema|oscillator)_parameters?$", "name"), (r"beta_analysis$", "label"), (r"valuation_tbl\.list$", "name"),
    (r"^data\.(sma|ema|indicators|crossover)$", "key"), (r"sectDow_dow_[wm]\.stock$", "text"),
    (r"(positive|negative)MovementList$", "label"))]


def header_names(d):
    """Every header row this object carries, by length: a payload can hold one for the list and one for a nested table."""
    out = {}
    for k in HEADER_KEYS:
        h = d.get(k)
        if isinstance(h, list) and h:
            names = [(x.get("unique_name") or x.get("name")) if isinstance(x, dict) else x for x in h]
            if all(isinstance(n, str) for n in names):
                out[len(names)] = names
    return out


class Paths:
    """path -> types, rows seen, first real sample, row index at which it was first met."""

    def __init__(self):
        self.p, self.rows = {}, 0

    def leaf(self, path, v):
        e = self.p.get(path)
        if e is None:
            e = self.p[path] = {"types": set(), "n": 0, "sample": None, "first_row": self.rows}
        e["types"].add(jtype(v))
        e["n"] += 1
        if e["sample"] is None and v not in (None, "", [], {}, "-", "NA") and str(v).strip():
            e["sample"] = redact(path, v)

    def walk(self, v, path, heads=None):
        if isinstance(v, dict) and v:
            heads = header_names(v) or heads
            for k, x in v.items():
                kk = key_kind(k) or re.sub(r"\s+", " ", k)
                self.walk(x, f"{path}{SEP}{kk}" if path else kk, heads)
        elif isinstance(v, list) and v:
            named = next((k for r, k in NAMED_LISTS if r.search(path.replace(SEP, "."))), None)
            for x in v:
                if named and isinstance(x, dict) and isinstance(x.get(named), str):
                    self.walk({k: y for k, y in x.items() if k != named}, f"{path}[{named}={x[named]}]")
                elif isinstance(x, list) and 0 < len(x) <= 40 and (len(x) == 2 or not all(isinstance(y, (int, float)) for y in x)) \
                        and len({jtype(y) for y in x} - {"null"}) + (len(x) <= 12) > 1 and any(not isinstance(y, dict) for y in x):
                    hs = (heads or {}).get(len(x))
                    for i, y in enumerate(x):
                        self.walk(y, f"{path}[][#{i}{' ' + hs[i] if hs and hs[i].strip() else ''}]")
                else:
                    self.walk(x, f"{path}[]", heads)
        elif isinstance(v, str) and v[:1] in "{[" and v[-1:] in "}]" and isinstance(parse(v), (dict, list)) and path:
            self.walk(parse(v), path)
        else:
            self.leaf(path or "$", v)

    def add(self, text):
        v = parse(text)
        if v is None:
            return False
        self.walk(v, "")
        self.rows += 1
        return True


def parse(text):
    """JSON, JSONP (`cb({...})`) or `var x = {...}`; None when the value is not a JSON container."""
    if isinstance(text, (dict, list)):
        return text
    t = (text or "").strip()
    m = None if t[:1] in "{[" else re.match(r"^(?:[\w.$]+\(|var\s+\w+\s*=)\s*(.*?)\)?;?$", t, re.S)
    try:
        v = json.loads(m.group(1) if m else t)
        if isinstance(v, str):  # some endpoints store a JSON string inside a JSON string
            v = json.loads(v)
        return v if isinstance(v, (dict, list)) else None
    except ValueError:
        return None


def connect(timeout=50, db=None):
    url = database_url().replace("postgresql+psycopg2://", "postgresql://", 1)
    if db:
        url = re.sub(r"/[^/?]+(\?|$)", rf"/{db}\1", url)
    c = psycopg2.connect(url, options=f"-c default_transaction_read_only=on -c statement_timeout={timeout * 1000}",
                         application_name="datamap-readonly")
    c.autocommit = True
    return c


def columns(cur, schemas):
    cur.execute("""SELECT c.table_schema, c.table_name, t.table_type, c.column_name,
                          CASE WHEN c.data_type='ARRAY' THEN c.udt_name ELSE c.data_type END
                   FROM information_schema.columns c JOIN information_schema.tables t USING (table_schema, table_name)
                   WHERE c.table_schema = ANY(%s) ORDER BY 1, 2, c.ordinal_position""", (schemas,))
    out = defaultdict(lambda: {"type": None, "columns": []})
    for s, t, tt, c, d in cur.fetchall():
        out[(s, t)]["type"] = tt
        out[(s, t)]["columns"].append((c, d))
    return out


def head(cur, s, t, cols, err):
    """Up to 400 recent-ish rows as text: column samples and the JSON test both come from these."""
    sel = ", ".join(f'left("{c}"::text, {200000 if d in ("json", "jsonb", "text", "character varying") else 200})' for c, d in cols)
    # Narrow first: wide JSON tables hit the timeout at 400 rows.
    for lim in (400, 40, 3):
        try:
            cur.execute(f'SELECT {sel} FROM "{s}"."{t}" LIMIT {lim}')
            return cur.fetchall()
        except psycopg2.Error as e:
            err.append(f"{s}.{t} limit {lim}: {str(e).splitlines()[0]}")
    return []


def flatten_column(job, symbols, db=None):
    s, t, c, shape, size_mb, is_view = job
    con = connect(db=db)
    cur = con.cursor()
    groups, bad, read, total, note = {}, 0, 0, None, ""
    fq = f'"{s}"."{t}"'
    shape_sql = f'"{shape}"::text' if shape else "''"
    try:
        if size_mb <= FULL_SCAN_MB and not is_view:
            sqls = [f'SELECT {shape_sql}, "{c}"::text FROM {fq} WHERE "{c}" IS NOT NULL']
            note = "full scan"
        elif shape:
            cur.execute(f"SELECT DISTINCT {shape_sql} FROM {fq}")
            vals = [r[0] for r in cur.fetchall() if r[0] is not None]
            per = max(60, SAMPLE_ROWS // max(1, len(vals)))
            note = f"up to {per} rows per {shape}"
            sqls = [cur.mogrify(f'SELECT {shape_sql}, "{c}"::text FROM {fq} WHERE ctid = ANY(ARRAY(SELECT ctid FROM {fq} '
                                f'WHERE "{shape}"::text = %s AND "{c}" IS NOT NULL ORDER BY md5(ctid::text) LIMIT {per}))',
                                (v,)).decode() for v in vals]
        else:
            cur.execute("""SELECT format('%%I.%%I', chunk_schema, chunk_name) FROM timescaledb_information.chunks
                           WHERE hypertable_schema=%s AND hypertable_name=%s ORDER BY range_start""", (s, t))
            chunks = [r[0] for r in cur.fetchall()]
            if chunks:
                pick = chunks if len(chunks) <= 40 else [chunks[int(i * (len(chunks) - 1) / 39)] for i in range(40)]
                per = SAMPLE_ROWS // len(pick) + 1
                note = f"{per} rows from each of {len(pick)} time chunks"
                sqls = [f'SELECT \'\', "{c}"::text FROM {k} WHERE "{c}" IS NOT NULL LIMIT {per}' for k in pick]
            elif is_view:
                note = f"first {SAMPLE_ROWS} rows"
                sqls = [f'SELECT \'\', "{c}"::text FROM {fq} WHERE "{c}" IS NOT NULL LIMIT {SAMPLE_ROWS}']
            else:
                cur.execute("SELECT greatest(reltuples, 1) FROM pg_class WHERE oid = %s::regclass", (fq,))
                pct = min(100, 100 * 2 * SAMPLE_ROWS / cur.fetchone()[0])
                note = f"~{2 * SAMPLE_ROWS} rows, random blocks"
                sqls = [f'SELECT \'\', "{c}"::text FROM {fq} TABLESAMPLE SYSTEM ({pct:.4f}) WHERE "{c}" IS NOT NULL LIMIT {3 * SAMPLE_ROWS}']
        for q in sqls:
            try:
                cur.execute(q)
            except psycopg2.Error as e:
                note += f"; one query failed: {str(e).splitlines()[0][:80]}"
                continue
            while True:
                rows = cur.fetchmany(200)
                if not rows:
                    break
                for g, v in rows:
                    read += 1
                    g = re.sub(r"\d{4}-\d{2}-\d{2}", "{DATE}", g or "")
                    p = groups.setdefault(g, Paths())
                    if not p.add(v):
                        bad += 1
    except psycopg2.Error as e:
        note += f"; failed: {str(e).splitlines()[0][:100]}"
    con.close()
    shapes = {}
    for g, p in groups.items():
        if p.rows:
            p.p = collapse(p.p, symbols, t, c, g or None)
            shapes[g] = {"rows": p.rows, "late_paths": sum(1 for e in p.p.values() if p.rows >= 20 and e["first_row"] >= p.rows / 2),
                         "paths": {k: {"types": sorted(e["types"]), "n": e["n"], "sample": e["sample"]} for k, e in p.p.items()}}
    if t == "mover_snapshots":  # one row format shared by up to 125 capture names: one entry, not 125 copies
        same = defaultdict(list)
        for g, x in shapes.items():
            same[tuple(sorted(x["paths"]))].append(g)
        merged = {}
        for gs in same.values():
            fam = sorted({re.sub(r"_\d{4}_.*", "_{HHMM}_*", g) for g in gs})
            label = ", ".join(fam[:4]) + (f" +{len(fam) - 4} more" if len(fam) > 4 else "")
            merged[label] = max((shapes[g] for g in gs), key=lambda x: sum(e["sample"] is not None for e in x["paths"].values()))
            merged[label]["rows"] = sum(shapes[g]["rows"] for g in gs)
        shapes = merged
    return {"schema": s, "table": t, "column": c, "shape_by": shape, "method": note, "rows_read": read,
            "not_json": bad, "scalar_shapes": sorted(g for g, p in groups.items() if not p.rows), "shapes": shapes}


def run(db, schemas, workers, only=()):
    con = connect(db=db)
    cur = con.cursor()
    cur.execute("SELECT current_database()")
    name = cur.fetchone()[0]
    print(f"[datamap] {name} schemas={schemas} read-only", file=sys.stderr)
    symbols = set()
    if name == "bharat_intel":
        cur.execute("SELECT symbol FROM nse_stocks")
        symbols = {r[0] for r in cur.fetchall() if r[0]}
    cols = columns(cur, schemas)
    err, tables, jobs = [], {}, []
    if only:
        cols = {k: v for k, v in cols.items() if k[1] in only}
    cur.execute("SET statement_timeout = 15000")
    cur.execute("SELECT to_regnamespace('timescaledb_information') IS NOT NULL")
    ts = cur.fetchone()[0]
    for (s, t), info in cols.items():
        rows = head(cur, s, t, info["columns"], err)
        cur.execute("SELECT c.reltuples::bigint, pg_total_relation_size(c.oid) FROM pg_class c WHERE c.oid = format('%%I.%%I', %s::text, %s::text)::regclass", (s, t))
        est, size = cur.fetchone()
        if ts and info["type"] == "BASE TABLE":
            cur.execute("SELECT 1 FROM timescaledb_information.hypertables WHERE hypertable_schema=%s AND hypertable_name=%s", (s, t))
            if cur.fetchone():
                cur.execute("SELECT approximate_row_count(format('%%I.%%I', %s::text, %s::text)::regclass), hypertable_size(format('%%I.%%I', %s::text, %s::text)::regclass)", (s, t, s, t))
                est, size = cur.fetchone()
        ci = {}
        for i, (c, d) in enumerate(info["columns"]):
            vals = [r[i] for r in rows if r[i] not in (None, "")]
            empty = ""
            if not vals and rows:
                # Nothing in the first rows says nothing about the rest: look for one value anywhere.
                try:
                    cur.execute(f"""SELECT left("{c}"::text, 200000) FROM "{s}"."{t}" WHERE "{c}" IS NOT NULL LIMIT 1""")
                    vals = [r[0] for r in cur.fetchall() if r[0] != ""]
                    empty = "" if vals else "all NULL or empty"
                except psycopg2.Error:
                    empty = "no value found in 15 s"
            elif not rows:
                empty = "table empty"
            text = d in ("text", "character varying")
            is_json = d in ("json", "jsonb") or (text and any(v[:1] in "{[" or "json" in c.lower() for v in vals)
                                                 and any(parse(v) is not None for v in vals))
            secret_row = t == "app_settings" and c == "value"
            ci[c] = {"type": d, "json": is_json, "empty": empty,
                     "sample": "[withheld: personal]" if t in PERSONAL else "[per key]" if secret_row
                     else (redact(c, vals[len(vals) // 2]) if vals else None)}
            if is_json:
                jobs.append((s, t, c, SHAPE.get((t, c)), (size or 0) / 1e6, info["type"] == "VIEW"))
        tables[f"{s}.{t}"] = {"type": info["type"], "est_rows": est, "bytes": size, "head_rows": len(rows), "columns": ci}
    con.close()
    jobs = [j for j in jobs if not only or j[1] in only]
    print(f"[datamap] {len(tables)} tables, {sum(len(v['columns']) for v in tables.values())} columns, {len(jobs)} JSON columns", file=sys.stderr)
    with ThreadPoolExecutor(workers) as ex:
        js = list(ex.map(lambda j: flatten_column(j, symbols, db), jobs))
    return {"database": name, "tables": tables, "json": js, "errors": err}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only", default="", help="comma-separated tables: refresh these inside an existing --out file")
    a = ap.parse_args()
    t0 = time.time()
    only = tuple(x for x in a.only.split(",") if x)
    res = [run(None, ["public", "semantic"], a.workers, only), run("bharat_alpha", ["alpha"], a.workers, only)]
    if only:
        with open(a.out, encoding="utf-8") as f:
            old = json.load(f)["databases"]
        for o, n in zip(old, res):
            o["tables"].update(n["tables"])
            o["json"] = [j for j in o["json"] if j["table"] not in only] + n["json"]
        res = old
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump({"captured_at": time.strftime("%Y-%m-%d %H:%M IST"), "databases": res}, f, ensure_ascii=False)
    for r in res:
        n = sum(len(x["paths"]) for j in r["json"] for x in j["shapes"].values())
        print(f"[datamap] {r['database']}: {n} shape-level paths, errors: {r['errors'][:5]}", file=sys.stderr)
    print(f"[datamap] {time.time() - t0:.0f}s", file=sys.stderr)


if __name__ == "__main__":
    main()
