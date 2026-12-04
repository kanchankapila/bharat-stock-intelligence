#!/usr/bin/env python3
"""Fetch ET (Economic Times) companyid mappings via the etsearch fuzzy-search
endpoint, mirroring fetch_finology_mappings.py.

Endpoint: https://etsearch.indiatimes.com/etspeeds/fuzzy-search?limit=6&ticker={symbol}
Returns companies[].assetId, which is the same `companyid` already used by
et_stats_client.py / stocklist.json.
"""
import os
import re
import json
import time
import sys

import requests

OUTPUT_FILE = os.path.join(os.path.dirname(__file__), "et_mappings.json")
STOCKLIST_FILE = os.path.join(os.path.dirname(__file__), "stocklist.json")

ET_SEARCH_URL = "https://etsearch.indiatimes.com/etspeeds/fuzzy-search"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
}

EQUITY_SUFFIXES = ["EQ", "BE", "BZ", "BL", "BT", "SM", "IL"]


def get_existing_mappings():
    """Load already fetched mappings to support resume functionality"""
    mappings = {}
    if os.path.exists(OUTPUT_FILE):
        try:
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                for entry in data:
                    sym = entry.get("symbol")
                    if sym:
                        mappings[sym.upper()] = entry
            print(f"Loaded {len(mappings)} existing mappings from {OUTPUT_FILE}")
        except Exception as e:
            print(f"Warning: Failed to read existing mappings: {e}")
    return mappings


ET_PAGE_URL = "https://json.bselivefeeds.indiatimes.com/ET_Community/companypagedata"


class VendorBlocked(Exception):
    """ET refused the request (403/429): not evidence about the companyid."""


class PageUnavailable(Exception):
    """The page could not be read (connection error, 5xx, 3xx): no evidence either way."""


def page_isin(companyid, session):
    """ISIN from ET's own company page for this companyid, or None when a readable page carries
    none. Raises VendorBlocked on 403/429 and PageUnavailable on any other unreadable answer,
    so neither is ever read as "no match"."""
    try:
        r = session.get(ET_PAGE_URL, headers=HEADERS, params={"companyid": companyid}, timeout=10)
    except requests.RequestException as e:
        raise PageUnavailable(type(e).__name__) from e
    if r.status_code in (403, 429):
        raise VendorBlocked(f"HTTP {r.status_code}")
    if r.status_code != 200:
        raise PageUnavailable(f"HTTP {r.status_code}")
    m = re.search(r'"isinCode"\s*:\s*"([A-Z0-9]{12})"', r.text)
    return m.group(1) if m else None


def pick_verified_companyid(symbol, isin, companies, isin_of):
    """First search candidate whose ET company page carries our ISIN (AF-20261203-16).
    Candidates in order: exact NSE series (symbol + EQ/BE/...), ticker prefix, the rest.
    A name or prefix match alone is never accepted."""
    if not isin:
        return None
    sym = lambda c: str(c.get("symbol", "")).upper()
    exact = [c for s in EQUITY_SUFFIXES for c in companies if sym(c) == symbol + s]
    prefix = [c for c in companies if sym(c).startswith(symbol) and c not in exact]
    rest = [c for c in companies if c not in exact and c not in prefix]
    for c in exact + prefix + rest:
        cid = str(c.get("assetId") or "")
        try:
            if cid and isin_of(cid) == isin:
                return cid
        except PageUnavailable:
            continue
    return None


def fetch_et_data(symbol, session, isin="", max_retries=3):
    """Query etsearch fuzzy-search for a single symbol; accept an assetId (companyid) only
    when ET's company page for it carries the symbol's ISIN."""
    for attempt in range(max_retries + 1):
        try:
            response = session.get(
                ET_SEARCH_URL, headers=HEADERS, params={"limit": 6, "ticker": symbol}, timeout=10
            )
            if response.status_code == 429 or response.status_code == 403:
                if attempt < max_retries:
                    time.sleep(10 * (attempt + 1))
                    continue
                return {"status": "forbidden", "error": f"HTTP {response.status_code}"}
            break
        except Exception as e:
            return {"status": "error", "error": str(e)}
    try:
        if response.status_code != 200:
            return {"status": "error", "error": f"HTTP {response.status_code}"}

        try:
            data = response.json()
        except Exception:
            return {"status": "error", "error": "Invalid JSON response"}

        companies = [c for c in data.get("companies", []) if c.get("companyType") == "equity"]
        if not companies:
            return {"status": "not_found"}

        cid = pick_verified_companyid(symbol, isin, companies, lambda c: page_isin(c, session))
        match = next((c for c in companies if str(c.get("assetId")) == cid), None)
        if match:
            return {
                "status": "success",
                "symbol": symbol,
                "name": match.get("assetName"),
                "companyid": match.get("assetId"),
                "et_symbol": match.get("symbol"),
                "et_seoname": match.get("assetSeoName"),
            }
        return {"status": "not_found"}
    except VendorBlocked as e:
        return {"status": "forbidden", "error": str(e)}
    except Exception as e:
        return {"status": "error", "error": str(e)}


