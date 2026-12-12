#!/usr/bin/env python3
"""
Trendlyne sector / industry / index map -> tl_sector_snapshots (daily) and tl_sector_members (weekly, in slices).

WHY THIS EXISTS
---------------
Owner request 2026-12-12 (AF-20261212-10): Trendlyne's logged-in sector-rotation routes died with the account, but
two anonymous JSON routes carry more: the sector/industry/index analysis and the member lists behind it. One call
returns 29 sectors, 127 industries and 204 indices with cap-weighted returns over nine periods, advances and
declines, a momentum score, PE/PEG/PB, ROE and earnings growth. The member lists give every stock's ISIN and NSE
code, which is the symbol-to-sector crosswalk the InvestSights RRG never had. No history is served, so this job
IS the history: the first row is the first day it ran.

ENDPOINT FACTS -- measured 2026-12-12, do not "fix" these
----------------------------------------------------------
* Both routes need `?format=json`; without it the Django REST browsable page (1.2 MB HTML) comes back.
* `.../sector-industry-analysis/overall/<slug>/` : valid slugs day-changeP, week-changeP, month-changeP, qtr-changeP,
  full-yr-changeP. Every call returns every period's return column, identical across slugs; only the advances,
  declines and ratio columns describe the slug's own period, so five calls give breadth for five periods.
  halfyr-/year-changeP and unknown slugs return a 166-byte body with `changeParam: null` (200, not an error).
  `overall` has no sibling universe (nifty-50/, fno/ are nginx 404).
* The vendor's own data date is the last point of an index sparkline ("11-Dec-2026 03:31 PM (IST)"); snapshot_date is
  that date, never the wall clock, so a Saturday run rewrites Friday's row with identical values.
* `.../market-constituents/<sector|industry>/<tl_id>/` lists members with stock.ISIN / NSEcode / BSEcode. Trendlyne's
  universe is NSE + BSE (4,948 names); BSE-only and SME names (numeric or BSE-style codes) do not resolve to
  nse_stocks and keep symbol NULL. Members of a sector are not a clean union of its industries (21 rows against
  companies_count 20 on sector 22), so each level is stored as served.
* TL_DURABILITY_METRIC / TL_VALUATION_METRIC / abs_score on the member rows are gated (always null); the underlying
  stock.DURABILITY_METRIC_val / VALUATION_METRIC_val / MOMENTUM_METRIC_val are public and null on some names.

WAF: the allowance is a cumulative per-session request COUNT (~130-150), shared by this machine's other Trendlyne
jobs (see fetch_utils.TRENDLYNE_RUN_REQUEST_BUDGET). A run therefore makes 5 overall calls plus at most
MEMBER_BUDGET member-list calls (stalest first, a list is refreshed after MEMBER_REFRESH_DAYS), sequentially, with
no retry of a failed call and a stop after MEMBER_MAX_CONSECUTIVE_FAILS failures in a row. 156 lists at 25 a day
converge in a week.

Run:
  python tl_sector_map_fetcher.py                 # overall + a slice of member lists
  python tl_sector_map_fetcher.py --only overall
  python tl_sector_map_fetcher.py --member-budget 60
"""

import argparse
import math
import sys
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone

from db_compat import ConnWrapper, connect, query_all
from equisense_fetcher import load_isin_map
from tl_fetch import create_session

API = "https://trendlyne.com/equity/api/"
OVERALL_URL = API + "sector-industry-analysis/overall/{slug}/?format=json"
MEMBERS_URL = API + "market-constituents/{level}/{tl_id}/?format=json"
# (url slug, period suffix used in the breadth columns)
PERIODS = (("day-changeP", "1d"), ("week-changeP", "1w"), ("month-changeP", "1m"), ("qtr-changeP", "3m"),
           ("full-yr-changeP", "1y"))
PACE_SECONDS = 3.0
MEMBER_BUDGET = 25
MEMBER_REFRESH_DAYS = 7
MEMBER_MAX_CONSECUTIVE_FAILS = 3
IST = timezone(timedelta(hours=5, minutes=30))


def _log(m):
    print(f"[TLSectorMap] {m}", flush=True)


def _num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None
    return float(v)


def _int(v):
    if isinstance(v, dict):
        v = v.get("value")
    n = _num(v)
    return int(n) if n is not None else None


def _str(v):
    v = v.strip() if isinstance(v, str) else None
    return v or None


def _pick(row: dict, base: str):
    """`base` with the level suffix Trendlyne appends (`_mcapw_sec` / `_mcapw_ind`), or bare for the index block."""
    for suffix in ("_mcapw_sec", "_mcapw_ind", ""):
        if base + suffix in row:
            return row[base + suffix]
    return None


