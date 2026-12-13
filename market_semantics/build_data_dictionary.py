"""Regenerate market_semantics/data_dictionary.yaml (read-only against Postgres).

    backend-python/venv/Scripts/python.exe market_semantics/build_data_dictionary.py

Structure (type, nullable, primary key, hypertable, time column) comes from the live catalog.
Column meaning/unit/caveat come from src/server/ontology/dictionary/<table>.json, the repo's existing
data cards. Only the QUIRKS overlay below is hand-written; every entry was checked against live rows.
Tables outside CORE are documented by docs/ontology/ontology.md (every table is listed in table_index; full columns only for CORE).
"""
import json
import os
import sys

import yaml

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src", "server"))
import psycopg2  # noqa: E402
from db_compat import database_url  # noqa: E402

CORE = [
    # identity
    "market_instrument", "market_listing", "market_identifier", "market_issuer", "nse_stocks", "stock_master",
    # prices
    "stock_ohlcv", "intraday_ohlcv", "nse_universe_history", "macro_asset_prices",
    "corporate_actions", "ohlcv_adjustment_factors",
    # delivery
    "stock_delivery_data", "stock_delivery_volume",
    # derivatives
    "stock_futures_eod_history", "stock_futures_oi_history", "fno_rollover", "so_option_chain",
    "so_stock_oi_summary", "nt_index_pcr_ts", "index_max_pain", "nt_fno_expiry", "nse_fo_ban_list",
    "nse_participant_positions",
    # calendar / flows
    "market_holidays", "fii_dii_flow",
]
OUTPUT_HYPERTABLES = ["feature_store", "confluence_signals"]  # platform outputs: table-level only, never features

