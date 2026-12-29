#!/usr/bin/env python3
"""Find the ET, Tickertape and MarketsMojo codes that active stocks lack and save them to nse_stocks.

Weekly nse-sync step (AF-20261228-24): the repo's code lists are filled by hand, so a new listing had no
code until someone ran the lookups. A code is saved only when the vendor's own data carries our ISIN, the
column is still empty and no other active stock has the code. Fetchers read it through stock_codes.py.

  python scripts/fill_vendor_codes.py            # look up and save
  python scripts/fill_vendor_codes.py --dry-run  # look up only
"""
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import requests

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [_HERE, os.path.join(_HERE, "..", "src", "server")]
import enrich_stocklist_tickertape as tickertape  # noqa: E402
import fetch_et_companyid_mappings as et  # noqa: E402
import fetch_marketsmojo_stockid as mojo  # noqa: E402
from db_compat import connect  # noqa: E402

FIELDS = ("companyid", "tickertape_sid", "stockid")


class VendorFailed(Exception):
    """The vendor refused or could not be read, so its missing codes are unknown, not absent."""


def find_tickertape(rows, save):
    sids = {r["isin"]: r["sid"] for r in tickertape.fetch_tickertape_list() if r.get("isin") and r.get("sid")}
    if not sids:
        raise VendorFailed("empty stock list")
    for r in rows:
        if r["isin"] in sids:
            save(r, sids[r["isin"]])


def _one_by_one(rows, lookup, field, pause, save):
    by_symbol = {r["symbol"]: r for r in rows}
    statuses = []

    def on_result(symbol, result):
        statuses.append(result["status"])
        if result["status"] == "success":
            save(by_symbol[symbol], str(result[field]))

    blocked = et.resolve_serial(list(by_symbol), lambda s: lookup(by_symbol[s]), on_result, pause=pause)
    if blocked:
        raise VendorFailed(f"refused at {blocked}")
    if statuses and set(statuses) == {"error"}:
        raise VendorFailed(f"all {len(statuses)} lookups failed")


def find_et(rows, save):
    s = requests.Session()
    _one_by_one(rows, lambda r: et.fetch_et_data(r["symbol"], s, isin=r["isin"], max_retries=0), "companyid", 1.0, save)


def find_mojo(rows, save):
    s = requests.Session()
    _one_by_one(rows, lambda r: mojo.resolve_one(r, s), "stockid", 1.5, save)


FINDERS = {"companyid": find_et, "tickertape_sid": find_tickertape, "stockid": find_mojo}


def fill(con, finders=None, dry_run=False):
    """Returns (saved per field, {field: failure}). One vendor failing does not stop the others."""
    finders = finders or FINDERS
    active = [dict(zip(("symbol", "isin", "scripcode") + FIELDS, r)) for r in con.execute(
        f"SELECT symbol, isin, scripcode, {', '.join(FIELDS)} FROM nse_stocks WHERE status = 'ACTIVE'").fetchall()]
    con.commit()
    lock = threading.Lock()
    saved, failed = {f: 0 for f in finders}, {}

    def run(field):
        missing = [r for r in active if r["isin"] and not (r[field] or "").strip()]
        owner = {r[field].strip(): r["symbol"] for r in active if (r[field] or "").strip()}

        def save(row, code):
            with lock:
                if code in owner:
                    print(f"[{field}] {row['symbol']}: {code} already belongs to {owner[code]}; not saved")
                    return
                owner[code] = row["symbol"]
                if not dry_run:
                    con.execute(f"UPDATE nse_stocks SET {field} = ? WHERE symbol = ? AND isin = ? "
                                f"AND COALESCE(TRIM({field}), '') = ''", (code, row["symbol"], row["isin"]))
                    con.commit()
                saved[field] += 1
                print(f"[{field}] {row['symbol']} -> {code}", flush=True)

        try:
            if missing:
                finders[field](missing, save)
        except Exception as exc:
            failed[field] = f"{type(exc).__name__}: {exc}"
        print(f"[{field}] {'found' if dry_run else 'saved'} {saved[field]} of {len(missing)} missing", flush=True)

    with ThreadPoolExecutor(max_workers=len(finders)) as pool:
        list(pool.map(run, finders))
    return saved, failed


def main(argv):
    con = connect()
    try:
        _, failed = fill(con, dry_run="--dry-run" in argv)
    finally:
        con.close()
    for field, why in failed.items():
        print(f"[{field}] vendor lookup failed: {why}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