def parse_asof(text) -> datetime | None:
    """'11-Dec-2026 03:31 PM (IST)' -> aware datetime. Anything else is not a data timestamp (weekly points are bare dates)."""
    if not isinstance(text, str) or "(IST)" not in text:
        return None
    try:
        return datetime.strptime(text.replace("(IST)", "").strip(), "%d-%b-%Y %I:%M %p").replace(tzinfo=IST)
    except ValueError:
        return None


def data_asof(index_rows: list) -> datetime | None:
    """The vendor's own data timestamp: the most common last sparkline point across the index rows."""
    seen = []
    for r in index_rows:
        d = ((r.get("sparkline3M") or {}).get("d") or [None])[-1]
        t = parse_asof(d)
        if t:
            seen.append(t)
    return Counter(seen).most_common(1)[0][0] if seen else None


def _row(snapshot_date, level, tl_id, name, raw: dict, parent=None, nse_code=None) -> dict:
    hl = raw.get("yearHighLow") if isinstance(raw.get("yearHighLow"), dict) else {}
    chg = {"1d": "day_changeP", "1w": "week_changeP", "1m": "month_changeP", "3m": "qtr_changeP",
           "6m": "halfyr_changeP", "1y": "year_changeP", "3y": "threeyear_changeP", "5y": "fiveyear_changeP",
           "10y": "tenyear_changeP"}
    three = {"3y": "three_year_changeP", "5y": "five_year_changeP", "10y": "ten_year_changeP"}
    out = {"snapshot_date": snapshot_date, "level": level, "tl_id": tl_id, "name": name,
           "parent_sector": parent, "nse_code": nse_code, "companies_count": _int(raw.get("companies_count"))}
    for k, base in chg.items():
        v = _pick(raw, base)
        out[f"chg_{k}"] = _num(v if v is not None else raw.get(three.get(k, "")))
    out.update({
        "score": _num(raw.get("score_mcap_w", raw.get("abs_score"))),
        "pe": _num(_pick(raw, "pe_ttm") if _pick(raw, "pe_ttm") is not None else raw.get("live_pe")),
        "peg": _num(_pick(raw, "peg_ttm")), "pb": _num(_pick(raw, "pbv_ttm") if _pick(raw, "pbv_ttm") is not None else raw.get("PB")),
        "roe": _num(raw.get("roe_a_mcapw")), "roa": _num(raw.get("roa_a_mcapw")),
        "div_yield": _num(raw.get("divident_yield_1yr_mcapw", raw.get("DIV"))),
        "sales_yoy": _num(raw.get("sr_q_yoy")), "profit_yoy": _num(raw.get("np_q_yoy")),
        "sales_qoq": _num(raw.get("sr_q_qoq")), "profit_qoq": _num(raw.get("np_q_qoq")),
        "price": _num(raw.get("currentPrice")), "eps": _num(raw.get("eps")),
        "high_52w": _num(hl.get("high")), "low_52w": _num(hl.get("low")),
    })
    return out


def parse_overall(bodies: dict) -> tuple:
    """{slug: response body} -> (snapshot_date, data_asof, rows). The day call is the base; the other periods only add
    their own advances/declines. Raises when the vendor date cannot be read: a guessed date would be a fake day."""
    base = bodies.get("day-changeP")
    if base is None:
        raise ValueError("day-changeP call is required (it is the base of every row)")
    idx = base["index"]["tableData"]
    asof = data_asof(idx)
    if asof is None:
        raise ValueError("no '(IST)' data timestamp on any index sparkline; refusing to guess the snapshot date")
    sd = asof.date()
    rows: dict = {}
    for level, key in (("sector", "sector"), ("industry", "industry"), ("index", "index")):
        for r in base[key]["tableData"]:
            sc = r["stock_column"]
            if level == "index":
                tl_id, name, code, parent = sc.get("pk"), sc.get("get_full_name"), _str(sc.get("NSEcode")), None
            else:
                tl_id, name, code, parent = sc.get("pk"), sc.get("stockName"), None, _str(r.get("sector_name"))
            if not isinstance(tl_id, int) or not _str(name):
                continue
            rows[(level, tl_id)] = _row(sd, level, tl_id, name.strip(), r, parent, code)
            rows[(level, tl_id)]["data_asof"] = asof
    for slug, per in PERIODS:
        body = bodies.get(slug)
        if body is None:
            continue
        for level in ("sector", "industry", "index"):
            for r in body[level]["tableData"]:
                tl_id = r["stock_column"].get("pk")
                tgt = rows.get((level, tl_id))
                if tgt is not None:
                    tgt[f"adv_{per}"], tgt[f"dec_{per}"] = _int(r.get("advance")), _int(r.get("decline"))
    return sd, asof, list(rows.values())


