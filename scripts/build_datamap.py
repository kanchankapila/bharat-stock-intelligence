"""Build the data map: one row for every stored column and every key inside stored JSON.

    backend-python/venv/Scripts/python.exe scripts/datamap_extract.py --out logs/datamap_cache.json   # about 3 minutes, read-only
    backend-python/venv/Scripts/python.exe scripts/build_datamap.py --cache logs/datamap_cache.json

Writes docs/data_dictionary.csv (12 columns, every field) and docs/datamap.md (guide, audit, table index). Meanings come from
src/server/ontology/dictionary/*.json and src/server/ontology/datamap/*.txt, never from a guess: a field nobody could
explain is written UNMAPPED_NEEDS_REVIEW. `--check` rebuilds nothing and only verifies the CSV against the extraction.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "src/server"
sys.path[:0] = [str(ROOT / "scripts"), str(SERVER)]
from datamap_meanings import Meanings, norm, parts  # noqa: E402
from ontology.usage import sql_strings  # noqa: E402

DATAMAP = SERVER / "ontology/datamap"
CSV_OUT, MD_OUT = ROOT / "docs/data_dictionary.csv", ROOT / "docs/datamap.md"
FIELDS = ["schema.table", "column_or_json_path", "data_type", "sample_value", "source_url", "source_provider", "refresh_cadence",
          "indian_market_meaning", "unit_and_scale", "analytical_purpose", "caveats_and_gotchas", "mapped_status"]
UNMAPPED = "UNMAPPED_NEEDS_REVIEW"
ACTIVE, UNUSED, DEPRECATED, ORPHANED = "Active (Used in Signals)", "Available (Unused)", "Deprecated", "Orphaned"
NOT_COLLECTED = "Not collected"  # a key some vendor offers and no table holds; its rows are named external.<vendor>

# What a field of each kind is good for. Kept general on purpose: whether it predicts returns is a tested question, not a label.
PURPOSE = {
    "id": "Key: join and identify the security, screen or record", "time": "Date alignment and freshness checks",
    "price": "Returns, entry and exit prices, charts", "vol": "Liquidity filter and volume confirmation",
    "val": "Valuation comparison", "fin": "Fundamental trend: income statement, balance sheet or cash flow",
    "growth": "Growth comparison between periods", "qual": "Quality and profitability filter", "own": "Ownership change over quarters",
    "opt": "Option positioning and volatility", "deriv": "F&O positioning: open interest, volatility, roll and ban state",
    "sent": "News and market mood, as context", "event": "Event calendar: avoid or date entries around results and corporate actions",
    "news": "News context and event tagging", "tech": "Trend, momentum and support or resistance", "macro": "Market backdrop and regime",
    "stat": "Grading and research: judge a rule, never feed it back as an input", "model": "Output of a model or score", "cfg": "Settings of a rule or model",
    "class": "Grouping by sector, size or index", "ref": "Reference attribute", "breadth": "Market breadth: how many stocks take part in a move",
    "vendorview": "A vendor's own opinion or score; compare, do not trust", "est": "Analyst expectations and revisions", "screener": "Screen membership",
    "fund": "Mutual fund activity", "deals": "Large-deal and insider activity", "deliv": "Delivery share: how much of the volume was held, not day-traded",
    "flow": "Institutional flows", "season": "Seasonal pattern, research only", "micro": "Order-flow and auction detail for execution",
    "ipo": "New listings", "guid": "Company guidance", "rotation": "Sector rotation", "risk": "Risk sizing and surveillance limits",
    "meta": "Bookkeeping of the record; not a market input", "env": "Technical detail of the request or server; not a market input",
    "ui": "Display text or link of the vendor page; not a market input",
}
CATEGORY_CLASS = {"price": "price", "intraday": "price", "derivatives": "deriv", "fundamentals": "fin", "ownership_flows": "own", "screener": "screener",
                  "vendor_score": "vendorview", "news_events": "news", "model_output": "model", "signal_grading": "stat", "macro_market": "macro",
                  "reference_master": "ref", "operations": "meta", "research": "stat", "config": "cfg"}
TABLE_CLASS = {"mc_price_forecast": "est", "mc_earnings_forecast": "est", "mc_quarterly_estimates": "est", "eps_surprise_history": "est"}
PROVIDERS = [("nseindia", "NSE India"), ("bseindia", "BSE India"), ("moneycontrol", "MoneyControl"), ("niftytrader", "NiftyTrader"),
             ("trendlyne", "Trendlyne"), ("yahoo", "Yahoo Finance"), ("yfinance", "Yahoo Finance"), ("finstack", "Yahoo Finance"), ("indiatimes", "Economic Times"), ("economictimes", "Economic Times"),
             ("investsights", "InvestSights"), ("equisense", "Equisense"), ("cmots", "CMOTS / EquityPandit"), ("equitypandit", "CMOTS / EquityPandit"),
             ("tickertape", "Tickertape"), ("marketsmojo", "MarketsMojo"), ("trading80", "Trading80"), ("tapetide", "TapeTide"), ("stockedge", "StockEdge"),
             ("upstox", "Upstox"), ("tejhq", "TejHQ"), ("ndtvprofit", "NDTV Profit"), ("heatcharting", "HeatCharting"), ("gdeltproject", "GDELT"),
             ("tradebrains", "Trade Brains"), ("news.google", "Google News"), ("livemint", "Mint"), ("cnbctv18", "CNBC-TV18"), ("investing.com", "Investing.com"),
             ("business-standard", "Business Standard"), ("stlouisfed", "FRED"), ("finology", "Finology Ticker"), ("bloomberg", "Bloomberg"), ("rbi.org", "RBI"),
             ("amfiindia", "AMFI"), ("sensibull", "Sensibull"), ("finnhub", "Finnhub")]
PG_TYPE = {"_text": "text[]", "_int4": "integer[]", "_float8": "double precision[]"}
BASE_URL = re.compile(r"^https?://[^/]+/?$")
# Writers that fill many columns of technical_signals at once; they do not tell where one column comes from.
BULK_WRITERS = {"densify_feature_matrix.py", "ml_ensemble.py", "ml_signal_scorer.py", "backfill_technical_features.py", "online_learner.py",
                "cs_ranker.py", "strategySignalsService.ts", "data_integrity_repair.py", "breakout_classifier.py", "movement_predictor.py", "pead_model.py"}
SIGNAL_TABLES = ("technical_signals feature_store unified_recommendations unified_signals confluence_signals quant_scores stock_scores stock_factor_breakdown "
                 "technical_composite_scores intraday_recommendations market_regimes intraday_regime_history early_hours_predictions calibration_shadow "
                 "signal_type_weights signal_source_weights market_breadth screener_reliability earnings_preview_snapshots").split()
ALPHA_SIGNAL_DIRS = ("features", "modeling", "session", "learning", "portfolio", "pipeline", "options.py")


def path_of(name: str) -> Path:
    return ROOT / name if name.startswith(("scripts/", "src/", "bharat_alpha/", "backend-python/", "market_semantics/")) else SERVER / name


@lru_cache(None)
def text_of(name: str) -> str:
    return path_of(name).read_text(encoding="utf-8-sig", errors="replace")


@lru_cache(None)
def urls_in(name: str) -> tuple:
    """URL literals of a source file, adjacent string parts joined, `${x}` written `{x}`."""
    t = text_of(name)
    if name.endswith(".py"):
        t = re.sub(r"(?<=[\w/?=&}.])[\"']\s*\n\s*f?[\"']", "", t)
    out = []
    for m in re.finditer(r"https?://[^\s\"'`<>|\\]+", t):
        u = re.sub(r"\$\{(?:encodeURIComponent\()?([\w.]+)\)?\}", r"{\1}", m.group(0)).rstrip(".,;)")
        if not BASE_URL.match(u) and not re.search(r"getcrumb|schemas\.openxml|github\.com", u) and u not in out:
            out.append(u)
    return tuple(out)


def cite(token: str) -> str:
    """Turn a lineage token into a URL, proving that it is in the file it names."""
    if "~" in token:
        f, sub = token.split("~", 1)
        hit = [u for u in urls_in(f) if sub in u]
        if not hit:
            raise SystemExit(f"lineage: no URL containing {sub!r} in {f}")
        return max(hit, key=lambda u: ("{" in u, len(u)))
    f, sep, rest = re.match(r"([^=!]+)([=!])(.*)", token).groups()
    probe = rest if sep == "!" else re.sub(r"\?.*", "", rest).rstrip("/").split("/")[-1]
    probe = "{" if probe.startswith("{") else probe.replace("public.", "")
    if sep == "!" and rest == "derived_from_previous_close":
        return f"DERIVED: {f} (factor implied by NSE's own previous close)"
    if probe not in text_of(f):
        raise SystemExit(f"lineage: {probe!r} is not in {f}")
    if sep == "=":
        return rest
    return {"yfinance": "yfinance library, quotes from query1/query2.finance.yahoo.com", "finstack": "finstack MCP server over yfinance (Yahoo Finance)",
            "heatcharting.com": "https://heatcharting.com (websocket stream, no fixed endpoint in code)",
            "nsearchives.nseindia.com": "XBRL file link of each filing on https://nsearchives.nseindia.com, read from nse_results_filings.xbrl_url",
            "public.fii_dii_flow": "DERIVED: public.fii_dii_flow"}[rest]


def sources(cell: str, table: str) -> str:
    if cell.startswith(("DERIVED", "SEE ", UNMAPPED, "PostgreSQL")):
        return cell
    toks = [t.strip() for t in cell.split(";;")]
    return " ; ".join(dict.fromkeys(f"{cite(t)} [{re.split('[~=!]', t)[0]}]" for t in toks))


def provider(src: str, own: str = "Internal (derived)") -> str:
    if src == UNMAPPED:
        return UNMAPPED
    if src.startswith("SEE "):
        return "Several vendors (one per row)"
    s = src.lower()
    found = [p for h, p in PROVIDERS if h in re.sub(r"\[[^\]]*\]", "", s)]
    if src.startswith("DERIVED") and "http" not in src:
        return own
    return " + ".join(dict.fromkeys(found)) or ("PostgreSQL" if src.startswith("PostgreSQL") else UNMAPPED)


# ---- schedules -------------------------------------------------------------------------------------------------------------
DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]


def cron_text(cron: str) -> tuple[str, str]:
    """(class, words) of a UTC cron, in India time."""
    mi, h, dom, _mon, dow = cron.split()
    if "/" in mi:
        return "Intraday/Live", f"every {mi.split('/')[1]} min" + (" in market hours" if h != "*" and dow == "1-5" else "")
    if not mi.isdigit() or not h.isdigit():
        return "Intraday/Live", "several times a session"
    m = int(h) * 60 + int(mi) + 330
    clock, late = f"{m // 60 % 24:02d}:{m % 60:02d} IST", m >= 1440
    if dom != "*":
        return "Quarterly", clock
    if dow == "*":
        return "EOD", f"daily {clock}"
    if dow == "1-5":
        return "EOD", f"{'Tue-Sat' if late else 'Mon-Fri'} {clock}"
    return "Weekly", f"{DAYS[(int(dow) + late) % 7]} {clock}"


def cells(line: str) -> list[str]:
    return [c.strip() for c in re.split(r"(?<=\s)\|(?=\s|$)", line)]


def sections(name: str) -> dict:
    out, cur = collections.OrderedDict(), None
    for n, line in enumerate((DATAMAP / name).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        if line.startswith("["):
            head, _, rest = line[1:].partition("]")
            cur = out.setdefault(head, {"head": cells(rest), "rows": []})
        else:
            cur["rows"].append(cells(line))
    return out


class Lineage:
    def __init__(self, dictionary: dict):
        s = sections("lineage.txt")
        self.tables = {r[0]: r[1:] for r in s["tables"]["rows"]}
        self.columns = {f"{r[0].split('.')[0]}.{c}": sources(r[1], r[0]) for r in s["columns"]["rows"] for c in r[0].split(".", 1)[1].split(",")}
        self.used = [(*r[0].split(".", 1), r[1]) for r in s["used"]["rows"]]
        self.retired = {r[0]: f"{r[1]}, removed in commit {r[2]}" for r in s["retired_keys"]["rows"]}
        times = text_of("jobSchedules.ts")
        crons = dict(re.findall(r"^  '([\w-]+)': '([^']+)',", times.split("const MINUTE")[0], re.M))
        every = {k: int(n or 1) * (60 if u == "HOUR" else 1) for k, n, u in re.findall(r"^  '([\w-]+)': \{ every: (?:(\d+) \* )?(MINUTE|HOUR)", times, re.M)}
        reg = text_of("jobRegistry.ts")
        self.jobs = {}
        for m in re.finditer(r"jobName: '([^']+)'([^\n]*(?:\n(?!\s*\{ ?jobName)[^\n]*){0,3})", reg):
            c, e = re.search(r"cronPattern: CRON\['([^']+)'\]", m[2]), re.search(r"everyMs: EVERY\['([^']+)'\]", m[2])
            self.jobs[m[1]] = cron_text(crons[c[1]]) if c else ("Intraday/Live", f"every {every[e[1]]} min") if e else ("Event-driven", "on demand")
        for name, job in s["crons"]["rows"]:
            if job not in crons:
                raise SystemExit(f"lineage: {job!r} is not in jobSchedules.ts")
            self.jobs[name] = cron_text(crons[job])
        self.runs = collections.defaultdict(list)
        for f, js in s["jobs"]["rows"]:
            for j in js.split(", "):
                if j not in self.jobs:
                    raise SystemExit(f"lineage: job {j!r} of {f} is not in jobRegistry.ts or [crons]")
                self.runs[f].append(j)
        # catch-up walks a rotating group of stocks: the run is every 15 min, the data of one stock is not
        self.jobs["trendlyne-catchup"] = ("EOD", "a rotating group of stocks every 15 min")
        self.dict = dictionary
        for t in self.tables:
            if t not in dictionary:
                raise SystemExit(f"lineage: {t} is not a documented table")

    def writers(self, table: str) -> list[str]:
        """Writer files without repair scripts, relative to src/server."""
        out = []
        for p in self.dict[table]["producers"]:
            p = p.split(" (")[0].replace("src/server/", "", 1)
            if "/repair/" not in p and "data_integrity_repair" not in p and path_of(p).is_file():
                out.append(p)
        return out

    def source(self, table: str) -> str:
        d, own = self.dict[table], self.tables.get(table)
        said = re.sub(r"^derived:\s*", "", d["source"], flags=re.I).strip()
        if own and own[0] != "-":
            return sources(own[0], table)
        w = self.writers(table)
        if not own and not d["source"].lower().startswith("derived:") and w:
            found = [f"{u} [{f}]" for f in w if f.endswith((".py", ".ts")) for u in urls_in(f)
                     if not any(u != v and v.startswith(u) for v in urls_in(f))]
            if found:
                return " ; ".join(found[:6])
        if "user input" in said.lower() or "typed" in said.lower():
            return f"USER INPUT: {', '.join(w)}"
        who = ", ".join(w[:4]) + (f" and {len(w) - 4} more" if len(w) > 4 else "") if w else "database view, trigger or one-off load"
        said = re.sub(r"^(?:[\w./-]+\.(?:py|ts)(?:, | / | and )?)+(?: from |\.$|, )?", "", said).strip(" .")
        return f"DERIVED: {who}" + (f"; built from: {clip(said, 260)}" if said else "")

    def cadence(self, table: str) -> str:
        d, own = self.dict[table], self.tables.get(table)
        jobs = list(dict.fromkeys(j for f in self.writers(table) for j in self.runs.get(f.split("/")[-1], [])))
        if own and len(own) > 1 and own[1].startswith("!"):
            return own[1][1:]
        if table == "orderflow_minute":
            return "Intraday/Live (HeatCharting stream while the server runs)"
        if d["status"] in ("dormant", "retired"):
            return f"Static (no longer refreshed: {d['status']})"
        if not jobs:
            return "Static (one-off load)" if not self.writers(table) else "Event-driven (written when its script or page action runs; not on a schedule of its own)"
        return self.when(jobs, own[1] if own and len(own) > 1 else None) + (" - currently stale" if d["status"] == "stale" else "")

    def when(self, jobs: list[str], kind: str | None = None) -> str:
        order = ["Intraday/Live", "EOD", "Weekly", "Quarterly", "Event-driven"]
        jobs = sorted(jobs, key=lambda j: order.index(self.jobs[j][0]))
        return f"{kind or self.jobs[jobs[0]][0]} ({'checked by ' if kind else ''}{'; '.join(f'{j} {self.jobs[j][1]}' for j in jobs[:3])})"


# ---- who reads a column -----------------------------------------------------------------------------------------------------
class Usage:
    """Columns that scoring, feature or model code reads in SQL. Static: a value handed over in memory or by SELECT * is found
    only when the same file also names the column in quotes."""

    def __init__(self, line: Lineage, tables: dict):
        self.cols = {t: set(c) for t, c in tables.items()}
        self.read, self.text = collections.defaultdict(set), {}
        files = {f for t in SIGNAL_TABLES for f in line.writers(t) if f.endswith((".py", ".ts"))}
        writes = re.compile(rf"\b(?:UPDATE|INTO)\s+\"?(?:{'|'.join(SIGNAL_TABLES)})\b", re.I)
        files |= {p.name for p in SERVER.glob("*.py") if p.name != "data_integrity_repair.py" and writes.search(text_of(p.name))}
        files |= {"planGuard.ts", "tradeFacts.ts"}  # they decide whether an entry is allowed
        for f in sorted(files):
            self.scan(f, "public")
        base = ROOT / "bharat_alpha/src/bharat_alpha"
        for p in sorted(base.rglob("*.py")):
            if p.relative_to(base).parts[0] in ALPHA_SIGNAL_DIRS:
                self.scan(p.relative_to(ROOT).as_posix(), "alpha")
        for row in re.findall(r"^\| `(\w+)` \| .*? \| (.*) \|$", (ROOT / "docs/technical-signals-lineage.md").read_text(encoding="utf-8"), re.M):
            for f in re.findall(r"`src/server/([^`]+)`", row[1]):
                if f in files:
                    self.read["public.technical_signals", row[0]].add(f)
        for t, cols, f in line.used:
            for c in cols.split(","):
                if t not in text_of(f) or c not in self.cols.get(f"public.{t}", (c,)):
                    raise SystemExit(f"lineage [used]: {t}.{c} or {f} does not fit")
                self.read[f"public.{t}", c].add(f)
        self.files = files

    def scan(self, f: str, schema: str):
        src = self.text[f] = text_of(f)
        quoted = set(re.findall(r"[\"'.](\w+)\b", src))
        for _, q in sql_strings(f, src):
            for s, t in re.findall(r"\b(?:FROM|JOIN)\s+(?:(\w+)\.)?\"?(\w+)", q, re.I):
                full = f"{s or schema}.{t.lower()}"
                if full in self.cols:
                    words = set(re.findall(r"\w+", q))
                    if re.search(r"SELECT\s+(?:\w+\.)?\*|,\s*\w+\.\*", q, re.I):
                        words |= quoted
                    for c in self.cols[full] & words:
                        self.read[full, c].add(f)

    def key_read(self, full: str, col: str, path: str, owner: str, cls: str) -> list[str]:
        if owner and cls not in ("model", "cfg"):
            return []  # a stored test result read back by its own report is not a signal input
        key = re.sub(r"\[[^\]]*\]", "", parts(path)[-1])
        if len(key) < 3 or not key.isidentifier():
            return []
        return [f for f in self.read.get((full, col), ()) if re.search(rf"[\"'.]{re.escape(key)}\b", self.text[f])
                and (not owner or re.search(rf"[\"']{re.escape(owner)}[\"']", self.text[f]))]


# ---- rows -------------------------------------------------------------------------------------------------------------------
def clip(s, n):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def vendor_family(table: str, shape: str, endpoint: dict) -> str | None:
    if table == "url_fetches":
        fam, tpl = endpoint.get(shape, ("", ""))
        return fam or next((n for h, n in (("marketsmojo", "MarketsMojo"), ("moneycontrol", "MoneyControl"), ("tickertape", "Tickertape"),
                                           ("indiatimes", "ETNow / Economic Times")) if h in tpl), "unknown vendor")
    if table == "extra_endpoint_responses":
        head = shape.split("_")[0]
        return {"mc": "MoneyControl", "tickertape": "Tickertape", "marketsmojo": "MarketsMojo", "investsights": "InvestSights", "tapetide": "TapeTide",
                "stockedge": "StockEdge", "trendlyne": "Trendlyne", "et": "ETNow / Economic Times"}.get(head, head)
    vendor = {"mover_snapshots", "trendlyne_technical_snapshots", "et_marketstats_screener_stocks", "cmots_quarterly_results", "mc_chart_patterns",
              "trendlyne_checklist", "investsights_announcement_intel", "stock_corporate_action_history", "nse_filing_financial_observations",
              "marketsmojo_technical_history"}
    return table if table in vendor or table.startswith("equisense") else None


class Overlaps:
    def __init__(self):
        self.groups = []
        for line in (DATAMAP / "overlaps.txt").read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#"):
                name, cols, keys, truth, why = cells(line)
                self.groups.append({"name": name, "re": re.compile(cols), "keys": {k for k in keys.split(",") if k}, "truth": truth, "why": why, "in": set(), "n": 0})

    def note(self, table: str, col: str, key: str | None = None) -> str:
        for g in self.groups:
            if (key is None and g["re"].fullmatch(f"{table}.{col}")) or (key is not None and norm(key) in g["keys"]):
                g["in"].add(table if key is None else f"{table} (JSON)")
                g["n"] += 1
                me = any(t.strip().split(" ")[0].rstrip(";,") .endswith(f"{table}.{col}") for t in re.split(r"[;,:] ", g["truth"])) and key is None
                return f"Source of truth for {g['name'].lower()}." if me else f"Duplicate of {g['name'].lower()}: prefer {g['truth']}."
        return ""


PROBE = "One stored answer from a one-off probe, not a history: fetch the URL again before relying on it."
CLASS_WORDS = [("risk", r"circuit"), ("deliv", r"deliv"), ("deriv", r"(^|_)(oi|iv|pcr|strike|gamma|delta|theta|vega|expiry|ce|pe|fut|futures|opt|basis|max_pain|lot|contracts|rollover|mwpl)(_|$)"),
               ("vol", r"volume|(^|_)vol(_|$)|turnover|qty|trades"), ("own", r"promoter|pledge|holding|(^|_)(mf|fii|dii|institution)"), ("est", r"target|estimate|analyst|consensus"),
               ("val", r"(^|_)(pe|pb|peg|ev|mcap|market_cap|yield|valuation)(_|$)|price_to|ev_"), ("growth", r"growth|yoy|qoq|cagr"),
               ("qual", r"roe|roce|roa|margin|return_on|debt|current_ratio|piotroski|altman|quality"), ("fin", r"eps|revenue|sales|profit|income|cash|ebit|expense|assets"),
               ("tech", r"rsi|macd|sma|ema|adx|atr|bb_|momentum|trend|breakout|pivot|support|resist"), ("news", r"news|sentiment|headline"), ("event", r"event|ex_date|earnings|result|dividend"),
               ("price", r"price|open|high|low|close|(^|_)ret(urn)?s?(_|$)|change_pct")]


def guess_class(col: str) -> str | None:
    return next((c for c, pat in CLASS_WORDS if re.search(pat, col.lower())), None)


@lru_cache(None)
def key_writers(key: str, files: tuple | None = None) -> tuple:
    """Modules that name an app_settings key: the table's documented writers first, then any server module that also names the table."""
    stem = re.escape(re.sub(r"\{[A-Z]+\}$", "", key))
    names = lambda fs: tuple(f for f in fs if re.search(rf"[\"'`]{stem}[\"'`:]", text_of(f)))[:3]
    rest = [p.relative_to(SERVER).as_posix() for g in ("*.py", "*.ts", "jobs/*.ts") for p in sorted(SERVER.glob(g)) if p.name != "dataQualityChecks.ts"]
    return names(files) or names(f for f in rest if "app_settings" in text_of(f)) or tuple(
        f for f in rest if key.startswith("factor_picks_") and "'factor_picks_'" in text_of(f))


