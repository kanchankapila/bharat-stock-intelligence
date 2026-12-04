#!/usr/bin/env python3
"""Merge scripts/et_mappings.json (from fetch_et_companyid_mappings.py) into
stocklist.json / stocklist.ts / stocklist.js, filling in only missing
`companyid` values -- mirrors merge_finology.py.
"""
import os
import json

SCRIPTS_DIR = os.path.dirname(__file__)
STOCKLIST_JSON_PATH = os.path.join(SCRIPTS_DIR, "stocklist.json")
STOCKLIST_JS_PATH = os.path.join(SCRIPTS_DIR, "stocklist.js")
STOCKLIST_TS_PATH = os.path.join(os.path.dirname(SCRIPTS_DIR), "src", "data", "stocklist.ts")
ET_MAPPINGS_PATH = os.path.join(SCRIPTS_DIR, "et_mappings.json")


def merge_field(mappings_path, field):
    """Fill missing `field` values in stocklist.json/.ts/.js from a mappings file. An entry that
    carries the ISIN it was verified against is applied only to the row with that ISIN."""
    with open(mappings_path, "r", encoding="utf-8-sig") as f:
        entries = {e["symbol"].strip().upper(): e for e in json.load(f)
                   if e.get("symbol") and e.get(field)}

    with open(STOCKLIST_JSON_PATH, "r", encoding="utf-8-sig") as f:
        stock_list = json.load(f)

    updated_count = 0
    for entry in stock_list:
        sym = (entry.get("symbol") or "").strip().upper()
        found = entries.get(sym)
        if not found or entry.get(field):
            continue
        if found.get("isin") and found["isin"] != entry.get("isin"):
            print(f"skip {sym}: mapping ISIN {found['isin']} != stocklist ISIN {entry.get('isin')}")
            continue
        entry[field] = found[field]
        updated_count += 1

    print(f"Successfully filled {field} for {updated_count} stocks in stocklist.json")
    write_stocklist(stock_list)
    return updated_count


def main():
    if not os.path.exists(ET_MAPPINGS_PATH):
        print(f"Error: {ET_MAPPINGS_PATH} does not exist. Run fetch_et_companyid_mappings.py first.")
        return
    merge_field(ET_MAPPINGS_PATH, "companyid")


def write_stocklist(stock_list):

    with open(STOCKLIST_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(stock_list, f, indent=2, ensure_ascii=False)
    print(f"Wrote updated scripts/stocklist.json")

    ts_interface = """export interface StockMapping {
  name: string;
  mcsymbol: string;
  tlid: string;
  tlname: string;
  isin: string;
  symbol: string;
  stockid: string;
  companyid: string;
  tickertape_sid?: string;
  fincode?: number;
  scripcode?: number;
}
"""
    ts_array_str = json.dumps(stock_list, indent=2, ensure_ascii=False)
    ts_content = f"{ts_interface}\nconst stockData: StockMapping[] = {ts_array_str};\n\nexport default stockData;\n"

    with open(STOCKLIST_TS_PATH, "w", encoding="utf-8") as f:
        f.write(ts_content)
    print(f"Wrote updated {STOCKLIST_TS_PATH}")

    js_array_str = json.dumps(stock_list, indent=4, ensure_ascii=False)
    js_content = f'"use strict";\nObject.defineProperty(exports, "__esModule", {{ value: true }});\nvar stockData = {js_array_str};\nexports.default = stockData;\n'

    with open(STOCKLIST_JS_PATH, "w", encoding="utf-8") as f:
        f.write(js_content)
    print(f"Wrote updated scripts/stocklist.js")


if __name__ == "__main__":
    main()
