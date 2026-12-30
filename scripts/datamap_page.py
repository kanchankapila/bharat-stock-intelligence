"""Writes docs/datamap.md: scope, summary audit and table index of the data dictionary. Called by build_datamap.py."""
from __future__ import annotations

import collections

TESTED = [  # unused, and already tested without success: .claude/rules/measurement.md, "Already tested"
    ("nse_participant_positions", "FII and client futures positions: no edge"),
    ("et_cashflow_history", "cash flow against profit in the week after results: buying the best fifth fails; avoiding the worst fifth passed narrowly and has faded since 2024"),
    ("orderflow_minute", "its spread column was measured once, for the cost table; the rest belongs to a frozen test, do not read it early"),
    ("nse_short_selling", "reported short selling, alone and with news: no edge"),
    ("stock_futures_oi_history, stock_futures_eod_history", "open-interest change orders stocks correctly but loses after costs; futures carry earns less than it costs"),
    ("index_option_oi, nt_index_oi_eod, index_max_pain", "put-call ratio and option skew: no edge"),
    ("mf_stock_holdings, marketsmojo_shareholding_history", "holding changes: only about five usable quarters, so not testable yet"),
    ("mc_chart_patterns, equisense_patterns, marketsmojo_technical_history", "daily chart patterns and technical grades as a family: no edge after costs"),
    ("mc_analyst_ratings, trading80_call_alerts", "analyst consensus, target upside and broker calls: zero or negative"),
    ("sector_rrg_history", "sector strength as a portfolio: no edge; as a filter on single stocks it is untested"),
]


def table(head, rows):
    esc = lambda v: str(v).replace("|", "\\|").replace("\n", " ")
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(esc, r)) + " |" for r in rows])


def leads(sections, rows, unused, fields):
    status = {(r[fields[0]], r[fields[1]]): r[fields[11]] for r in rows}
    out = []
    for title, sec in sections.items():
        for f, use, limit in sec["rows"]:
            t, cols = f.split(".", 1)
            for c in cols.split(","):
                if status.get((f"public.{t}", c)) != unused:
                    raise SystemExit(f"unused_leads.txt: {t}.{c} is {status.get((f'public.{t}', c))}")
            out.append((title, f"`{t}`: " + ", ".join(f"`{c}`" for c in cols.split(",")), use, limit))
    return out


def not_collected(ext, ends, verdicts, unmapped):
    """The section on endpoints we do not store."""
    out = []
    for v, label in verdicts.items():
        hits = [e for e in ends if e["verdict"] == v]
        rows = [(e["vendor"], f"`{e['address'].split('//', 1)[1]}`" + ("" if e["access"] == "open" else f" ({e['access']})"), e["gives"], e["why"]) for e in hits]
        out.append(f"**{label}: {len(hits)} addresses**\n\n" + table(["Vendor", "Address", "Gives", "Why"], rows))
    review = sum(any(unmapped in str(x) for x in r.values()) for r in ext)
    return f"""{len(ends)} addresses with {len(ext):,} keys that vendors offer and no table holds, from the URL list of 2026-12-29. In the CSV their table name starts with `external.`
and their status is `Not collected`; {review} keys still need review. Keys were read from answers captured on 2026-11-18, so check the address again before building on it.
`login` marks NiftyTrader addresses that answer "Unauthorized" without an account. Which source can stand in for which: `docs/data-source-options.md`.

""" + "\n\n".join(out)