def describe_unit(u):
    return clip(u, 90) if u else "none (label or free text)"


def build(cache: dict, endpoints: dict):
    docs = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (SERVER / "ontology/dictionary").glob("*.json")}
    line, meanings, over, extra = Lineage(docs), Meanings(), Overlaps(), sections("extra_columns.txt")
    tables = {t: v for d in cache["databases"] for t, v in d["tables"].items()}
    use = Usage(line, {t: v["columns"] for t, v in tables.items()})
    registry, templates = endpoints["registry"], endpoints["url_endpoints"]
    ts_writers = {m[0]: [w for w in re.findall(r"`(?:src/server/)?([^`]+)`", m[1]) if "/repair/" not in w and w not in BULK_WRITERS]
                  for m in re.findall(r"^\| `(\w+)` \| (.*?) \| .* \|$", (ROOT / "docs/technical-signals-lineage.md").read_text(encoding="utf-8"), re.M)}
    rows, info = [], collections.OrderedDict()

    def extra_for(full):
        schema, name = full.split(".", 1)
        hits = [v for k, v in extra.items() if full in [k.split(",")[0]] + [f"{k.split('.')[0]}.{x}" for x in k.split(".", 1)[1].split(",")]]
        wild = [v for k, v in extra.items() if k.endswith("*") and full.startswith(k[:-1])]
        return hits + wild

    for full in sorted(tables, key=lambda t: (t.split(".")[0] != "public", t)):
        schema, name = full.split(".", 1)
        v, d = tables[full], docs.get(name) if full.startswith("public.") else None
        if d:
            head = {"purpose": d["purpose"], "source": line.source(name), "cadence": line.cadence(name), "status": d["status"], "category": d["category"],
                    "caveat": (d["caveats"] or [""])[0], "cls": TABLE_CLASS.get(name) or CATEGORY_CLASS[d["category"]], "verdict": d["scoring"]["verdict"], "train": d["training_use"]}
        else:
            ex = extra_for(full)
            if not ex:
                raise SystemExit(f"{full}: no dictionary entry and no section in extra_columns.txt")
            h = next((e["head"] for e in ex if e["head"][0]), None)
            head = {"purpose": h[0], "source": sources(h[1], full), "cadence": h[2], "caveat": h[3] if len(h) > 3 else "", "status": "live",
                    "category": schema, "cls": "meta", "verdict": "", "train": ""}
        prov = "User input" if head["source"].startswith("USER INPUT") else provider(head["source"])
        info[full] = {**head, "provider": prov, "columns": len(v["columns"]), "paths": 0, "est_rows": v["est_rows"], "type": v["type"]}
        empty_table = all(c["empty"] == "table empty" for c in v["columns"].values()) and bool(v["columns"])

        def add(path, dtype, sample, src, prv, meaning, unit, cls, caveats, readers, dead, cadence=None):
            is_signal = d and name in SIGNAL_TABLES and cls not in ("meta", "env", "ui")
            if dead or empty_table:
                status = ORPHANED
            elif readers or is_signal:
                status = ACTIVE
            elif (head["status"] in ("dormant", "retired") and name != "url_fetches") or "removed in commit" in src:
                status = DEPRECATED
            else:
                status = UNUSED
            why = PURPOSE[cls or head["cls"]]
            if readers:
                why += ". Read by " + ", ".join(sorted(x.split("/")[-1] for x in readers)[:3]) + (f" and {len(readers) - 3} more" if len(readers) > 3 else "")
            elif is_signal:
                why += ". Part of a published signal or score table"
            if head["train"] in ("labels", "forbidden") and cls not in ("id", "time"):
                why += ". Barred from model training by the dictionary" + (" (outcome)" if head["train"] == "labels" else "")
            rows.append(dict(zip(FIELDS, [full, path, dtype, sample, src, prv, cadence or head["cadence"], meaning, describe_unit(unit), why,
                                          " ".join(x if x[-1] in ".…" else x + "." for x in caveats if x) or "None recorded", status])))

        for col, c in v["columns"].items():
            if d:
                e = d["columns"].get(col)
                if e is None:
                    raise SystemExit(f"{full}.{col}: not in the dictionary")
                m = (e["meaning"], e["unit"], None, e["caveat"])
                if e.get("terminology") and norm(e["terminology"]) not in norm(e["meaning"]):
                    m = (f"{m[0].rstrip('.')} ({e['terminology']})",) + m[1:]
                hit = meanings.find(["common"] if head["cls"] not in ("meta", "cfg") else ["internal"], col)
                cls = hit[2] if hit and hit[2] in PURPOSE else ("time" if "date" in str(e["unit"]) or "timestamp" in str(e["unit"]) else head["cls"])
                if name in ("technical_signals", "feature_store", "v_technical_signals_current"):
                    cls = cls if cls != "model" else guess_class(col) or "tech"
                elif head["cls"] in ("model", "stat") and cls not in ("id", "time", "price"):
                    cls = head["cls"]
                elif not hit:
                    cls = guess_class(col) or cls
                if re.match(r"UNKNOWN\b", e["meaning"]):
                    m = (f"{UNMAPPED}: {e['meaning']}",) + m[1:]
            else:
                rec = next((r for e in ex for r in e["rows"] if col in r[0].split(",")), None)
                m = (rec[1], rec[2], rec[3], rec[4] if len(rec) > 4 else "") if rec else (f"{UNMAPPED}: no meaning found; column of {full}", UNMAPPED, "meta", "")
                cls = m[2]
            if name in TABLE_CLASS and cls not in ("id", "time"):
                cls = TABLE_CLASS[name]
            src, prv = head["source"], prov
            jobs = list(dict.fromkeys(j for w in ts_writers.get(col, []) for j in line.runs.get(w.split("/")[-1], []))) if name in ("technical_signals", "v_technical_signals_current") else []
            if name == "technical_signals" and ts_writers.get(col):
                w = ts_writers[col][:4]
                urls = {f: urls_in(f) for f in w if path_of(f).is_file()}
                few = [f"{u} [{f}]" for f, us in urls.items() if len(us) <= 2 for u in us]
                src = "DERIVED: " + ", ".join(w) + ("; from " + " ; ".join(few[:3]) if few else "")
                prv = provider(" ".join(u for us in urls.values() for u in us)) if any(urls.values()) else prov
            if f"{name}.{col}" in line.columns and d:
                src = line.columns[f"{name}.{col}"]
                prv = provider(src)
            sample = f"({c['empty']})" if c["empty"] else str(c["sample"]) if c["sample"] is not None else "(no value seen)"
            if c["json"]:
                sample = "(JSON; every key has its own row)" if not c["empty"] else sample
            add(col, PG_TYPE.get(c["type"], c["type"]), clip(sample, 100), src, prv, clip(m[0], 420), m[1], cls,
                [clip(m[3], 320), over.note(name, col), "" if head["status"] == "live" else f"Table status: {head['status']}.",
                 clip(head["caveat"], 220) if not m[3] else ""], use.read.get((full, col)), c["empty"].startswith("all NULL"),
                line.when(jobs) if jobs else None)

        for j in (j for db in cache["databases"] for j in db["json"] if f"{j['schema']}.{j['table']}" == full):
            col = j["column"]
            for shape, x in j["shapes"].items():
                fam = vendor_family(name, shape, templates)
                scopes = [f"{name}.{col}:{shape}", f"{name}.{col}", name] + ([f"url:{shape}"] if name == "url_fetches" else []) + ([fam, "common"] if fam else ["internal"])
                src, prv = head["source"], prov
                if name == "url_fetches" and shape:
                    src = templates.get(shape, ("", ""))[1] or UNMAPPED
                    prv = provider(src)
                elif name == "extra_endpoint_responses":
                    src = (registry.get(shape) or UNMAPPED) + " [extra_endpoints_fetcher.py]"
                    prv = provider(src)
                elif name == "app_settings":
                    src = "DERIVED: " + (", ".join(key_writers(shape, tuple(line.writers(name)))) or line.retired.get(shape) or f"{UNMAPPED}: the key is stored but no module names it")
                label = f"{col}<{j['shape_by']}={shape}>" if shape else col
                for p, e in x["paths"].items():
                    info[full]["paths"] += 1
                    kind = "|".join(e["types"])
                    m = meanings.find(scopes, p)
                    if name == "technical_signal_observations" and col in ("values_json", "previous_values_json"):
                        top, rest = re.match(r"(\w*)(.*)", p, re.S).groups()
                        o, when = docs["technical_signals"]["columns"].get(top), " (value before the write)" if col.startswith("previous") else " (value written)"
                        if rest and o:
                            deep = meanings.find([f"technical_signals.{top}", "technical_signals", "internal"], rest.lstrip("[]."))
                            m = (deep[0] + when,) + deep[1:] if deep and rest.lstrip("[].") else (f"One entry of {top}: {o['meaning']}{when}", "see parent column", "tech", o["caveat"] or "")
                        elif o:
                            m = (o["meaning"] + when, o["unit"], "tech", o["caveat"] or "")
                    if m is None and re.fullmatch(r"\$|\[\]|\{[A-Z_]+\}|\[\]\[\]", p) and not fam:
                        cm = docs[name]["columns"][col] if d else {"meaning": next(r[1] for e2 in ex for r in e2["rows"] if col in r[0].split(",")), "unit": ""}
                        m = (f"{'Whole value' if p == '$' else 'One entry'} of {col}: {cm['meaning']}", "see parent column", head["cls"], "")
                    if m is None:
                        m = (f"{UNMAPPED}: found in {full}.{label}; no code, vendor text or sibling value explains it", UNMAPPED, "meta", "")
                    cls = m[2] if m[2] in PURPOSE else head["cls"]
                    key = re.sub(r"\[[^\]]*\]", "", parts(p)[-1])
                    notes = [clip(m[3], 260), over.note(name, col, key) if cls in ("price", "val", "fin", "qual", "own", "deliv", "deriv", "opt", "est", "flow", "class") else "",
                             PROBE if name == "url_fetches" else "" if head["status"] == "live" else f"Table status: {head['status']}."]
                    if x["rows"] < 5 and name != "url_fetches":
                        notes.append(f"Seen in {x['rows']} stored record{'s' if x['rows'] != 1 else ''} only.")
                    add(f"{label}.{p}" if not p.startswith("[") else label + p, kind, clip(e["sample"] if e["sample"] is not None else "(always null or empty)" if j["method"] == "full scan" else "(null or empty in the rows read)", 100), src, prv,
                        clip(m[0], 420), m[1], cls, notes, use.key_read(full, col, p, shape if name == "app_settings" else "", cls), False)
    return rows, info, over