def parse_members(body: dict, level: str, tl_id: int, snapshot_date, isin_map: dict) -> tuple:
    """-> (rows, unparsed). A member without an ISIN cannot be keyed and is counted, not stored."""
    out, bad = [], 0
    for r in body.get("tableData") or []:
        s = r.get("stock") or {}
        isin = _str(s.get("ISIN"))
        if not isin:
            bad += 1
            continue
        isin = isin.upper()
        out.append({
            "snapshot_date": snapshot_date, "level": level, "tl_id": tl_id, "isin": isin, "symbol": isin_map.get(isin),
            "nse_code": _str(s.get("NSEcode")), "bse_code": _str(s.get("BSEcode")),
            "tl_stock_id": _int(s.get("stock_id")), "name": _str(r.get("stockName")),
            "mcap_cr": _num(r.get("mcap_q")), "price": _num(r.get("currentPrice")),
            "pe_ttm": _num(r.get("PE_TTM")), "peg_ttm": _num(r.get("PEG_TTM")), "roe": _num(r.get("ROE_A")),
            "roa": _num(r.get("ROA_A")), "piotroski": _num(r.get("PITROSKI_F")),
            "sales_yoy_q": _num(r.get("REV4Q_Q")), "profit_yoy_q": _num(r.get("NP_Q_GROWTH")),
            "profit_yoy_a": _num(r.get("NP_A_GROWTH")), "div_yield": _num(r.get("DIVIDEND_YIELD_1_YR")),
            "durability": _num(s.get("DURABILITY_METRIC_val")), "valuation": _num(s.get("VALUATION_METRIC_val")),
            "momentum": _num(s.get("MOMENTUM_METRIC_val")),
        })
    return out, bad


SNAP_COLS = ["snapshot_date", "level", "tl_id", "name", "parent_sector", "nse_code", "companies_count",
             "chg_1d", "chg_1w", "chg_1m", "chg_3m", "chg_6m", "chg_1y", "chg_3y", "chg_5y", "chg_10y",
             "adv_1d", "dec_1d", "adv_1w", "dec_1w", "adv_1m", "dec_1m", "adv_3m", "dec_3m", "adv_1y", "dec_1y",
             "score", "pe", "peg", "pb", "roe", "roa", "div_yield", "sales_yoy", "profit_yoy", "sales_qoq",
             "profit_qoq", "price", "eps", "high_52w", "low_52w", "data_asof"]
MEMBER_COLS = ["snapshot_date", "level", "tl_id", "isin", "symbol", "nse_code", "bse_code", "tl_stock_id", "name",
               "mcap_cr", "price", "pe_ttm", "peg_ttm", "roe", "roa", "piotroski", "sales_yoy_q", "profit_yoy_q",
               "profit_yoy_a", "div_yield", "durability", "valuation", "momentum"]


def ensure_schema(conn: ConnWrapper) -> None:
    """Tables come from migration 20261212200000_tl_sector_map.sql; fail early if it was not applied."""
    for t in ("tl_sector_snapshots", "tl_sector_members"):
        conn.execute(f"SELECT 1 FROM {t} LIMIT 0")


def store_snapshots(conn: ConnWrapper, rows: list) -> int:
    """Upsert today's key only. A column this run could not read (a failed breadth call) keeps its stored value."""
    if not rows:
        return 0
    key = 3
    upd = ", ".join(f"{c} = COALESCE(EXCLUDED.{c}, tl_sector_snapshots.{c})" for c in SNAP_COLS[key:])
    sql = (f"INSERT INTO tl_sector_snapshots ({', '.join(SNAP_COLS)}, fetched_at) "
           f"VALUES ({','.join('?' * len(SNAP_COLS))}, now()) "
           f"ON CONFLICT (snapshot_date, level, tl_id) DO UPDATE SET {upd}, fetched_at = now()")
    for r in rows:
        conn.execute(sql, tuple(r.get(c) for c in SNAP_COLS))
    conn.commit()
    return len(rows)


def store_members(conn: ConnWrapper, rows: list) -> int:
    if not rows:
        return 0
    key = 4
    upd = ", ".join(f"{c} = EXCLUDED.{c}" for c in MEMBER_COLS[key:])
    sql = (f"INSERT INTO tl_sector_members ({', '.join(MEMBER_COLS)}, fetched_at) "
           f"VALUES ({','.join('?' * len(MEMBER_COLS))}, now()) "
           f"ON CONFLICT (snapshot_date, level, tl_id, isin) DO UPDATE SET {upd}, fetched_at = now()")
    for r in rows:
        conn.execute(sql, tuple(r.get(c) for c in MEMBER_COLS))
    conn.commit()
    return len(rows)