def page(rows, info, over, lead_sections, cache, fields, unmapped, statuses, ext, ends, verdicts):
    T, C, URL, PROV, MEAN, UNIT, CAV, ST = (fields[i] for i in (0, 1, 4, 5, 7, 8, 10, 11))
    is_path = lambda r: "." in r[C] or "[" in r[C] or "<" in r[C]
    columns = sum(i["columns"] for i in info.values())
    paths = len(rows) - columns
    review = [r for r in rows if any(unmapped in v for v in r.values())]
    n = lambda x: f"{x:,}"
    scope = collections.OrderedDict()
    for full, i in info.items():
        k = ("bharat_alpha" if full.startswith("alpha.") else "bharat_intel", full.split(".")[0])
        s = scope.setdefault(k, [0, 0, 0, 0])
        s[0 if i["type"] == "BASE TABLE" else 1] += 1
        s[2] += i["columns"]
        s[3] += i["paths"]
    probe = [r for r in rows if r[T] == "public.url_fetches" and is_path(r)]
    by = collections.Counter((r[ST], "probe" if r[T] == "public.url_fetches" and is_path(r) else "key" if is_path(r) else "col") for r in rows)
    where = collections.OrderedDict()
    for r in review:
        what = [f for f in (URL, PROV, MEAN, UNIT) if unmapped in r[f]]
        where.setdefault((r[T], tuple(what), r[CAV] if r[T] != "public.bulk_deals" else ""), []).append(r[C])
    note = {"public.bulk_deals": "No script in the repo writes this table. Its 8 rows do not match market prices, so they look like sample data. Use `block_deals`.",
            "endpoint_id=25>": "The vendor's answer does not state the unit of net sales.",
            "endpoint_id=251>": "The stored template is `https://h/p/?x`, which is not a real address: a test entry left in the catalog."}
    sampled, full = [], 0
    for d in cache["databases"]:
        for j in d["json"]:
            est = d["tables"][f"{j['schema']}.{j['table']}"]["est_rows"]
            if j["method"] == "full scan":
                full += 1
            else:
                sampled.append((f"`{j['table']}.{j['column']}`", j["method"], n(j["rows_read"]), n(est) if est >= 0 else "view"))
    empty = collections.OrderedDict()
    for r in rows:
        if not is_path(r) and r[ST] == statuses[3]:
            empty.setdefault(r[T], []).append(r[C])
    whole = [t for t, c in empty.items() if len(c) == info[t]["columns"]]
    st = lambda t: collections.Counter(r[ST] for r in by_table[t])
    by_table = collections.defaultdict(list)
    for r in rows:
        by_table[r[T]].append(r)

    def index(prefix):
        out = []
        for full, i in info.items():
            if full.startswith(prefix):
                s = st(full)
                state = f"{s[statuses[0]]} used, {s[statuses[1]]} unused" + (f", {s[statuses[2]]} deprecated" if s[statuses[2]] else "") + (f", {s[statuses[3]]} empty" if s[statuses[3]] else "")
                out.append((f"`{full.split('.', 1)[1]}`", i["purpose"][:170] + ("…" if len(i["purpose"]) > 170 else ""), i["provider"], i["cadence"].split(" (")[0].split(" - ")[0],
                            f"{i['columns']} / {n(i['paths'])}", state))
        return table(["Table", "Holds", "Provider", "Refresh", "Columns / JSON keys", "Fields"], out)

    return f"""# Data map

What the platform stores, where each field comes from, what it means and whether a signal uses it.
Captured {cache['captured_at'][:10]} from the live databases. This page is generated: change the sources listed under "How it is built", then rebuild.

**The full dictionary has one row per column and per JSON key: `docs/data_dictionary.csv`, {n(len(rows))} rows and 12 fields, plus {n(len(ext))} rows for keys we do not collect.** This page is the overview and the audit.
The CSV holds sample values from vendors, so it stays on this machine and is not committed. Build it with the commands below.

## Find a field

- Spreadsheet: open the CSV and filter `schema.table` or `column_or_json_path`.
- Shell: `grep -i "delivery" docs/data_dictionary.csv`
- AI agents: search the CSV by table or key and read only the matching rows; the file is about 10 MB. `python -m ontology use "<SQL>"` from `src/server` adds grain and join traps.

JSON keys are written as a path. `[]` is any list element, `{{SYMBOL}}`, `{{DATE}}` or `{{KEY}}` stands for keys that are data, and `<endpoint_id=25>` names the kind of
record when one column holds many shapes. Example: `raw.counterparties[].netQuantity`.

## Summary audit

{table(["Measure", "Count"], [
    ("Tables and views inspected", n(len(info))), ("Relational columns mapped", n(columns)), ("Distinct JSON key paths mapped", n(paths)),
    ("of which from the one-off endpoint probe (`url_fetches`)", n(len(probe))),
    (f"Rows marked `{unmapped}`", n(len(review))), ("Extracted columns or keys without a row", 0)])}

{table(["Database", "Schema", "Tables", "Views", "Columns", "JSON keys"], [(*k, *map(n, v)) for k, v in scope.items()])}

{table(["Status", "Columns", "JSON keys", "JSON keys, endpoint probe", "Meaning here"], [
    (s, n(by[s, "col"]), n(by[s, "key"]), n(by[s, "probe"]), m) for s, m in zip(statuses, (
        "Scoring, feature, model or entry-rule code reads it, or it is part of a published score table",
        "Stored and filled, but no signal code reads it; pages and research may",
        "The table or the module behind it is retired or dormant", "Always empty, or the table has no rows"))])}

`Active` means that code reads the field. It does not mean the field predicts returns: nothing here has a proven edge after costs.

**Not covered:** TimescaleDB's internal storage, the test databases, the empty `postgres` database and `automated_stock_db` (9 tables of a separate older project).
There is no `api_json_catalog` or `unique_urls_json_success.csv` on this machine. The nearest is `json_field_catalog` in the separate `urls-explorer` project, a SQLite file
that this platform does not read. Endpoint templates here come from `url_endpoints`, `ai_endpoint_registry` and the fetchers themselves.

## Needs review

{table(["Table", "Fields", "Unknown", "Where it was found"], [
    (f"`{t}`", ", ".join(f"`{c}`" for c in cs), ", ".join(w), next((v for k, v in note.items() if k in t or k in cs[0]), "")) for (t, w, _), cs in where.items()])}

## Unused fields that could help

These are ideas to test, not findings. Before testing one, read "Already tested" in `.claude/rules/measurement.md` and register the test first.
The first group does not need to predict returns to be useful.

{table(["Use", "Fields", "What it could do", "Limits"], leads(lead_sections, rows, statuses[1], fields))}

**Unused for a reason.** These have been tested without success or cannot be tested yet:

{table(["Tables", "Result"], [(", ".join(f"`{x}`" for x in t.split(", ")), r) for t, r in TESTED])}

## The same number from several sources

Vendors define these differently, so use the source of truth and do not mix.

{table(["Quantity", "Use", "Also found in", "Traps"], [(g["name"], g["truth"], f"{len(g['in'])} tables", g["why"]) for g in over.groups])}

## Offered by vendors, not collected

{not_collected(ext, ends, verdicts, unmapped)}

## Always empty

Tables with no rows: {", ".join(f"`{t}`" for t in whole)}.

{table(["Table", "Columns that are always empty"], [(f"`{t}`", ", ".join(f"`{c}`" for c in cs)) for t, cs in empty.items() if t not in whole])}

## Limits of this map

- **Status comes from reading the code**, not from running it. A value handed over in memory or picked by a name built at run time can be missed, so check the code before deleting anything marked unused.
- **{len(sampled)} JSON columns were sampled, {full} were read in full.** A key that appears only in rows that were not read is missing. The table below names each sampled column.
  The totals above are therefore complete for what was read, not a proof that no rarer key exists.
- **Meanings of vendor keys** come from the fetcher code, vendor labels and neighbouring values. Vendors do not publish definitions for most of them.
- **The endpoint probe is old.** `url_fetches` holds one answer per endpoint, mostly from 2026-08-03. Fetch the address again before relying on one.
- **Refresh times** are the scheduled times in IST. A job can fail; the freshness checks show what arrived.

{table(["Sampled JSON column", "How it was read", "Rows read", "Rows in the table (estimate)"], sampled)}

## How it is built

```bash
backend-python/venv/Scripts/python.exe scripts/datamap_extract.py --out logs/datamap_cache.json   # reads both databases, about 3 minutes
backend-python/venv/Scripts/python.exe scripts/build_datamap.py                                   # writes the CSV and this page
backend-python/venv/Scripts/python.exe scripts/build_datamap.py --check                           # is every column and key mapped exactly once?
```

Column meanings come from `src/server/ontology/dictionary/`. Everything else is in `src/server/ontology/datamap/`: `json_meanings.txt` (keys), `extra_columns.txt`
(views and `bharat_alpha`), `external_*` (endpoints we do not store), `lineage.txt` (source addresses and jobs), `overlaps.txt` (duplicates) and `unused_leads.txt`. The build stops if a table has no source, a cited
address is not in the file it cites, or a job does not exist.

## Tables in `bharat_intel`

{index("public.")}

## Views in the `semantic` schema

{index("semantic.")}

## Tables in `bharat_alpha`

{index("alpha.")}
"""