VERDICTS = {"USE": "Worth collecting", "BACKUP": "Alternate for data we hold", "CONTEXT": "Page context only", "SKIP": "Not worth collecting"}
ACCESS = {"open": "answers without a login", "login": "answers only with a NiftyTrader login", "empty": "answered without data"}


def external() -> tuple[list[dict], list[dict]]:
    """(rows, endpoints) for payloads we do not store. The input holds addresses, keys and types, never a value: the repo is public."""
    ends = json.loads((DATAMAP / "external_endpoints.json").read_text(encoding="utf-8"))
    about = [cells(x) for x in (DATAMAP / "external_sources.txt").read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]
    own, main_ = Meanings(DATAMAP / "external_meanings.txt"), Meanings()
    local = [k for k in dict.fromkeys([*own.exact, *own.regex]) if k.startswith("ext:")]
    rows = []
    for e in ends:
        hit = next((a for a in about if a[0].lower() in e["address"].lower()), None)
        if not hit or hit[2] not in VERDICTS:
            raise SystemExit(f"{e['address']}: no line in external_sources.txt")
        e.update(gives=hit[1], verdict=hit[2], why=hit[3])
        scopes = [k for k in local if k[4:] in e["address"]] + [e["vendor"]]
        for path, types in e["paths"].items():
            m = own.find(scopes, path) or main_.find([e["vendor"], "common", "MarketsMojo + trading80", "marketservices", "mfapps"], path) or (
                f"{UNMAPPED}: found in the answer of {e['address']}; no vendor text or sibling value explains it", UNMAPPED, "meta", "")
            rows.append(dict(zip(FIELDS, [f"external.{e['vendor']}", f"<{e['method']} {e['address']}>.{path}", types, "(not stored)", e["address"], e["vendor"],
                                          "Not fetched", clip(m[0], 420), describe_unit(m[1]), PURPOSE.get(m[2], PURPOSE["meta"]),
                                          f"{VERDICTS[e['verdict']]}: {e['why']}. Address {ACCESS[e['access']]}." + (f" {m[3]}." if m[3] else ""), NOT_COLLECTED])))
    return rows, ends


