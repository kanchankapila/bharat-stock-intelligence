#!/usr/bin/env python3
"""Resolve missing MarketsMojo `stockid`s (AF-20261203-16), proven by ISIN.

Candidates: https://www.marketsmojo.com/common_services/searchScrips?section=stock&domain=mm&SearchPhrase=SYM
(needs only a User-Agent; no cookie). Its payload has Id (= stockid), Symbol and ScriptCode but no
ISIN, so each candidate's own stock page must carry exactly our ISIN. Serial, paced, stops at the
first refusal. Writes scripts/mojo_mappings.json, then fills stocklist.json/.ts/.js.

  python scripts/fetch_marketsmojo_stockid.py            # resolve + merge
  python scripts/fetch_marketsmojo_stockid.py --dry-run  # resolve only
"""
import json
import os
import re
import sys

import requests

sys.path.insert(0, os.path.dirname(__file__))
from fetch_et_companyid_mappings import (  # noqa: E402
    PageUnavailable, VendorBlocked, load_stocklist_rows, resolve_serial)
import merge_et_companyid as merge  # noqa: E402

SEARCH_URL = "https://www.marketsmojo.com/common_services/searchScrips"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                         "Chrome/124.0.0.0 Safari/537.36"}
OUTPUT_FILE = os.path.join(os.path.dirname(__file__), "mojo_mappings.json")
ISIN_RE = re.compile(r"\bIN[EF][A-Z0-9]{9}\b")


def _get(session, url, **params):
    try:
        r = session.get(url, headers=HEADERS, params=params or None, timeout=20)
    except requests.RequestException as e:
        raise PageUnavailable(type(e).__name__) from e
    if r.status_code in (403, 429):
        raise VendorBlocked(f"HTTP {r.status_code}")
    if r.status_code != 200:
        raise PageUnavailable(f"HTTP {r.status_code}")
    return r


def candidates(results):
    return [c for c in results if c.get("tag") == "Stock" and c.get("countrycode") == "IN" and c.get("Id")]


def page_isins(url, session):
    return set(ISIN_RE.findall(_get(session, url).text))


def pick_verified_sid(symbol, scripcode, isin, results, isins_of):
    """First candidate whose stock page lists exactly our ISIN. Order: same NSE symbol, same BSE
    code, the rest. A symbol or code match alone is never accepted."""
    if not isin:
        return None
    cs = candidates(results)
    by_sym = [c for c in cs if str(c.get("Symbol", "")).upper() == symbol]
    by_code = [c for c in cs if scripcode and str(c.get("ScriptCode")) == str(scripcode) and c not in by_sym]
    rest = [c for c in cs if c not in by_sym and c not in by_code]
    for c in by_sym + by_code + rest:
        try:
            if c.get("url") and isins_of(c["url"]) == {isin}:
                return str(c["Id"])
        except PageUnavailable:
            continue
    return None


def resolve_one(row, session):
    sym = row["symbol"].strip().upper()
    try:
        r = _get(session, SEARCH_URL, section="stock", domain="mm", SearchPhrase=sym)
        results = r.json() if r.text.strip() else []
        sid = pick_verified_sid(sym, row.get("scripcode"), (row.get("isin") or "").strip(),
                                results if isinstance(results, list) else [],
                                lambda u: page_isins(u, session))
    except VendorBlocked as e:
        return {"status": "forbidden", "error": str(e)}
    except (PageUnavailable, ValueError) as e:
        return {"status": "error", "error": str(e)}
    return {"status": "success", "stockid": sid} if sid else {"status": "not_found"}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    rows = [r for r in load_stocklist_rows() if r.get("symbol") and not str(r.get("stockid") or "").strip()]
    existing = json.load(open(OUTPUT_FILE, encoding="utf-8")) if os.path.exists(OUTPUT_FILE) else []
    found = {e["symbol"]: e for e in existing}
    todo = [r for r in rows if r["symbol"].strip().upper() not in found]
    print(f"rows without stockid: {len(rows)}; to resolve: {len(todo)}")
    by_sym = {r["symbol"].strip().upper(): r for r in todo}
    tally = {}

    def record(sym, res):
        tally[res["status"]] = tally.get(res["status"], 0) + 1
        if res["status"] == "success":
            found[sym] = {"symbol": sym, "stockid": res["stockid"], "isin": by_sym[sym].get("isin")}
        if sum(tally.values()) % 25 == 0:
            save(found)
            print(f"{sum(tally.values())}/{len(todo)} {tally}", flush=True)

    try:
        blocked = resolve_serial(sorted(by_sym), lambda s: resolve_one(by_sym[s], session), record, pause=1.5)
    finally:
        save(found)
    print(f"done {tally}; mappings {len(found)}")
    if blocked:
        print(f"MarketsMojo refused at {blocked}; stopped. Re-run later.", file=sys.stderr)
    if "--dry-run" not in argv:
        merge.merge_field(OUTPUT_FILE, "stockid")
    return 3 if blocked else 0


def save(found):
    tmp = OUTPUT_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump([found[k] for k in sorted(found)], f, indent=2, ensure_ascii=False)
    os.replace(tmp, OUTPUT_FILE)


session = requests.Session()

if __name__ == "__main__":
    sys.exit(main())
