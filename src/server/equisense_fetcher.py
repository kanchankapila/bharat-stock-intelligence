#!/usr/bin/env python3
"""
Equisense (equisense.ai) results, filings and concall readings -> equisense_results / equisense_filings /
equisense_concalls.

WHY THIS EXISTS
---------------
Owner request 2026-12-12: build fetchers for the results glance, filings glance and concalls feeds found in the
pasted endpoint batch. All three are anonymous, ISIN-keyed JSON listings sorted newest first, carrying
AI-written readings (result verdict, PEAD label, filing impact score, concall tone and guidance revision) that
no exchange feed has.

ROBOTS.TXT: /api/ is Disallow'd for every user agent and these three routes are NOT on the vendor's allow-list.
The owner approved using them on 2026-12-12. The fetcher is therefore deliberately polite: an honest user agent
(no browser impersonation), one request per PACE_SECONDS, a page cap per run, stop at the first page that is
already stored. Do not widen it into a crawler.

ENDPOINT FACTS -- measured 2026-12-12, do not "fix" these
----------------------------------------------------------
* pageSize is clamped to 50. No `since` parameter; results come newest first, so each run reads pages until one
  is already stored.
* discover/results/glance with no quarter/fy returns every quarter (10,130 rows), sorted by
  resultAnnouncementEpoch. That epoch is never later than NSE's first broadcast of the same result (2,263 matched
  ISINs, Q2 FY27: median 1.7 h earlier, none later), so it is the vendor's own filing time, kept as provenance
  (`announced_at`), and our own `first_seen_at` is the only as-of key.
* concalls ignores its quarter/fy/year filters and `board=MAINBOARD`; unfiltered it is the newest 10,000 events,
  which include business-update calls (id `<ISIN>_BIZ_<ddmmyyyy>`, quarter and year null).
* filings: one filing id appears under several kinds (orders, a theme, open-offers). Identical content, so the
  second sighting is a no-op; `kind` is not stored.
* `symbol` in the payload is stale for renamed companies. Rows are resolved from the ISIN through nse_stocks and
  `symbol` stays NULL for an ISIN we do not list (59.8% of Equisense ISINs are in nse_stocks). Never join on
  vendor_symbol.
* revenue 0.0 appears on 392 of 5,569 Q2 FY27 rows with a non-zero PAT; 62 are Financial Services names where it
  is probably an unparsed revenue line. Stored as received; do not use revenue for those.
* Judgement fields can be revised, so a changed row is a NEW version (id, content_hash); price fields (market
  cap, P/E, list price, score) change daily and are excluded from the hash and not stored.

Run:
  python equisense_fetcher.py                 # all three, incremental
  python equisense_fetcher.py --only results  # results | filings | concalls
  python equisense_fetcher.py --full --max-pages 250   # first fill: no early stop
"""

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone

import requests

from db_compat import ConnWrapper, connect, query_all
from fetch_utils import retry_get

BASE = "https://equisense.ai/api/v1/"
PAGE_SIZE = 50
PACE_SECONDS = 1.5
HEADERS = {
    "User-Agent": "bharat-stock-intelligence-research/1.0 (polite, single-threaded, paced)",
    "Accept": "application/json",
}
FILING_KINDS = (
    {"kind": "orders"}, {"kind": "capex"}, {"kind": "open-offers"}, {"kind": "updates"},
    {"kind": "theme", "theme": "mergers_acquisitions"}, {"kind": "theme", "theme": "preferential_issues"},
    {"kind": "theme", "theme": "buybacks"}, {"kind": "theme", "theme": "rights_issues"},
    {"kind": "theme", "theme": "product_launches"}, {"kind": "theme", "theme": "monthly_updates"},
)
# Daily-moving price context and vendor housekeeping: never stored, never part of the content hash.
VOLATILE = frozenset({
    "marketCap", "pe", "listPrice", "currentPrice", "priceMovePct", "resultDayOpenPrice", "ecsScore",
    "createdAt", "updatedAt", "meteringStatus", "locked",
})


def _log(m):
    print(f"[Equisense] {m}", flush=True)


def _ts(ms):
    if not isinstance(ms, (int, float)) or isinstance(ms, bool) or ms <= 0:
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc)


