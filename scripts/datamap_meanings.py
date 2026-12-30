"""Look up the meaning of a key inside stored JSON (src/server/ontology/datamap/json_meanings.txt)."""
from __future__ import annotations

import re
from pathlib import Path

FILE = Path(__file__).resolve().parents[1] / "src/server/ontology/datamap/json_meanings.txt"

# Containers that say nothing about the value, so "data.date" is just "date".
WRAPPERS = {"data", "body", "list", "result", "results", "response", "items", "rows", "records"}


def norm(key: str) -> str:
    return re.sub(r"[^a-z0-9${}]", "", key.lower().replace("%", "pct"))


def parts(path: str) -> list[str]:
    """Split a JSON path on dots, but not on dots inside [..] or {..}."""
    return re.split(r"\.(?![ )]|[^{\[]*[}\]])", path)


def names(path: str) -> list[str]:
    """Key names to try, most specific first: whole path, last two parts, last part, header name of a cell."""
    seg = parts(path)
    bare = [re.sub(r"\[[^\]]*\]", "", s) for s in seg]
    bare = [b for b in bare if b] or [path]
    pair = [b for b in bare if b.lower() not in WRAPPERS][-2:] if bare[-1].lower() not in WRAPPERS else bare[-1:]
    out = [path, ".".join(bare), ".".join(pair), bare[-1]]
    cell = re.findall(r"\[#(\d+)(?: ([^\]]*))?\]", path)
    named = re.findall(r"\[name=([^\]]+)\]", path)
    if cell and cell[-1][1]:
        return [path, cell[-1][1]]  # a cell with a column heading is named by the heading, not by its container
    if cell:
        out.insert(0, f"{bare[-1]}#{cell[-1][0]}")
    if named:
        out[:0] = [f"{named[-1]}.{bare[-1]}", named[-1]] if bare[-1] != named[-1] else [named[-1]]
    return out


class Meanings:
    def __init__(self, file: Path = FILE):
        self.exact: dict[str, dict[str, tuple]] = {}
        self.regex: dict[str, list[tuple]] = {}
        self.used: set[tuple[str, str]] = set()
        scope = "common"
        for n, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip() or line.startswith("#"):
                continue
            if line.startswith("["):
                scopes = line.strip()[1:-1].split(" + ")
                continue
            keys, *rest = [c.strip() for c in re.split(r" \| ", line)]
            if len(rest) < 3:
                raise ValueError(f"{file.name}:{n}: needs key | meaning | unit | class")
            rec = (rest[0], rest[1], rest[2], rest[3] if len(rest) > 3 else "")
            for scope in scopes:
                if keys.startswith("/"):
                    self.regex.setdefault(scope, []).append((re.compile(keys.strip("/")), rec))
                else:
                    for k in keys.split(","):
                        self.exact.setdefault(scope, {}).setdefault(norm(k), rec)

    def find(self, scopes: list[str], path: str):
        """(meaning, unit, class, caveat) or None."""
        raw = names(path)
        cands = [norm(c) for c in raw]
        # Patterns see only the key itself, never "parent.key": a broad pattern would match the parent's words.
        single = [c for c in raw if len(parts(c)) == 1 or "#" in c or "name=" in path]
        for scope in scopes:
            ex = self.exact.get(scope, {})
            for c in cands:
                if c in ex:
                    return ex[c]
            for c in single:
                for pat, rec in self.regex.get(scope, []):
                    m = pat.fullmatch(c.lower() if re.search(r"_(?!\?)", pat.pattern) else norm(c))
                    if m:
                        return (m.expand(rec[0]) if "\\" in rec[0] else rec[0],) + rec[1:]
        for c in cands:
            if c.endswith("growth") and len(c) > 6 and c != path:
                base = self.find(scopes, c[:-6])
                if base:
                    return (f"Year-on-year growth of: {base[0]}", "%", "growth", "Meaningless when the base year is zero or negative")
        return None