IDS = """| Vendor | Id | Reliance | Where we store it | Names in addresses |
|---|---|---|---|---|
| NSE (our own key) | symbol | RELIANCE | `nse_stocks.symbol` | symbol |
| MoneyControl | company code | RI | `nse_stocks.mcsymbol` | scId, sc_id, sc_did, scIdList, id |
| MoneyControl | index number | 9 = Nifty 50, 4 = Sensex, 23 = Bank Nifty, 7 = Nifty 500 | `index_provider_map` | indexId, indId, indexIds |
| Trendlyne | company number, and its name in the path | 1127 | `nse_stocks.tlid`, `tlname` | pk, in the path, stockIdList |
| MarketsMojo, Trading80 | company number | 605152 | `nse_stocks.stockid` | sid, stockID |
| Economic Times | company number | 13215 | `nse_stocks.companyid` | companyid, companyId |
| Tickertape | short code | RELI | `nse_stocks.tickertape_sid` | sid, sids |
| BSE | scrip code | 500325 | `nse_stocks.scripcode` | in the path |
| CMOTS | company number | 476 | `nse_stocks.cocode` | in the path |
| NiftyTrader | NSE symbol, or index name in lower case | reliance, nifty | none needed | symbol, symbolName, index_code |
| Upstox | NSE_EQ and the ISIN | NSE_EQ\\|INE002A01018 | `nse_stocks.isin` | in the path |"""


