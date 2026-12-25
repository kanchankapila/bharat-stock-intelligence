"""
What the data dictionary says about the tables a piece of SQL actually uses.

`search` and `context_pack` answer a question somebody asks. This answers the one nobody asks:
"you are about to read these tables, here is what they hold and how they mislead". Used by
`scripts/sql.py`, `python -m ontology use`, the chatbot, the pre-edit hook (which reads the same
JSON files from Node) and the repo scan in tests/test_ontology_usage.py.
"""
import ast
import re
from typing import Iterable, Iterator, List, Tuple

from .dictionary import shipped

_TABLE = re.compile(r"\b(?:FROM|JOIN|INTO|UPDATE)\s+(?:ONLY\s+)?(?:public\.)?\"?([a-z_][a-z0-9_]*)", re.I)
_KEY_TIME = re.compile(r"date|_at\b|datetime|period|quarter|expiry|minute|\btime\b|year|month|cycle|\bday\b|run_id", re.I)
_OVERWRITTEN = re.compile(r"overwrit|current (?:row|state|snapshot|membership)|latest|no history|snapshot only", re.I)
_TEST = re.compile(r"(^|/)(tests?|__tests__)/|\.test\.|/test_")


def tables_in(sql: str) -> List[str]:
    """Documented tables the text reads or writes, in order of appearance."""
    docs = shipped()
    return list(dict.fromkeys(t for t in (m.lower() for m in _TABLE.findall(sql)) if t in docs))


def is_current_only(table: str) -> bool:
    """True when the table keeps no past: its key has no time part and rows are overwritten."""
    d = shipped()[table]
    if d["training_use"] == "labels" or d["category"] in ("operations", "config"):
        return False
    key = d["grain"].split(":")[0]
    text = " ".join([d["grain"], *d.get("caveats", [])])
    return not _KEY_TIME.search(key) and (table == "nse_stocks" or bool(_OVERWRITTEN.search(text)))


def look_ahead_tables(sql: str) -> List[str]:
    """Current-only tables joined in the same statement as graded past outcomes."""
    found = tables_in(sql)
    if not any(shipped()[t]["training_use"] == "labels" for t in found):
        return []
    return [t for t in found if is_current_only(t)]


def _table_note(table: str, words: set) -> str:
    d = shipped()[table]
    flags = []
    if is_current_only(table):
        flags.append("TODAY'S VALUES ONLY, never join to past dates")
    if d["training_use"] == "labels":
        flags.append("LABELS, never a model input")
    elif d["training_use"] == "forbidden":
        flags.append("not a model input")
    if d["status"] != "live":
        flags.append(f"status {d['status']}")
    lines = [f"{table}: {_clip(d['purpose'], 200)}" + (f" [{'; '.join(flags)}]" if flags else ""),
             f"  grain: {_clip(d['grain'], 160)}"]
    lines += [f"  caveat: {_clip(c, 240)}" for c in d.get("caveats", [])[:4]]
    used = [(n, c) for n, c in d["columns"].items() if n.lower() in words and n not in ("symbol", "date")]
    lines += [f"  columns: {n} [{c.get('unit') or '?'}] {_clip(c['meaning'], 120)}"
              + (f" CAVEAT: {_clip(c['caveat'], 160)}" if c.get("caveat") else "") for n, c in used[:12]]
    return "\n".join(lines)


def _clip(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 3].rstrip() + "..."


def notes(sql: str, max_chars: int = 4000) -> str:
    """Meaning, grain and traps of the documented tables (and named columns) in `sql`."""
    found = tables_in(sql)
    words = {w.lower() for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", sql)}
    parts = [f"LOOK-AHEAD: {t} holds today's values but is joined to past graded rows; use a dated "
             "history table as of the row's date." for t in look_ahead_tables(sql)]
    return _bounded(parts + [_table_note(t, words) for t in found], max_chars)


def table_notes(tables: Iterable[str], max_chars: int = 1400) -> str:
    """One line per table, for a reader that gets the rows but not the SQL (the chatbot). Table level
    only: its tools rename and rescale columns, so a stored unit could be wrong there."""
    docs = shipped()
    lines = []
    for t in (t for t in dict.fromkeys(tables) if t in docs):
        caveats = " / ".join(docs[t].get("caveats", []))
        lines.append(f"{t}: {_clip(docs[t]['purpose'], 90)}" + (f" Caveat: {caveats}" if caveats else ""))
    return _bounded(lines, max_chars)


def _bounded(parts: List[str], max_chars: int) -> str:
    """Shares the budget, so the first table cannot push the others out."""
    if not parts:
        return ""
    fits = max(1, min(len(parts), max_chars // 200))
    each = max_chars // fits - 1
    return "\n".join(_clip(p, each) for p in parts[:fits])


def is_production_source(path: str) -> bool:
    return path.endswith((".py", ".ts")) and not _TEST.search("/" + path)


def sql_strings(path: str, source: str) -> Iterator[Tuple[int, str]]:
    """(line, text) of every SELECT-bearing string literal: Python via AST, TypeScript backticks.
    An f-string is one statement; its placeholders read as `?`. SQL assembled from separate
    variables is seen piece by piece, so a join split across two literals is not caught."""
    if path.endswith(".py"):
        tree = ast.parse(source)
        inner = {id(v) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for v in n.values}
        for n in ast.walk(tree):
            if isinstance(n, ast.JoinedStr):
                text = "".join(v.value if isinstance(v, ast.Constant) else " ? " for v in n.values)
            elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in inner:
                text = n.value
            else:
                continue
            if re.search(r"\bSELECT\b", text, re.I):
                yield n.lineno, text
    else:
        for m in re.finditer(r"`[^`]*`", source):
            if re.search(r"\bSELECT\b", m.group(0), re.I):
                yield source.count("\n", 0, m.start()) + 1, m.group(0)