QUIRKS = {
    "stock_ohlcv": [
        "Prices are RUPEES (float), volume is SHARES. No series column: rows come from NSE bhavcopy, series is not retained.",
        "adjustment_basis is per ROW and is the WRITER's stamp: nse_bhavcopy_raw (inserted from NSE bhavcopy), split_only (split/bonus/demerger applied, or NULL by convention), split_dividend (vendor series, dividends included). Several coexist in one symbol's history: never compute returns across a mix.",
        "Before 2026-12-13 the split repair left rewritten bars labelled nse_bhavcopy_raw (904 rows, 27 symbols, relabelled and now stamped by the repair). A split_only bar with no later corporate action equals the raw close, so decide basis from close / nse_universe_history.close when it matters.",
        "Filter is_suspect = 0 (ghost bars on closed sessions are flagged, not deleted).",
        "Index and ETF proxies (NIFTY50, NIFTYBANK, NIFTYBEES ...) live in the same table as pseudo-symbols.",
        "date is a DATE with no timezone: it is the IST trading date. History starts 2021-01-01.",
        "Compressed hypertable: pg_stat_user_tables shows 0 rows; use approximate_row_count().",
    ],
    "intraday_ohlcv": [
        "Only interval = '15m'. No tick, order-book or 1-minute data exists in this database.",
        "datetime is TIMESTAMPTZ (stored UTC) and labels the bar START: 09:15 IST ... 15:15 IST, plus a 15:30 IST bar that is mostly zero-volume.",
        "vwap is the SESSION-cumulative VWAP at the bar, not the bar's own VWAP: do not average it across bars.",
        "Zero-volume bars carry the previous close in OHLC (flat) and must not be read as a trade.",
        "About one year of history. F&O stocks stopped continuous trading at 15:15 from 2026-08-03 (secondary source).",
    ],
    "nse_universe_history": [
        "Full NSE bhavcopy incl. every series (EQ, BE, BZ, SM, ST); filter series = 'EQ' for standard cash equity. 2021-01-01 onwards.",
        "Prices are RAW (unadjusted for splits/bonus). turnover_lacs is Rs lakh (1e5), not crore.",
        "prev_close lets a split/bonus ex_date be detected as close/prev_close mismatch.",
    ],
    "stock_delivery_data": [
        "delivery_pct is percent (0-100), not a fraction. T+1: the figure for session D is published after D's close and the row is stamped later (updated_at).",
        "delivery_qty and traded_qty are SHARES.",
    ],
    "stock_delivery_volume": ["Has a series column; filter series = 'EQ' before aggregating."],
    "corporate_actions": [
        "action_type: DIVIDEND, SPLIT, BONUS, OTHER, DIVIDEND_SPECIAL, plus a few non-price rows ('Quarterly Results'). Filter to price-affecting types before adjusting.",
        "ratio/amount are often NULL: a SPLIT with NULL ratio cannot be applied from this table alone; use ohlcv_adjustment_factors or TEJ/NSE.",
        "ex_date may be in the future (announced, not yet effective); ingested_at is TEXT.",
    ],
    "ohlcv_adjustment_factors": [
        "factor multiplies prices BEFORE ex_date (e.g. 0.2 for a 1:5 split). One factor per (symbol, ex_date).",
        "Not an authority for its own output: validate against NSE corporateActions / TEJ before trusting a repair.",
    ],
    "market_instrument": [
        "Canonical identity (instrument_id, ISIN). Bitemporal: valid_from/valid_to (business) and available_at/recorded_at (knowledge).",
        "isin may be provisional where identity_basis is symbol-only; check identity_basis and confidence.",
    ],
    "market_listing": ["One row per exchange/segment/symbol; only NSE equity is populated (no BSE listings, no F&O contracts)."],
    "market_identifier": [
        "Provider ids (moneycontrol, tickertape, trendlyne, bse scrip_code ...). Use mapping_status = 'verified' only; 'rejected' rows are proven collisions.",
        "Filter valid_to IS NULL for the current mapping.",
    ],
    "nse_stocks": [
        "Mapping master for NSE symbol -> ISIN, sector, lot_size, fno_eligible, index-membership flags, vendor ids.",
        "status ACTIVE / INACTIVE (suspended or inside the admission window) / DELISTED; instrument_type 'equity' | 'etf'.",
        "lot_size is only populated for fno_eligible = 1.",
    ],
    "stock_master": ["Older identity table (about 2,000 rows). Prefer nse_stocks or market_instrument for new work."],
    "stock_futures_eod_history": [
        "NSE EOD per futures contract: expiry DATE, expiry_rank (1 = near), instrument. open_interest and oi_change are in SHARES.",
    ],
    "stock_futures_oi_history": [
        "Vendor aggregate per (symbol, date, expiry). expiry is TEXT (YYYY-MM-DD). lot_size is carried per row; open_interest is SHARES.",
        "oi_buildup is a vendor label (Long Buildup, Short Covering ...), not derived here.",
    ],
    "so_option_chain": [
        "ce_oi / pe_oi are SHARES (NSE publishes LOTS; the fetcher converts). Compare with nse lot_size before mixing sources.",
        "expiry is TEXT. One row per (symbol, date, expiry, strike); strike is a rupee price.",
        "NiftyTrader fallback rows have zero greeks/IV intraday.",
    ],
    "so_stock_oi_summary": ["mwpl is MWPL utilisation in PERCENT (can exceed 100: SAIL 115.3 on 2026-12-11). Entry to ban is >95; exit only at <=80, so a name at 91% can still be banned. nse_fo_ban_list is the authority."],
    "nse_fo_ban_list": [
        "Official list of symbols in the F&O ban period. trade_date is the EFFECTIVE session (rows for 2026-12-14 were fetched 2026-12-11), i.e. the day the restriction applies, not the day it was computed.",
        "Absence of a row means NOT banned only if that trade_date was fetched; check the max(trade_date) before concluding.",
    ],
    "nt_fno_expiry": ["expiry is TEXT; lot_size is the contract lot. Present expiries run to 2027-09."],
    "nse_participant_positions": ["Contract counts by participant (Client, DII, FII, Pro); kind distinguishes OI from volume."],
    "market_holidays": ["Only NSE/BSE trading holidays already published (no 2027 list at 2026-12-13). Weekends are not stored."],
    "macro_asset_prices": ["Global macro and index series (not NSE equities); not compressed, yearly chunks."],
}


def lit(value: str) -> str:
    """SQL string literal for catalog names this script itself defines (no user input reaches it)."""
    return "'" + value.replace("'", "''") + "'"