def params_page(meanings: dict, ends: dict, canon) -> str:
    """docs/data-source-parameters.md: what every request parameter selects, and what changing it did."""
    code = lambda x: "`" + str(x).replace("|", "\\|").replace("`", "'") + "`"  # noqa: E731
    used = collections.defaultdict(lambda: [0, collections.Counter(), [], collections.Counter()])
    for e in ends.values():
        for n, q in e["params"].items():
            u = used[canon(n)]
            u[0] += 1
            u[1][n.removeprefix("body:")] += 1
            u[2] += [x for x in q["examples"] if x not in u[2]]
            u[3][q.get("effect", "not tried")] += 1
    out = ["# Request parameters of the vendor addresses", "", "Generated by `scripts/build_datamap.py`; edit `src/server/ontology/datamap/request_params.txt`, not this page.", "",
           "Another value of a parameter gives another answer, so an address alone does not say what the data is. On 2026-12-29 one value at a time was changed "
           "on the addresses that take a plain request and the two answers were compared.", "",
           "How to read the effect: **no change** = drop it or ignore it. **empty or much shorter** = often a value from the wrong id scheme, not missing data. "
           "**refused** = the vendor accepts only its own list of values. **not tried** = known from the captured example only.", "", "## Which id each vendor wants", "", IDS, "",
           "An id must be proven by ISIN, never guessed from the name.", "", "## What each parameter means", "", "A question mark at the end means the meaning is inferred and unconfirmed.", "",
           "| Parameter | Selects | Meaning | Example values | Effect when changed (addresses) |", "|---|---|---|---|---|"]
    for k, (n, names, ex, eff) in sorted(used.items(), key=lambda x: (-x[1][0], x[0])):
        kind, meaning = meanings[k]
        out.append(f"| {', '.join(code(x) for x, _ in names.most_common(4))} | {kind} | {meaning.replace('|', chr(92) + '|')} | {', '.join(map(code, ex[:4])) or '-'} | {', '.join(f'{a} {b}' for a, b in eff.most_common())} |")
    out += ["", "## Every address", "", "**ours** = we already collect or read it live.", ""]
    by = collections.defaultdict(list)
    for a, e in ends.items():
        by[a.split("/")[0]].append((a, e))
    for host in sorted(by):
        out += [f"### {host}", "", "| Path | Parameters: example, effect of another value |", "|---|---|"]
        for a, e in sorted(by[host]):
            qs = [f"{n} = {', '.join(map(code, q['examples'])) or 'blank'}" + (f" ({q['tried']}: {q['effect']})" if "effect" in q else "") for n, q in sorted(e["params"].items())]
            qs += [f"part {n} of the path = {code(q['from'])} ({q['tried']}: {q['effect']})" for n, q in e.get("in_path", {}).items()]
            out.append(f"| {code('/' + a.partition('/')[2])}{' **ours**' if e['collected'] else ''} | {'; '.join(qs) or 'none'} |")
        out.append("")
    return "\n".join(out) + "\n"
