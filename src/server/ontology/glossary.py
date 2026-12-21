"""Plain-language trading glossary: what a term means, what this platform uses it for, and what testing showed.

The data is `src/shared/glossary.json`, which the app shows as hover text, so backend and pages cannot disagree.
The signal catalog (`signals.py`) stays the authority for formulas; `signals` on a term points into it.

    python -m ontology term PCR                    # by name, or any label containing it
    python -m ontology term unified_ranker.py      # every concept that module serves
"""
import json
import os
import re
from functools import lru_cache
from typing import Dict, List

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
PATH = os.path.join(ROOT, "src", "shared", "glossary.json")


@lru_cache(maxsize=1)
def load() -> Dict:
    with open(PATH, encoding="utf-8") as fh:
        return json.load(fh)


def find(query: str) -> List[Dict]:
    """Terms for a module file name, else the exact id, else the first term whose pattern matches the text."""
    q = query.strip().replace("\\", "/")
    terms = load()["terms"]
    if q.endswith((".py", ".ts")):
        return [t for t in terms if any(m == q or m.endswith("/" + q) for m in t["modules"])]
    exact = [t for t in terms if t["id"] == q.lower()]
    return exact or [t for t in terms if re.search(rf"(?<!\w)(?:{t['match']})(?!\w)", q, re.I)][:1]


def validate() -> List[str]:
    from .signals import SIGNALS
    known, doc, issues = {s.name for s in SIGNALS}, load(), []
    ids = [t["id"] for t in doc["terms"]]
    if len(ids) != len(set(ids)):
        issues.append("duplicate term id")
    for t in doc["terms"]:
        for f in ("label", "match", "meaning", "role", "evidence"):
            if not t[f].strip():
                issues.append(f"{t['id']}: empty {f}")
        if t["status"] not in doc["status_labels"]:
            issues.append(f"{t['id']}: unknown status {t['status']!r}")
        if not t["modules"]:
            issues.append(f"{t['id']}: no module")
        issues += [f"{t['id']}: missing module {m}" for m in t["modules"] if not os.path.isfile(os.path.join(ROOT, m))]
        issues += [f"{t['id']}: unknown signal {s}" for s in t["signals"] if s not in known]
        if [x["id"] for x in find(t["label"])] != [t["id"]]:
            issues.append(f"{t['id']}: its own label resolves to {[x['id'] for x in find(t['label'])]}")
    return issues


def describe(t: Dict) -> str:
    out = [t["label"], f"  Means:    {t['meaning']}", f"  Used for: {t['role']}",
           f"  Status:   {load()['status_labels'][t['status']]}. {t['evidence']}", f"  Code:     {', '.join(t['modules'])}"]
    if t["signals"]:
        out.append(f"  Formulas: python -m ontology signals show {t['signals'][0]}" + (f" (also {', '.join(t['signals'][1:])})" if t["signals"][1:] else ""))
    return "\n".join(out)
