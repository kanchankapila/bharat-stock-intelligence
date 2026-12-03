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
from concurrent.futures import ThreadPoolExecutor, as_completed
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


def page_isin(companyid, session):
    """ISIN from ET's own company page for this companyid, or None. Raises VendorBlocked on a
    refusal so a block is never read as "no match"."""
    try:
        r = session.get(ET_PAGE_URL, headers=HEADERS, params={"companyid": companyid}, timeout=10)
    except requests.RequestException:
        return None
    if r.status_code in (403, 429):
        raise VendorBlocked(f"HTTP {r.status_code}")
    m = re.search(r'"isinCode"\s*:\s*"([A-Z0-9]{12})"', r.text) if r.status_code == 200 else None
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
        if cid and isin_of(cid) == isin:
            return cid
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
            except VendorBlocked as e:
                print(f"stopped at {r['symbol']}: ET refused ({e}); {sum(verdicts.values())} audited", file=sys.stderr)
                break
            v = "ok" if pi == r.get("isin") else ("no_page" if pi is None else "MISMATCH")
            verdicts[v] += 1
            w.writerow([r["symbol"], r["companyid"], r.get("isin"), pi, v])
            time.sleep(1.0)
    print(verdicts)


def main():
    if "--audit" in sys.argv:
        audit_existing(sys.argv[sys.argv.index("--audit") + 1])
        return
    # AF-20261203-16: resolve only rows with no companyid, and ignore earlier unverified
    # mappings for them (the old matcher accepted prefix/lone-result guesses).
    isin_by_sym = {r["symbol"].strip().upper(): (r.get("isin") or "").strip()
                   for r in load_stocklist_rows()
                   if r.get("symbol") and not str(r.get("companyid") or "").strip()}
    all_symbols = sorted(isin_by_sym)
    print(f"Symbols with no companyid: {len(all_symbols)}")

    mappings = {k: v for k, v in get_existing_mappings().items() if k not in isin_by_sym}
    symbols_to_fetch = all_symbols
    print(f"Symbols remaining to fetch: {len(symbols_to_fetch)}")

    if not symbols_to_fetch:
        print("All symbols have already been fetched!")
        return

    max_workers = 5
    print(f"Starting fetch with {max_workers} threads...")
    session = requests.Session()

    count = 0
    total = len(symbols_to_fetch)
    success_count = 0
    not_found_count = 0
    error_count = 0

    def worker_task(sym):
        time.sleep(0.2)
        return sym, fetch_et_data(sym, session, isin=isin_by_sym[sym])

    try:
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_sym = {executor.submit(worker_task, sym): sym for sym in symbols_to_fetch}

            for future in as_completed(future_to_sym):
                sym = future_to_sym[future]
                try:
                    symbol, result = future.result()
                    count += 1

                    if result["status"] == "success":
                        mappings[symbol] = {
                            "symbol": symbol,
                            "name": result["name"],
                            "companyid": result["companyid"],
                            "et_symbol": result["et_symbol"],
                            "et_seoname": result["et_seoname"],
                        }
                        success_count += 1
                        print(f"[{count}/{total}] {symbol} -> companyid: {result['companyid']}")
                    elif result["status"] == "not_found":
                        not_found_count += 1
                        print(f"[{count}/{total}] {symbol} -> NOT FOUND")
                    elif result["status"] == "forbidden":
                        error_count += 1
                        print(f"[{count}/{total}] {symbol} -> BLOCKED. Skipping -- will retry on next run.")
                    else:
                        error_count += 1
                        print(f"[{count}/{total}] {symbol} -> ERROR: {result.get('error')}")

                    if count % 20 == 0:
                        save_mappings(mappings)

                except KeyboardInterrupt:
                    print("\nFetch interrupted by user. Saving progress...")
                    save_mappings(mappings)
                    raise
                except Exception as exc:
                    print(f"{sym} generated an exception: {exc}")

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