def main() -> None:
    dsn = database_url().replace("postgresql+psycopg2://", "postgresql://", 1)
    conn = psycopg2.connect(dsn, options="-c default_transaction_read_only=on -c statement_timeout=60000")
    cur = conn.cursor()
    cur.execute("select hypertable_name, compression_enabled from timescaledb_information.hypertables")
    hyper = dict(cur.fetchall())
    cur.execute("select hypertable_name, column_name, time_interval from timescaledb_information.dimensions where dimension_number = 1")
    dims = {h: (c, str(i)) for h, c, i in cur.fetchall()}
    cur.execute(
        "select tc.table_name, kcu.column_name from information_schema.table_constraints tc "
        "join information_schema.key_column_usage kcu using (constraint_name, table_schema, table_name) "
        "where tc.constraint_type = 'PRIMARY KEY' and tc.table_schema = 'public'"
    )
    pks: dict = {}
    for t, c in cur.fetchall():
        pks.setdefault(t, []).append(c)

    cur.execute("select count(*) from information_schema.tables where table_schema = 'public' and table_type = 'BASE TABLE'")
    n_tables = cur.fetchone()[0]
    cur.execute("select count(*) from timescaledb_information.continuous_aggregates")
    n_caggs = cur.fetchone()[0]
    cur.execute("select extversion from pg_extension where extname = 'timescaledb'")
    ts_ver = cur.fetchone()[0]
    out = {
        "generated_by": "market_semantics/build_data_dictionary.py (live catalog + src/server/ontology/dictionary)",
        "database": f"bharat_intel (PostgreSQL + TimescaleDB {ts_ver}), schema public: {n_tables} base tables, {len(hyper)} hypertables, {n_caggs} continuous aggregates (computed at generation time)",
        "scope": "market data core; every other table: docs/ontology/ontology.md and `python -m ontology card <table>`",
        "global_conventions": {
            "price_unit": "INR rupees as float (never paise)",
            "quantity_unit": "shares unless a column says lots; option/futures OI stored in shares, NSE publishes lots",
            "timezone": "DATE columns are IST trading dates; TIMESTAMPTZ is an absolute instant (UTC); see timestamp_hygiene for the naive-TIMESTAMP and TEXT-typed time columns that need a cast",
            "canonical_key": "NSE symbol (text). ISIN is the cross-listing and rename-proof key; BSE scrip codes live in market_identifier",
            "price_basis": "raw bhavcopy vs split_only vs split_dividend, see stock_ohlcv.adjustment_basis",
        },
        "timestamp_hygiene": {},
        "tables": {},
    }
    cur.execute(
        "select table_name, column_name, data_type from information_schema.columns "
        f"where table_schema = 'public' and table_name in ({', '.join(lit(t) for t in CORE)}) and "
        "(data_type = 'timestamp without time zone' or (data_type = 'text' and column_name ~ '(_at|date|time|expiry)$')) "
        "order by 1, ordinal_position"
    )
    for t, c, dt in cur.fetchall():
        out["timestamp_hygiene"].setdefault(t, {})[c] = (
            "NAIVE timestamp: timezone unknown, treat as UTC unless the writer says otherwise" if dt != "text"
            else "TEXT: cast before comparing (ISO 8601 strings; verify the format per table)")
    for t in CORE + OUTPUT_HYPERTABLES:
        cur.execute(
            "select column_name, data_type, is_nullable from information_schema.columns "
            f"where table_schema = 'public' and table_name = {lit(t)} order by ordinal_position",
        )
        cols = cur.fetchall()
        if not cols:
            out["tables"][t] = {"error": "table missing from live catalog"}
            continue
        card_path = os.path.join(ROOT, "src", "server", "ontology", "dictionary", f"{t}.json")
        card = json.load(open(card_path, encoding="utf-8")) if os.path.exists(card_path) else {}
        entry = {
            "is_hypertable": t in hyper,
            "time_column": dims[t][0] if t in dims else None,
            "chunk_interval": dims[t][1] if t in dims else None,
            "compressed": bool(hyper.get(t)),
            "grain": card.get("grain"),
            "primary_key": pks.get(t),
            "business_meaning": card.get("purpose"),
            "quirks": QUIRKS.get(t, []) + (card.get("caveats") or []),
        }
        if t in OUTPUT_HYPERTABLES:
            entry["role"] = "platform OUTPUT: never a feature (leakage). Columns: python -m ontology card " + t
        else:
            entry["columns"] = {}
            for name, dtype, nullable in cols:
                c = (card.get("columns") or {}).get(name) or {}
                entry["columns"][name] = {
                    "data_type": dtype,
                    "nullable": nullable == "YES",
                    "unit": c.get("unit"),
                    "business_meaning": c.get("meaning"),
                    "quirk": c.get("caveat"),
                }
        out["tables"][t] = entry
    cur.execute("select relname, n_live_tup from pg_stat_user_tables where schemaname = 'public'")
    live = dict(cur.fetchall())
    cur.execute("select table_name from information_schema.tables where table_schema = 'public' and table_type = 'BASE TABLE' order by 1")
    index = {}
    for (t,) in cur.fetchall():
        card_path = os.path.join(ROOT, "src", "server", "ontology", "dictionary", f"{t}.json")
        purpose = None
        if os.path.exists(card_path):
            purpose = (json.load(open(card_path, encoding="utf-8")).get("purpose") or "")[:140] or None
        if t in hyper:
            cur.execute(f"select approximate_row_count({lit('public.' + t)}::regclass)")
            rows = cur.fetchone()[0]
        else:
            rows = live.get(t)
        index[t] = {"approx_rows": rows, "hypertable": t in hyper, "pk": pks.get(t), "purpose": purpose}
    out["table_index"] = {
        "note": "every base table; approx_rows from pg_stat n_live_tup (hypertables: approximate_row_count). purpose is null when no data card exists (src/server/ontology/dictionary).",
        "tables": index,
    }
    path = os.path.join(ROOT, "market_semantics", "data_dictionary.yaml")
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(out, f, sort_keys=False, allow_unicode=True, width=110)
    print("wrote", path, len(out["tables"]), "tables")


if __name__ == "__main__":
    main()
