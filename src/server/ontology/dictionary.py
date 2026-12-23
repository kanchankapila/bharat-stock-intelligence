"""
The data dictionary: every live table and every column, with its meaning.

Cards and bindings (``definitions/``) carry the semantic claims the platform reasons with. This
layer is broader and plainer: one JSON file per table under ``dictionary/`` that says what the
table is for, who writes it, whether it is or could be a scoring input, and for EVERY column what
it means, its unit and the market terminology behind it. Entries are written from evidence (the
writer's code, the stored values, the provider's own documentation), and an entry whose meaning
could not be established says ``UNKNOWN:`` with what was checked, rather than guessing.

``validate()`` needs no database. ``live_gaps()`` diffs the dictionary against
``information_schema`` so a new table or column without an entry is reported, not silently
undocumented.
"""
import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List

from . import vocab

DICT_DIR = Path(__file__).parent / "dictionary"

CATEGORIES = (
    "price", "intraday", "derivatives", "fundamentals", "ownership_flows", "screener",
    "vendor_score", "news_events", "model_output", "signal_grading", "macro_market",
    "reference_master", "operations", "research", "config",
)
STATUSES = ("live", "stale", "dormant", "retired")
SCORING_VERDICTS = ("already_used", "candidate", "context_only", "not_applicable")
TABLE_KEYS = ("table", "purpose", "grain", "category", "status", "producers", "source",
              "training_use", "scoring", "columns")
COLUMN_KEYS = ("meaning", "unit", "terminology", "reference", "caveat")


def load(directory: Path = DICT_DIR) -> Dict[str, Dict[str, Any]]:
    docs = {}
    for path in sorted(Path(directory).glob("*.json")):
        with open(path, encoding="utf-8") as fh:
            docs[path.stem] = json.load(fh)
    return docs


@lru_cache(maxsize=1)
def shipped() -> Dict[str, Dict[str, Any]]:
    """The shipped dictionary, read once per process (agents call describe/search per question)."""
    return load()


def table_text(d: Dict[str, Any], max_cols: int = 80) -> str:
    """A dictionary entry as a prompt-ready block. Purpose and caveats lead, because agent packs
    clip each hit to ~520 chars and a caveat below the provenance lines never reaches the model."""
    s = d.get("scoring") or {}
    lines = [f"TABLE {d['table']} (data dictionary) status: {d['status']}  training: {d['training_use']}",
             f"  {d['purpose']}"]
    lines += [f"  CAVEAT: {c}" for c in d.get("caveats", [])]
    lines += [f"  grain:    {d['grain']}",
              f"  scoring:  {s.get('verdict')} - {s.get('reason')}",
              f"  category: {d['category']}",
              f"  source:   {d['source']}"]
    if d.get("producers"):
        lines.append(f"  writers:  {', '.join(d['producers'])}")
    lines.append("  columns:")
    for name, c in list(d["columns"].items())[:max_cols]:
        lines.append("    " + column_line(name, c))
    return "\n".join(lines)


def column_line(name: str, c: Dict[str, Any]) -> str:
    line = f"{name} [{c.get('unit') or '?'}]: {c.get('meaning')}"
    if c.get("caveat"):
        line += f" CAVEAT: {c['caveat']}"
    if c.get("reference"):
        line += f" (ref: {c['reference']})"
    return line


def validate(docs: Dict[str, Dict[str, Any]]) -> List[str]:
    """Shape checks only; the live diff is `live_gaps`."""
    issues = []
    for stem, d in docs.items():
        missing = [k for k in TABLE_KEYS if k not in d]
        if missing:
            issues.append(f"{stem}: missing keys {missing}")
            continue
        if d["table"] != stem:
            issues.append(f"{stem}: file name and table {d['table']!r} differ")
        if d["category"] not in CATEGORIES:
            issues.append(f"{stem}: unknown category {d['category']!r}")
        if d["status"] not in STATUSES:
            issues.append(f"{stem}: unknown status {d['status']!r}")
        if d["training_use"] not in vocab.TRAINING_USE:
            issues.append(f"{stem}: unknown training_use {d['training_use']!r}")
        s = d["scoring"]
        if not isinstance(s, dict) or s.get("verdict") not in SCORING_VERDICTS or not s.get("reason"):
            issues.append(f"{stem}: scoring needs a verdict in {SCORING_VERDICTS} and a reason")
        if not str(d["purpose"]).strip():
            issues.append(f"{stem}: empty purpose")
        if not isinstance(d["columns"], dict) or not d["columns"]:
            issues.append(f"{stem}: no columns")
            continue
        for col, c in d["columns"].items():
            if not isinstance(c, dict) or any(k not in c for k in COLUMN_KEYS):
                issues.append(f"{stem}.{col}: needs keys {COLUMN_KEYS}")
            elif not str(c["meaning"] or "").strip():
                issues.append(f"{stem}.{col}: empty meaning")
    return issues


def live_gaps(docs: Dict[str, Dict[str, Any]], live: Dict[str, Any]) -> Dict[str, List[str]]:
    """`live` maps table -> iterable of column names (introspect.live_columns shape)."""
    tables = [t for t in sorted(live) if t not in docs]
    columns, stale = [], []
    for t, cols in sorted(live.items()):
        if t not in docs:
            continue
        documented = set(docs[t].get("columns", {}))
        columns += [f"{t}.{c}" for c in cols if c not in documented]
        stale += [f"{t}.{c}" for c in sorted(documented) if c not in set(cols)]
    stale_tables = [t for t in sorted(docs) if t not in live]
    unknown = [f"{t}.{c}" for t, d in sorted(docs.items())
               for c, v in d.get("columns", {}).items()
               if str((v or {}).get("meaning", "")).startswith("UNKNOWN")]
    return {"undocumented_tables": tables, "undocumented_columns": columns,
            "entries_without_live_column": stale, "entries_without_live_table": stale_tables,
            "unknown_meaning": unknown}
