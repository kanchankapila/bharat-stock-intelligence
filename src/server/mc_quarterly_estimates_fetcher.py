#!/usr/bin/env python3
"""MoneyControl latest-quarter consensus vs actual (revenue, net profit) -> mc_quarterly_estimates.

Why this exists (AF-20261212-08): `mc_estimates_hits_misses.estimates` and `.surprise` are 100% NULL
because MoneyControl's `stock/estimates/hits-misses` sends "" for both (re-probed 2026-12-12, RELIANCE
and BEL). The sibling endpoint

    https://api.moneycontrol.com/mcapi/v1/quarterly-earning/estimates
        ?scId={mcsymbol}&type={revenue|net_profit}&ex=N&deviceType=W&financialType={C|S}

returns the consensus for the LATEST reported quarter, with the surprise already computed:
    {"success":1,"data":{"quarter":"Sep 2026","actual":"7,328","estimates":"6,696",
                         "surprise":"9.44%","type":"positive"}}

Facts verified live 2026-12-12 (BEL = BE03, RELIANCE = RI):
  * `type` accepts exactly eps | revenue | net_profit. `eps` is rounded to whole rupees upstream
    (BEL actual "2" vs estimate "2" -> 0.00%), so a surprise built on it is mostly quantisation noise.
    It is NOT fetched; revenue and net_profit keep real precision (crore).
  * There is no quarter parameter: each call returns only the newest quarter. History therefore builds
    one results season at a time, and `first_seen_at` is the only honest availability stamp (the row's
    own quarter says nothing about when the market could have seen the consensus).
  * `financialType=C` (consolidated) is asked first; `S` (standalone) only when C returns nothing, and the
    basis is stored so the two are never mixed.

Weekly is enough: a company reports once a quarter and the endpoint keeps showing that quarter until the
next one, so a weekly poll cannot miss a quarter. Rows are rewritten only when a value changed.

Run:
    python mc_quarterly_estimates_fetcher.py [--symbol RELIANCE]
"""
import argparse
import calendar
import math
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

from core_universe import core_only
from db_compat import connect, ConnWrapper
from fetch_utils import retry_get
from mc_symbol_map import build_mc_to_symbol

URL = "https://api.moneycontrol.com/mcapi/v1/quarterly-earning/estimates"
METRICS = ("revenue", "net_profit")
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}
# Same host, same per-stock crawl shape and ceiling as mc_corporate_actions_fetcher.py.
BATCH_SIZE = 15

COLS = ["symbol", "quarter", "metric", "basis", "period_end", "actual", "estimate", "surprise_pct", "label"]


def _log(m):
    print(f"[MCQuarterlyEstimates] {m}", flush=True)


def _num(v):
    """'1,425' -> 1425.0, '8.07%' -> 8.07, '' / None / NaN -> None (never 0)."""
    if v is None or v == "":
        return None
    try:
        f = float(str(v).replace(",", "").replace("%", "").strip())
    except ValueError:
        return None
    return f if math.isfinite(f) else None


def _period_end(quarter: str | None) -> str | None:
    """'Sep 2026' -> '2026-09-30'. Anything else -> None."""
    try:
        mon, year = str(quarter).split()
        m = list(calendar.month_abbr).index(mon[:3].title())
        y = int(year)
    except (ValueError, TypeError):
        return None
    if m == 0:
        return None
    return f"{y:04d}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"


def fetch_estimate(session: requests.Session, scid: str, metric: str, basis: str) -> dict | None:
    """One (stock, metric, basis) call. The ONLY fetch path -- tests call this. None = no data."""
    resp = retry_get(
        session, URL,
        params={"scId": scid, "type": metric, "ex": "N", "deviceType": "W", "financialType": basis},
        timeout=20,
    )
    if resp.status_code == 204:
        return None
    payload = resp.json()
    if not isinstance(payload, dict) or payload.get("success") != 1:
        return None
    data = payload.get("data")
    return data if isinstance(data, dict) and data.get("quarter") else None


def parse_estimate(symbol: str, metric: str, basis: str, data: dict | None) -> dict | None:
    """A row only when the quarter parses and there is an actual or an estimate to keep."""
    if not data:
        return None
    period_end = _period_end(data.get("quarter"))
    actual, estimate = _num(data.get("actual")), _num(data.get("estimates"))
    if period_end is None or (actual is None and estimate is None):
        return None
    return {
        "symbol": symbol, "quarter": data["quarter"], "metric": metric, "basis": basis,
        "period_end": period_end, "actual": actual, "estimate": estimate,
        "surprise_pct": _num(data.get("surprise")), "label": data.get("type") or None,
    }