def verify_external(rows: list[dict], ends: list[dict]) -> list[str]:
    want = collections.Counter(f"<{e['method']} {e['address']}>.{p}" for e in ends for p in e["paths"])
    have = collections.Counter(r[FIELDS[1]] for r in rows)
    return ([f"missing or repeated: {k}" for k in want | have if want[k] != 1 or have[k] != 1]
            + [f"empty {f}: {r[FIELDS[1]]}" for r in rows for f in FIELDS if not str(r[f]).strip()])


def request_params() -> tuple[dict, dict]:
    """({plain name: (kind, meaning)}, {address: its parameters}) of the captured vendor addresses."""
    known = {}
    for line in (DATAMAP / "request_params.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            names, kind, meaning = (x.strip() for x in line.split(" | ", 2))
            for name in names.split(","):
                if name in known:
                    raise SystemExit(f"request_params.txt: {name} twice")
                known[name] = (kind, meaning)
    return known, json.loads((DATAMAP / "request_examples.json").read_text(encoding="utf-8"))


def param_name(name: str, known: dict) -> str:
    plain = re.sub(r"[_\-\[\]]", "", name.removeprefix("body:").lower()) or "callback"
    return plain if plain in known else plain.split(".")[-1]


def verify_params(known: dict, ends: dict) -> list[str]:
    gone = {n: a for a, e in ends.items() for n in e["params"] if param_name(n, known) not in known}
    return [f"{a}: parameter {n} has no meaning in request_params.txt" for n, a in gone.items()]


def needs_review(r: dict) -> bool:
    return any(UNMAPPED in str(v) for v in r.values())


def verify(rows: list[dict], cache: dict) -> list[str]:
    """Every live column and every extracted key has exactly one complete row."""
    want = collections.Counter()
    for db in cache["databases"]:
        for t, v in db["tables"].items():
            want.update((t, c) for c in v["columns"])
        for j in db["json"]:
            for shape, x in j["shapes"].items():
                label = f"{j['column']}<{j['shape_by']}={shape}>" if shape else j["column"]
                want.update((f"{j['schema']}.{j['table']}", f"{label}.{p}" if not p.startswith("[") else label + p) for p in x["paths"])
    have = collections.Counter((r[FIELDS[0]], r[FIELDS[1]]) for r in rows)
    bad = [f"missing: {k}" for k in want if k not in have] + [f"not in the database: {k}" for k in have if k not in want]
    bad += [f"{n} rows for {k}" for k, n in have.items() if n > 1]
    bad += [f"empty {f}: {r[FIELDS[0]]}.{r[FIELDS[1]]}" for r in rows for f in FIELDS if not str(r[f]).strip()]
    bad += [f"unknown status {r[FIELDS[11]]!r}" for r in rows if r[FIELDS[11]] not in (ACTIVE, UNUSED, DEPRECATED, ORPHANED)]
    return bad


def load_endpoints() -> dict:
    from datamap_extract import connect
    cur = connect().cursor()
    cur.execute("SELECT id::text, provider, template FROM url_endpoints")
    ue = {r[0]: (r[1] or "", r[2] or "") for r in cur.fetchall()}
    cur.execute("SELECT endpoint_name, url_template FROM ai_endpoint_registry")
    return {"url_endpoints": ue, "registry": dict(cur.fetchall())}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", type=Path, default=ROOT / "logs/datamap_cache.json")
    ap.add_argument("--check", action="store_true", help="only compare docs/data_dictionary.csv with the extraction")
    a = ap.parse_args()
    cache = json.loads(a.cache.read_text(encoding="utf-8"))
    if a.check:
        with open(CSV_OUT, encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        ext = [r for r in rows if r[FIELDS[11]] == NOT_COLLECTED]
        rows = [r for r in rows if r[FIELDS[11]] != NOT_COLLECTED]
        bad = verify(rows, cache) + verify_external(ext, external()[1])
    else:
        rows, info, over = build(cache, load_endpoints())
        ext, ends = external()
        bad = verify(rows, cache) + verify_external(ext, ends)
        with open(CSV_OUT, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, FIELDS)
            w.writeheader()
            w.writerows(rows + ext)
        from datamap_page import page, params_page
        known, asks = request_params()
        bad += verify_params(known, asks)
        if not verify_params(known, asks):
            (ROOT / "docs/data-source-parameters.md").write_text(params_page(known, asks, lambda n: param_name(n, known)), encoding="utf-8", newline="\n")
        MD_OUT.write_text(page(rows, info, over, sections("unused_leads.txt"), cache, FIELDS, UNMAPPED, (ACTIVE, UNUSED, DEPRECATED, ORPHANED), ext, ends, VERDICTS), encoding="utf-8", newline="\n")
    print(f"{len(rows)} rows, {sum(map(needs_review, rows))} need review; {len(ext)} keys not collected, {sum(map(needs_review, ext))} need review; {len(bad)} problems")
    print("\n".join(bad[:40]))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