def fetch_json(session, url: str) -> dict:
    """One GET, no retry (a retry spends the same request-count allowance). The ONLY network path."""
    r = session.get(url, timeout=30)
    if r.status_code != 200:
        extra = f" waf={r.waf_action}" if getattr(r, "waf_action", None) else ""
        raise RuntimeError(f"HTTP {r.status_code}{extra} for {url}")
    payload = r.json()
    body = payload.get("body") if isinstance(payload, dict) else None
    if not isinstance(body, dict):
        raise ValueError(f"unexpected envelope from {url}: {str(payload)[:160]}")
    return body


def stale_member_targets(conn: ConnWrapper, snapshot_rows: list, snapshot_date, budget: int) -> list:
    """(level, tl_id) lists never fetched or older than MEMBER_REFRESH_DAYS, stalest first, capped at `budget`."""
    last = {(r[0], r[1]): date.fromisoformat(str(r[2])[:10]) for r in conn.execute(
        "SELECT level, tl_id, MAX(snapshot_date) FROM tl_sector_members GROUP BY level, tl_id").fetchall()}
    cutoff = snapshot_date - timedelta(days=MEMBER_REFRESH_DAYS)
    due = [(last.get((r["level"], r["tl_id"])), r["level"], r["tl_id"])
           for r in snapshot_rows if r["level"] in ("sector", "industry")
           and (last.get((r["level"], r["tl_id"])) is None or last[(r["level"], r["tl_id"])] <= cutoff)]
    due.sort(key=lambda x: (x[0] is not None, x[0] or snapshot_date, x[1] != "sector", x[2]))
    return [(lv, i) for _, lv, i in due[:budget]]


def run_overall(session, conn, pace: float = PACE_SECONDS, fetch=fetch_json) -> tuple:
    bodies, failed = {}, 0
    for slug, _ in PERIODS:
        try:
            bodies[slug] = fetch(session, OVERALL_URL.format(slug=slug))
            if not bodies[slug].get("sector", {}).get("changeParam"):
                raise ValueError(f"{slug}: empty payload (changeParam null)")
        except Exception as e:  # noqa: BLE001 -- the day call is mandatory, the breadth calls degrade to NULL
            _log(f"overall {slug} failed: {e}")
            bodies.pop(slug, None)
            failed += 1
        time.sleep(pace)
    sd, asof, rows = parse_overall(bodies)
    n = store_snapshots(conn, rows)
    by = Counter(r["level"] for r in rows)
    _log(f"snapshot {sd} (vendor data {asof:%Y-%m-%d %H:%M} IST): {n} rows {dict(by)}, {failed} of {len(PERIODS)} calls failed")
    return sd, rows, failed


def run_members(session, conn, snapshot_date, snapshot_rows, budget: int, pace: float = PACE_SECONDS,
                fetch=fetch_json) -> dict:
    isin_map = load_isin_map()
    todo = stale_member_targets(conn, snapshot_rows, snapshot_date, budget)
    stats = {"due": len(todo), "lists": 0, "rows": 0, "unresolved": 0, "unparsed": 0, "failed": 0}
    streak = 0
    for level, tl_id in todo:
        try:
            body = fetch(session, MEMBERS_URL.format(level=level, tl_id=tl_id))
            rows, bad = parse_members(body, level, tl_id, snapshot_date, isin_map)
            if not rows:
                raise ValueError("no members parsed")
        except Exception as e:  # noqa: BLE001
            _log(f"members {level} {tl_id} failed: {e}")
            stats["failed"] += 1
            streak += 1
            if streak >= MEMBER_MAX_CONSECUTIVE_FAILS:
                _log("stopping: consecutive failures (WAF or outage); the next run resumes from the DB")
                break
            time.sleep(pace)
            continue
        streak = 0
        stats["lists"] += 1
        stats["rows"] += store_members(conn, rows)
        stats["unresolved"] += sum(1 for r in rows if r["symbol"] is None)
        stats["unparsed"] += bad
        time.sleep(pace)
    return stats


def run(only: str | None = None, member_budget: int = MEMBER_BUDGET) -> int:
    session = create_session()
    conn = connect()
    try:
        ensure_schema(conn)
        sd, rows, failed = run_overall(session, conn)
        bad = 1 if failed >= len(PERIODS) or not rows else 0
        if only != "overall":
            s = run_members(session, conn, sd, rows, member_budget)
            _log(f"members: {s['lists']} of {s['due']} due lists, {s['rows']} rows, {s['unresolved']} not in nse_stocks, "
                 f"{s['unparsed']} unparsed, {s['failed']} failed")
            if s["failed"]:
                bad = 1
        return bad
    finally:
        conn.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=("overall", "members"))
    ap.add_argument("--member-budget", type=int, default=MEMBER_BUDGET)
    a = ap.parse_args()
    return run(a.only, a.member_budget)


if __name__ == "__main__":
    sys.exit(main())