def save_mappings(mappings):
    sorted_mappings = [mappings[sym] for sym in sorted(mappings.keys())]
    temp_file = OUTPUT_FILE + ".tmp"
    try:
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(sorted_mappings, f, indent=2, ensure_ascii=False)
        if os.path.exists(OUTPUT_FILE):
            os.remove(OUTPUT_FILE)
        os.rename(temp_file, OUTPUT_FILE)
    except Exception as e:
        print(f"Error saving mappings: {e}")


def resolve_serial(symbols, fetch, on_result, pause=1.0):
    """One symbol at a time, paced; returns the symbol ET refused at, or None. A block
    stops the run: continuing only keeps the vendor's block warm (2026-12-03 incident)."""
    for sym in symbols:
        result = fetch(sym)
        on_result(sym, result)
        if result.get("status") == "forbidden":
            return sym
        time.sleep(pause)
    return None


def load_stocklist_rows():
    with open(STOCKLIST_FILE, encoding="utf-8-sig") as f:
        return json.load(f)


def audit_existing(out_csv):
    """Read-only: compare every stored companyid's ET page ISIN with stocklist's ISIN.
    Serial and paced; stops at the first refusal so a block is never recorded as a verdict."""
    import csv
    from collections import Counter
    rows = [r for r in load_stocklist_rows() if str(r.get("companyid") or "").strip()]
    session = requests.Session()
    verdicts = Counter()
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["symbol", "companyid", "our_isin", "et_page_isin", "verdict"])
        for r in rows:
            try:
                pi = page_isin(str(r["companyid"]), session)
                v = "ok" if pi == r.get("isin") else ("no_isin_on_page" if pi is None else "MISMATCH")
            except VendorBlocked as e:
                print(f"stopped at {r['symbol']}: ET refused ({e}); {sum(verdicts.values())} audited", file=sys.stderr)
                print(verdicts)
                return False
            except PageUnavailable as e:
                pi, v = None, f"unavailable ({e})"
            verdicts[v.split(' ')[0]] += 1
            w.writerow([r["symbol"], r["companyid"], r.get("isin"), pi, v])
            time.sleep(1.0)
    print(verdicts)
    return True


def reusable_mappings(existing, rows):
    """Earlier mappings worth keeping: every symbol that already has a companyid in stocklist,
    plus unmerged results that carry the ISIN they were verified against (old unverified
    guesses carry none and are dropped)."""
    missing = {r["symbol"].strip().upper(): (r.get("isin") or "").strip()
               for r in rows if r.get("symbol") and not str(r.get("companyid") or "").strip()}
    return {k: v for k, v in existing.items()
            if k not in missing or (missing[k] and v.get("isin") == missing[k])}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--audit", metavar="CSV", help="read-only ISIN audit of stored companyids")
    args = ap.parse_args(argv)
    if args.audit:
        sys.exit(0 if audit_existing(args.audit) else 3)
    # AF-20261203-16: resolve only rows with no companyid; keep an earlier mapping for them only
    # when it carries the ISIN it was verified against (the old matcher guessed by prefix).
    rows = load_stocklist_rows()
    isin_by_sym = {r["symbol"].strip().upper(): (r.get("isin") or "").strip()
                   for r in rows if r.get("symbol") and not str(r.get("companyid") or "").strip()}
    mappings = reusable_mappings(get_existing_mappings(), rows)
    symbols_to_fetch = sorted(s for s in isin_by_sym if s not in mappings)
    print(f"Symbols with no companyid: {len(isin_by_sym)}")
    print(f"Symbols remaining to fetch: {len(symbols_to_fetch)}")

    if not symbols_to_fetch:
        print("All symbols have already been fetched!")
        return

    session = requests.Session()
    count = 0
    total = len(symbols_to_fetch)
    success_count = 0
    not_found_count = 0
    error_count = 0

    def record(symbol, result):
        nonlocal count, success_count, not_found_count, error_count
        count += 1
        if result["status"] == "success":
            mappings[symbol] = {
                "symbol": symbol,
                "name": result["name"],
                "companyid": result["companyid"],
                "et_symbol": result["et_symbol"],
                "et_seoname": result["et_seoname"],
                "isin": isin_by_sym[symbol],
            }
            success_count += 1
            print(f"[{count}/{total}] {symbol} -> companyid: {result['companyid']}")
        elif result["status"] == "not_found":
            not_found_count += 1
            print(f"[{count}/{total}] {symbol} -> NOT FOUND")
        else:
            error_count += 1
            print(f"[{count}/{total}] {symbol} -> {result['status'].upper()}: {result.get('error')}")
        if count % 20 == 0:
            save_mappings(mappings)

    try:
        blocked_at = resolve_serial(
            symbols_to_fetch, lambda s: fetch_et_data(s, session, isin=isin_by_sym[s]), record)
        if blocked_at:
            print(f"ET refused at {blocked_at}; stopped. Re-run later.", file=sys.stderr)
    finally:
        save_mappings(mappings)
        print("\n--- Summary ---")
        print(f"Total symbols processed: {count}")
        print(f"Successful mappings: {success_count}")
        print(f"Symbols not found: {not_found_count}")
        print(f"Errors: {error_count}")
        print(f"Total mappings in file: {len(mappings)}")
        print(f"Output saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