def _num(v):
    import math
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None
    return float(v)


def _str(v):
    v = (v or "").strip() if isinstance(v, str) else None
    return v or None


def _clean(raw: dict) -> dict:
    return {k: v for k, v in raw.items() if k not in VOLATILE}


# `label` names the listing a filing was reached from ('Open offer' under open-offers, 'Filing' under a theme), so the
# same filing read through two listings differs only there (5 of 6,086 filings on the first fill): not content.
HASH_IGNORED = frozenset({"label"})


def content_hash(raw: dict) -> str:
    blob = json.dumps({k: v for k, v in _clean(raw).items() if k not in HASH_IGNORED},
                      sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:16]


def load_isin_map() -> dict:
    """ISIN -> our symbol. An ISIN two symbols claim resolves to the ACTIVE one, else to nothing (never a guess)."""
    rows = query_all("SELECT isin, symbol, status FROM nse_stocks WHERE isin IS NOT NULL AND isin <> ''")
    cands: dict = {}
    for r in rows:
        cands.setdefault((r["isin"] or "").strip().upper(), []).append((r["symbol"], (r["status"] or "").upper()))
    out = {}
    for isin, lst in cands.items():
        syms = {s for s, _ in lst}
        if len(syms) == 1:
            out[isin] = next(iter(syms))
            continue
        active = {s for s, st in lst if st == "ACTIVE"}
        if len(active) == 1:
            out[isin] = next(iter(active))
    return out


def _base(raw: dict, isin_map: dict) -> dict | None:
    isin = _str(raw.get("isin"))
    rid = _str(raw.get("id"))
    if not isin or not rid:
        return None
    isin = isin.upper()
    return {
        "id": rid, "content_hash": content_hash(raw), "isin": isin, "symbol": isin_map.get(isin),
        "vendor_symbol": _str(raw.get("symbol")), "company_name": _str(raw.get("companyName")),
        "sector": _str(raw.get("companySector") or raw.get("sector")),
        "raw": json.dumps(_clean(raw), ensure_ascii=False, default=str),
    }


def parse_result(raw: dict, isin_map: dict) -> dict | None:
    row = _base(raw, isin_map)
    if row is None:
        return None
    row.update({
        "quarter": raw.get("quarter") if isinstance(raw.get("quarter"), int) else None,
        "fy": raw.get("fy") if isinstance(raw.get("fy"), int) else None,
        "period_type": _str(raw.get("type")), "unit": _str(raw.get("unit")),
        "announced_at": _ts(raw.get("resultAnnouncementEpoch")),
        "revenue": _num(raw.get("revenue")), "ebitda": _num(raw.get("ebitda")),
        "profit_after_tax": _num(raw.get("profitAfterTax")), "opm": _num(raw.get("opm")),
        "diluted_eps": _num(raw.get("dilutedEPS")),
        "revenue_yoy": _num(raw.get("revenueYoyGrowth")), "ebitda_yoy": _num(raw.get("ebitdaYoyGrowth")),
        "pat_yoy": _num(raw.get("patYoyGrowth")), "opm_yoy_bps": _num(raw.get("opmYoyBps")),
        "eps_yoy": _num(raw.get("epsYoyGrowth")),
        "revenue_seq": _num(raw.get("revenueSeqGrowth")), "pat_seq": _num(raw.get("patSeqGrowth")),
        "result_verdict": _str(raw.get("resultVerdict")),
        "balance_sheet_health": _str(raw.get("balanceSheetHealth")),
        "pead_index": _num(raw.get("peadIndex")), "pead_label": _str(raw.get("peadLabel")),
        "pead_reason": _str(raw.get("peadReason")), "drift_confidence": _num(raw.get("driftConfidence")),
        "ecs_score": _num(raw.get("ecsScore")),
        "summary_text": _str(raw.get("resultSummaryText")), "pdf_url": _str(raw.get("pdfUrl")),
    })
    return row


def _pg_array(items) -> str | None:
    vals = [str(i) for i in (items or []) if isinstance(i, str) and i]
    if not vals:
        return None
    return "{" + ",".join('"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"' for v in vals) + "}"


