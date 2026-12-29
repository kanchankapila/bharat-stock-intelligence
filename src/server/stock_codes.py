"""Stock rows with their vendor codes, for fetchers that need a provider's own id.

scripts/stocklist.json is filled by hand, so a new listing has no row in it. The weekly nse-sync saves
the codes it finds to nse_stocks (scripts/fill_vendor_codes.py). This returns the file's rows with empty
codes filled from nse_stocks and the stocks the file lacks added. A code already in the file is kept.
"""
import json
import sys
from pathlib import Path

from db_compat import connect

STOCKLIST_PATH = Path(__file__).resolve().parents[2] / "scripts" / "stocklist.json"
FIELDS = ("name", "isin", "mcsymbol", "tlid", "tlname", "stockid", "companyid", "tickertape_sid", "fincode", "scripcode")


def _master_rows() -> list[dict]:
    conn = connect()
    try:
        return [dict(zip(("symbol",) + FIELDS, r)) for r in conn.execute(
            f"SELECT symbol, {', '.join(FIELDS)} FROM nse_stocks WHERE status = 'ACTIVE'").fetchall()]
    finally:
        conn.close()


def load_stock_rows(path=STOCKLIST_PATH) -> list[dict]:
    with open(path, encoding="utf-8-sig") as f:
        rows = json.load(f)
    try:
        master = _master_rows()
    except Exception as exc:
        print(f"[stock_codes] nse_stocks unreadable ({exc}); using the codes in {Path(path).name} only", file=sys.stderr)
        return rows
    by_symbol = {str(r["symbol"]).upper(): r for r in rows if r.get("symbol")}
    for m in master:
        codes = {k: v for k, v in m.items() if v not in (None, "")}
        row = by_symbol.get(m["symbol"].upper())
        if row is None:
            rows.append(codes)
        else:
            row.update({k: v for k, v in codes.items() if row.get(k) in (None, "")})
    return rows