def ensure_schema(conn: ConnWrapper) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS mc_quarterly_estimates (
            symbol TEXT NOT NULL, quarter TEXT NOT NULL, metric TEXT NOT NULL, basis TEXT NOT NULL,
            period_end DATE, actual DOUBLE PRECISION, estimate DOUBLE PRECISION,
            surprise_pct DOUBLE PRECISION, label TEXT,
            first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(), fetched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (symbol, quarter, metric, basis)
        )
    """)
    conn.commit()


def store(conn: ConnWrapper, rows: list[dict]) -> int:
    """Insert new rows; rewrite an existing one only when a value changed. Returns rows touched.
    fetched_at is the last time the row was seen to change; first_seen_at never moves."""
    n = 0
    ph = ",".join(["?"] * len(COLS))
    for r in rows:
        cur = conn.execute(
            f"INSERT INTO mc_quarterly_estimates ({', '.join(COLS)}) VALUES ({ph}) "
            "ON CONFLICT (symbol, quarter, metric, basis) DO UPDATE SET "
            "actual = excluded.actual, estimate = excluded.estimate, "
            "surprise_pct = excluded.surprise_pct, label = excluded.label, fetched_at = now() "
            "WHERE mc_quarterly_estimates.actual IS DISTINCT FROM excluded.actual "
            "OR mc_quarterly_estimates.estimate IS DISTINCT FROM excluded.estimate "
            "OR mc_quarterly_estimates.surprise_pct IS DISTINCT FROM excluded.surprise_pct "
            "OR mc_quarterly_estimates.label IS DISTINCT FROM excluded.label",
            tuple(r[c] for c in COLS),
        )
        n += max(cur.rowcount, 0)
    conn.commit()
    return n


def _load_stocks(conn: ConnWrapper, symbol_filter: str | None) -> list[tuple[str, str]]:
    cur = conn.execute(
        "SELECT symbol, mcsymbol FROM nse_stocks "
        "WHERE status = 'ACTIVE' AND mcsymbol IS NOT NULL AND mcsymbol != '' ORDER BY symbol"
    )
    # A code two symbols share is fetched for neither (AF-20261118-06 / AF-20261212-04).
    one = build_mc_to_symbol([(r[0], r[1]) for r in cur.fetchall()], log=_log)
    rows = sorted((s, m) for m, s in one.items())
    if symbol_filter:
        rows = [(s, m) for s, m in rows if s.upper() == symbol_filter.upper()]
    else:
        rows = core_only(rows)
    return rows


def fetch_stock(session: requests.Session, symbol: str, scid: str) -> list[dict]:
    rows = []
    for metric in METRICS:
        for basis in ("C", "S"):
            row = parse_estimate(symbol, metric, basis, fetch_estimate(session, scid, metric, basis))
            if row:
                rows.append(row)
                break
    return rows


def run(symbol: str | None = None) -> int:
    conn = connect()
    try:
        ensure_schema(conn)
        stocks = _load_stocks(conn, symbol)
        if not stocks:
            _log("no stocks with mcsymbol found" + (f" matching {symbol}" if symbol else ""))
            return 1
        _log(f"fetching {len(stocks)} stocks x {len(METRICS)} metrics in batches of {BATCH_SIZE}")
        session = requests.Session()
        session.headers.update(HEADERS)

        def _one(item):
            sym, scid = item
            try:
                return sym, fetch_stock(session, sym, scid), None
            except Exception as e:
                return sym, None, str(e)

        done = failed = changed = with_rows = 0
        for start in range(0, len(stocks), BATCH_SIZE):
            batch = stocks[start:start + BATCH_SIZE]
            with ThreadPoolExecutor(max_workers=len(batch)) as pool:
                for fut in as_completed([pool.submit(_one, it) for it in batch]):
                    _sym, rows, err = fut.result()
                    done += 1
                    if err is not None:
                        failed += 1
                        continue
                    if rows:
                        with_rows += 1
                        changed += store(conn, rows)
        _log(f"processed {done}/{len(stocks)} stocks ({failed} failed), {with_rows} with estimates, "
             f"{changed} rows inserted or changed")
    finally:
        try:
            conn.close()
        except Exception:
            pass
    # The endpoint always carries the latest quarter, in season or not, so "no stock returned a row" is a
    # broken source (schema change, block), not a quiet one -- and must not read as a successful run.
    if len(stocks) > 20 and with_rows == 0:
        _log("no stock returned any estimate: treating the run as failed")
        return 1
    return 0 if failed < len(stocks) else 1


def main():
    ap = argparse.ArgumentParser(description="MoneyControl latest-quarter revenue/net-profit consensus")
    ap.add_argument("--symbol", default=None, help="limit to one NSE symbol")
    sys.exit(run(symbol=ap.parse_args().symbol))


if __name__ == "__main__":
    main()