def parse_filing(raw: dict, isin_map: dict) -> dict | None:
    row = _base(raw, isin_map)
    if row is None:
        return None
    row.update({
        "filed_at": _ts(raw.get("filedAt")), "label": _str(raw.get("label")),
        "info_type": _str(raw.get("infoType")), "info_types": _pg_array(raw.get("infoTypes")),
        "headline": _str(raw.get("headline")), "reason": _str(raw.get("reason")),
        "summary": _str(raw.get("summary")), "impact_score": _num(raw.get("impactScore")),
        "impact_direction": _str(raw.get("impactDirection")),
        "desk_judged": raw.get("deskJudged") if isinstance(raw.get("deskJudged"), bool) else None,
        "reading_pending": raw.get("readingPending") if isinstance(raw.get("readingPending"), bool) else None,
        "negative": raw.get("negative") if isinstance(raw.get("negative"), bool) else None,
        "pdf_url": _str(raw.get("pdfUrl")),
    })
    return row


def parse_concall(raw: dict, isin_map: dict) -> dict | None:
    row = _base(raw, isin_map)
    if row is None:
        return None
    q, y = raw.get("quarter"), raw.get("year")
    row.update({
        "event_kind": "BIZ" if "_BIZ_" in row["id"] else "RESULT",
        "quarter": q if isinstance(q, int) else None, "fy": y if isinstance(y, int) else None,
        "event_at": _ts(raw.get("concallEventEpoch")),
        "short_summary": _str(raw.get("shortSummaryText")), "management_guidance": _str(raw.get("managementGuidance")),
        "tags": _str(raw.get("tags")), "management_tone": _str(raw.get("managementTone")),
        "management_tone_reason": _str(raw.get("managementToneReason")),
        "guidance_revision": _str(raw.get("guidanceRevision")),
        "guidance_revision_reason": _str(raw.get("guidanceRevisionReason")),
        "guidance_source": _str(raw.get("guidanceSource")), "guidance_delivery": _str(raw.get("guidanceDelivery")),
        "conviction_level": _str(raw.get("convictionLevel")), "analyst_sentiment": _str(raw.get("analystSentiment")),
        "management_candor": _str(raw.get("managementCandor")), "recording_link": _str(raw.get("recordingLink")),
    })
    return row


SOURCES = {
    "results": {"table": "equisense_results", "path": "discover/results/glance", "parse": parse_result,
                "variants": ({},), "max_pages": 40, "stamp": "announced_at"},
    "concalls": {"table": "equisense_concalls", "path": "concalls", "parse": parse_concall,
                 "variants": ({},), "max_pages": 40, "stamp": "event_at"},
    "filings": {"table": "equisense_filings", "path": "discover/filings/glance", "parse": parse_filing,
                "variants": FILING_KINDS, "max_pages": 20, "stamp": "filed_at"},
}
COLS = {
    "equisense_results": ["id", "content_hash", "isin", "symbol", "vendor_symbol", "company_name", "sector", "quarter",
                          "fy", "period_type", "unit", "announced_at", "revenue", "ebitda", "profit_after_tax", "opm",
                          "diluted_eps", "revenue_yoy", "ebitda_yoy", "pat_yoy", "opm_yoy_bps", "eps_yoy",
                          "revenue_seq", "pat_seq", "result_verdict", "balance_sheet_health", "pead_index",
                          "pead_label", "pead_reason", "drift_confidence", "ecs_score", "summary_text", "pdf_url",
                          "raw"],
    "equisense_filings": ["id", "content_hash", "isin", "symbol", "vendor_symbol", "company_name", "sector", "filed_at",
                          "label", "info_type", "info_types", "headline", "reason", "summary", "impact_score",
                          "impact_direction", "desk_judged", "reading_pending", "negative", "pdf_url", "raw"],
    "equisense_concalls": ["id", "content_hash", "isin", "symbol", "vendor_symbol", "company_name", "sector",
                           "event_kind", "quarter", "fy", "event_at", "short_summary", "management_guidance", "tags",
                           "management_tone", "management_tone_reason", "guidance_revision",
                           "guidance_revision_reason", "guidance_source", "guidance_delivery", "conviction_level",
                           "analyst_sentiment", "management_candor", "recording_link", "raw"],
}
_CASTS = {"raw": "CAST(? AS jsonb)", "info_types": "CAST(? AS text[])"}


def ensure_schema(conn: ConnWrapper) -> None:
    """Tables come from migration 20261212120000_equisense-tables.sql; this only fails early if it was not applied."""
    for table in COLS:
        conn.execute(f"SELECT 1 FROM {table} LIMIT 0")


def fetch_page(session: requests.Session, path: str, params: dict) -> dict:
    """One page of a listing. The ONLY network path -- tests and the live test call this."""
    resp = retry_get(session, BASE + path, params=params, timeout=30, stop_statuses={401, 403, 404, 429})
    payload = resp.json()
    if not isinstance(payload, dict) or not isinstance(payload.get("content"), list):
        raise ValueError(f"unexpected envelope from {path}: {str(payload)[:200]}")
    return payload


def stored_versions(conn: ConnWrapper, table: str, ids: list) -> set:
    if not ids:
        return set()
    ph = ",".join(["?"] * len(ids))
    rows = conn.execute(f"SELECT id, content_hash FROM {table} WHERE id IN ({ph})", tuple(ids)).fetchall()
    return {(r[0], r[1]) for r in rows}


def store(conn: ConnWrapper, table: str, rows: list) -> int:
    if not rows:
        return 0
    cols = COLS[table]
    ph = ",".join(_CASTS.get(c, "?") for c in cols)
    sql = (f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({ph}) ON CONFLICT (id, content_hash) DO NOTHING")
    for r in rows:
        conn.execute(sql, tuple(r.get(c) for c in cols))
    conn.commit()
    return len(rows)


def crawl(session, conn, name: str, isin_map: dict, max_pages: int | None = None, full: bool = False,
          pace: float = PACE_SECONDS, fetch=fetch_page) -> dict:
    """Page each variant newest-first until a whole page is already stored (unless full) or the page cap."""
    src = SOURCES[name]
    cap = max_pages or src["max_pages"]
    stats = {"pages": 0, "seen": 0, "new": 0, "unresolved": 0, "unparsed": 0, "variants_failed": 0}
    for variant in src["variants"]:
        for page in range(cap):
            params = {"page": page, "pageSize": PAGE_SIZE, **variant}
            try:
                payload = fetch(session, src["path"], params)
            except Exception as e:  # noqa: BLE001 -- count the variant as failed and go on to the next one
                _log(f"{name} {variant or ''} page {page} failed: {e}")
                stats["variants_failed"] += 1
                break
            stats["pages"] += 1
            raws = payload["content"]
            rows = [src["parse"](r, isin_map) for r in raws]
            stats["unparsed"] += sum(1 for r in rows if r is None)
            rows = [r for r in rows if r is not None]
            stats["seen"] += len(rows)
            stats["unresolved"] += sum(1 for r in rows if r["symbol"] is None)
            have = stored_versions(conn, src["table"], [r["id"] for r in rows])
            fresh = [r for r in rows if (r["id"], r["content_hash"]) not in have]
            stats["new"] += store(conn, src["table"], fresh)
            if not raws or payload.get("hasNext") is False:
                break
            if not full and not fresh:
                break
            time.sleep(pace)
        time.sleep(pace)
    return stats


def run(only: str | None = None, max_pages: int | None = None, full: bool = False) -> int:
    session = requests.Session()
    session.headers.update(HEADERS)
    conn = connect()
    failed = 0
    try:
        ensure_schema(conn)
        isin_map = load_isin_map()
        _log(f"{len(isin_map)} ISINs resolvable to a symbol")
        for name in ([only] if only else list(SOURCES)):
            s = crawl(session, conn, name, isin_map, max_pages=max_pages, full=full)
            _log(f"{name}: {s['pages']} pages, {s['seen']} rows seen, {s['new']} new versions stored, "
                 f"{s['unresolved']} not in nse_stocks, {s['unparsed']} unparsed, {s['variants_failed']} failed fetches")
            if s["pages"] == 0 or s["variants_failed"]:
                failed += 1
        return failed
    finally:
        conn.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=sorted(SOURCES))
    ap.add_argument("--max-pages", type=int)
    ap.add_argument("--full", action="store_true", help="no early stop (first fill)")
    a = ap.parse_args()
    return 1 if run(a.only, a.max_pages, a.full) else 0


if __name__ == "__main__":
    sys.exit(main())
