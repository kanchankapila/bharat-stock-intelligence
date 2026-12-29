"""
Pre-Open Snapshot Fetcher
=========================
Fetches GIFT Nifty + global indices from MoneyControl pre-market API
at ~9:10 AM IST (before Indian market opens at 9:15 AM) and writes
opening-gap prediction features to preopen_snapshot and macro_asset_prices.

Also fetches per-stock NSE pre-open IEP (Indicated Equilibrium Price) data
for F&O stocks and Nifty 50, writing to preopen_stock_snapshot and
putting iep_gap_pct + preopen_imbalance on that day's technical_signals rows
(densify_feature_matrix.py does it in the evening, once those rows exist).

Run:  python preopen_fetcher.py
"""

from pydantic import BaseModel

import datetime

import requests
from curl_cffi import requests as cffi_req

from db_compat import connect, translate, use_postgres
from as_of import is_trading_session
import sys

MC_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Origin": "https://www.moneycontrol.com",
    "Referer": "https://www.moneycontrol.com/",
    "Accept": "application/json",
}

# Keep backward-compat alias used by fetch_section()
HEADERS = MC_HEADERS

NSE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json, text/html",
    "Referer": "https://www.nseindia.com/",
}

NSE_PREOPEN_ALL   = "https://www.nseindia.com/api/market-data-pre-open?key=ALL"
NSE_PREOPEN_FO    = "https://www.nseindia.com/api/market-data-pre-open?key=FO"
NSE_PREOPEN_NIFTY = "https://www.nseindia.com/api/market-data-pre-open?key=NIFTY"

# The pre-open call auction runs 09:00-09:08 IST and the book is final by 09:15. A run outside
# 09:00-09:20 (a restart catch-up, a manual trigger at 11:00) would stamp a later book -- or the
# live market -- as that day's pre-open; AF-20261008-23 found 26 of 68 dates written that way.
# datetime.now() is IST on this host, as everywhere else in this module.
PREOPEN_WINDOW = (datetime.time(9, 0), datetime.time(9, 20))


def in_preopen_window(now: datetime.datetime) -> bool:
    return PREOPEN_WINDOW[0] <= now.time() <= PREOPEN_WINDOW[1]


MI_URL = "https://api.moneycontrol.com/mcapi/v1/premarket/get-global-marketdata?section=mi"
II_URL = "https://api.moneycontrol.com/mcapi/v1/premarket/get-global-marketdata?section=ii"


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

def ensure_preopen_stock_schema(con) -> None:
    cur = con.cursor()
    cur.execute(translate("""
        CREATE TABLE IF NOT EXISTS preopen_stock_snapshot (
            symbol              TEXT NOT NULL,
            snapshot_date       TEXT NOT NULL,
            iep                 REAL,
            prev_close          REAL,
            iep_gap_pct         REAL,
            total_buy_qty       REAL,
            total_sell_qty      REAL,
            preopen_imbalance   REAL,
            last_price          REAL,
            total_traded_volume REAL,
            fetched_at          TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (symbol, snapshot_date)
        )
    """))
    con.commit()

    # Add IEP/volume columns to preopen_stock_snapshot + technical_signals (skip if already
    # present -- this table has been live since before total_traded_volume existed, so
    # existing installs need the ALTER even though a fresh CREATE TABLE above already has it).
    # total_traded_volume added 2026-09-04: NSE's pre-open response already carries the actual
    # MATCHED quantity at the call-auction clearing price (totalTradedVolume/finalQuantity) --
    # distinct from total_buy_qty/total_sell_qty above, which are UNMATCHED order-book depth
    # used for the imbalance signal. This is real pre-market traded volume that was sitting
    # unused in a response this fetcher already makes; no new request needed.
    for ddl in [
        "ALTER TABLE preopen_stock_snapshot ADD COLUMN IF NOT EXISTS total_traded_volume REAL",
        "ALTER TABLE technical_signals ADD COLUMN IF NOT EXISTS iep_gap_pct       REAL",
        "ALTER TABLE technical_signals ADD COLUMN IF NOT EXISTS preopen_imbalance REAL",
        "ALTER TABLE technical_signals ADD COLUMN IF NOT EXISTS preopen_volume    REAL",
    ]:
        try:
            cur.execute(ddl)
            con.commit()
        except Exception:
            con.rollback()


def ensure_schema(con) -> None:
    cur = con.cursor()

    cur.execute(translate("""
        CREATE TABLE IF NOT EXISTS preopen_snapshot (
            snapshot_date  TEXT NOT NULL,
            snapshot_time  TEXT,
            gift_nifty     REAL,
            gift_nifty_chg REAL,
            gift_nifty_pct REAL,
            dj_futures     REAL,
            dj_futures_pct REAL,
            hang_seng_pct  REAL,
            nikkei_pct     REAL,
            nasdaq_pct     REAL,
            asia_sentiment REAL,
            global_risk_score REAL,
            fetched_at     TEXT DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (snapshot_date)
        )
    """))
    con.commit()


# ---------------------------------------------------------------------------
# Fetch helpers
# ---------------------------------------------------------------------------

def _parse_float(val: str | None) -> float | None:
    """Parse a comma-formatted number string like '23,969.50' or '-0.60'."""
    if val is None:
        return None
    val_str = str(val).strip().replace(",", "")
    if not val_str or val_str.lower() in ("-", "null", "none", "nan", ""):
        return None
    try:
        return float(val_str)
    except (ValueError, TypeError):
        return None


def fetch_section(url: str) -> list[dict]:
    """Fetch an MC pre-market API endpoint (MI or II) and return the list of items."""
    r = cffi_req.get(url, headers=HEADERS, impersonate="chrome110", timeout=10)
    r.raise_for_status()
    data = r.json()
    # API returns either a list or {"data": [...]}
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("data", "result", "items"):
            if isinstance(data.get(key), list):
                return data[key]
    return []


def _find(items: list[dict], *name_fragments: str) -> dict | None:
    """Case-insensitive partial name match."""
    for item in items:
        name = (item.get("name") or "").lower()
        if all(frag.lower() in name for frag in name_fragments):
            return item
    return None


# ---------------------------------------------------------------------------
# NSE pre-open IEP fetch
# ---------------------------------------------------------------------------

def _nse_session():
    if cffi_req is not None:
        try:
            s = cffi_req.Session(impersonate="chrome110")
            s.headers.update(NSE_HEADERS)
            s.get("https://www.nseindia.com/", timeout=10)
            return s
        except Exception as exc:
            # Falling through is a real capability loss, not a cosmetic one: the plain
            # requests session below has no TLS/JA3 impersonation, which is precisely what
            # NSE's WAF rejects. Every downstream pre-open request then 403s and the fetch
            # returns [] -- previously with nothing printed to explain why. See
            # AF-20260911-10 for the same family (job reports success, data is absent).
            print(f"[NSE PreOpen] impersonated session failed, falling back to plain "
                  f"requests (expect 403s): {exc}", file=sys.stderr)
    s = requests.Session()
    s.headers.update(NSE_HEADERS)
    try:
        s.get("https://www.nseindia.com/", timeout=10)
    except Exception as exc:
        # Cookie priming failed. The endpoint calls below need the homepage cookie, so this
        # is the difference between "no data published" and "we could not ask".
        print(f"[NSE PreOpen] cookie priming failed: {exc}", file=sys.stderr)
    return s


def _fetch_nse_preopen_url(sess, url: str) -> list[dict]:
    try:
        r = sess.get(url, timeout=12)
        if r.status_code == 403:
            print(f"[NSE PreOpen] 403 from {url} — NSE blocked the request (expected outside market hours or if cookies expired)")
            return []
        r.raise_for_status()
        data = r.json()
        return data.get("data") or []
    except Exception as e:
        print(f"[NSE PreOpen] Warning: fetch failed for {url}: {e}", file=sys.stderr)
        return []


def _rescaled_on(con, day: str) -> set[str]:
    """Symbols whose split or bonus takes effect on `day`: the previous close is still on the old
    price scale, so the gap is not a move (AF-20261223-33). Same three sources as planEvents.ts."""
    try:
        rows = con.execute(
            "SELECT symbol, action_type FROM stock_corporate_action_history WHERE CAST(record_date AS TEXT) = ? "
            "UNION ALL SELECT symbol, action_type FROM corporate_actions WHERE CAST(ex_date AS TEXT) = ? "
            "UNION ALL SELECT symbol, category FROM nse_filed_corporate_actions "
            "WHERE CAST(COALESCE(ex_date, record_date) AS TEXT) = ?", (day, day, day)).fetchall()
    except Exception as exc:
        con.rollback()
        print(f"[NSE PreOpen] split and bonus check unavailable, gaps kept as reported: {exc}", file=sys.stderr)
        return set()
    return {sym for sym, kind in rows if any(w in str(kind).lower() for w in ("split", "bonus"))}


def deliver_to_signals(con, since: str, until: str) -> int:
    """Put each morning's reading on that same day's technical_signals rows that have none; returns the rows filled.

    The rows are first written at about 18:50, so the 09:10 capture finds none (AF-20261226-33). A day without a
    reading stays blank: one morning's auction says nothing about another day. A row that has a value is left alone."""
    cur = con.cursor()
    cur.execute("""
        UPDATE technical_signals ts
        SET iep_gap_pct = p.iep_gap_pct, preopen_imbalance = p.preopen_imbalance, preopen_volume = p.total_traded_volume
        FROM preopen_stock_snapshot p
        WHERE p.symbol = ts.symbol AND CAST(p.snapshot_date AS DATE) = CAST(ts.date AS DATE)
          AND CAST(ts.date AS DATE) BETWEEN CAST(? AS DATE) AND CAST(? AS DATE)
          AND num_nonnulls(ts.iep_gap_pct, ts.preopen_imbalance, ts.preopen_volume) = 0
          AND num_nonnulls(p.iep_gap_pct, p.preopen_imbalance, p.total_traded_volume) > 0
    """, (since, until))
    return cur.rowcount


def fetch_nse_preopen(con, now: datetime.datetime | None = None) -> int:
    """Fetch NSE pre-open IEP data for the entire market (2,150+ equities in 1 call).

    Writes to preopen_stock_snapshot, and to that day's technical_signals rows if they already exist.

    Returns count of stocks upserted.
    """
    now = now or datetime.datetime.now()
    if not in_preopen_window(now):
        print(f"[NSE PreOpen] {now:%H:%M} is outside the 09:00-09:20 IST pre-open window -- nothing written",
              file=sys.stderr)
        return 0
    snapshot_date = now.strftime("%Y-%m-%d")
    # No pre-open auction on a closed day: NSE still serves the last session's book, which was
    # being stored under the closed date (audit C-04).
    if not is_trading_session(snapshot_date):
        print(f"[NSE PreOpen] {snapshot_date} is not an NSE session -- nothing written")
        return 0

    ensure_preopen_stock_schema(con)

    sess = _nse_session()
    raw_all = _fetch_nse_preopen_url(sess, NSE_PREOPEN_ALL)

    if raw_all:
        raw_items = raw_all
        print(f"[NSE PreOpen] Fetched entire equity market in 1 call ({len(raw_items)} items from key=ALL)")
    else:
        # Graceful fallback to FO + NIFTY if ALL fails or is blocked
        print("[NSE PreOpen] key=ALL returned empty; falling back to key=FO + key=NIFTY...")
        raw_fo    = _fetch_nse_preopen_url(sess, NSE_PREOPEN_FO)
        raw_nifty = _fetch_nse_preopen_url(sess, NSE_PREOPEN_NIFTY)
        raw_items = raw_nifty + raw_fo

    # Merge, dedup by symbol
    merged: dict[str, dict] = {}
    for item in raw_items:
        meta = item.get("metadata") or {}
        sym = (meta.get("symbol") or "").strip().upper()
        if sym:
            merged[sym] = item

    if not merged:
        print("[NSE PreOpen] No data returned — skipping IEP backfill")
        return 0

    fetched_at    = now.isoformat()
    rescaled      = _rescaled_on(con, snapshot_date)

    rows = []
    for sym, item in merged.items():
        meta = item.get("metadata") or {}
        detail = item.get("detail") or {}
        preopen_mkt = detail.get("preOpenMarket") or {}

        iep        = _parse_float(meta.get("iep"))
        prev_close = _parse_float(meta.get("previousClose") or meta.get("prevClose"))
        last_price = _parse_float(meta.get("lastPrice") or meta.get("ltp"))
        buy_qty    = _parse_float(preopen_mkt.get("totalBuyQuantity") or meta.get("totalBuyQuantity") or meta.get("buyQuantity"))
        sell_qty   = _parse_float(preopen_mkt.get("totalSellQuantity") or meta.get("totalSellQuantity") or meta.get("sellQuantity"))
        # Actual MATCHED quantity at the call-auction clearing price -- not the same thing as
        # buy_qty/sell_qty above, which are unmatched order-book depth. finalQuantity is the
        # fallback name the same field carries when totalTradedVolume is absent from a given
        # response shape; both were confirmed live 2026-09-04 to hold the identical value.
        traded_vol = _parse_float(preopen_mkt.get("totalTradedVolume") or preopen_mkt.get("finalQuantity"))

        iep_gap_pct = None
        if iep is not None and prev_close and prev_close != 0 and sym not in rescaled:
            iep_gap_pct = (iep - prev_close) / prev_close * 100

        preopen_imbalance = None
        if buy_qty is not None and sell_qty is not None:
            total = (buy_qty or 0) + (sell_qty or 0)
            if total > 0:
                preopen_imbalance = ((buy_qty or 0) - (sell_qty or 0)) / total

        rows.append((
            sym, snapshot_date,
            iep, prev_close, iep_gap_pct,
            buy_qty, sell_qty, preopen_imbalance,
            last_price, traded_vol, fetched_at,
        ))

    cur = con.cursor()

    # Batch upsert into preopen_stock_snapshot
    upsert_sql = translate("""
        INSERT INTO preopen_stock_snapshot
            (symbol, snapshot_date, iep, prev_close, iep_gap_pct,
             total_buy_qty, total_sell_qty, preopen_imbalance, last_price,
             total_traded_volume, fetched_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(symbol, snapshot_date) DO UPDATE SET
            iep                  = excluded.iep,
            prev_close           = excluded.prev_close,
            iep_gap_pct          = excluded.iep_gap_pct,
            total_buy_qty        = excluded.total_buy_qty,
            total_sell_qty       = excluded.total_sell_qty,
            preopen_imbalance    = excluded.preopen_imbalance,
            last_price           = excluded.last_price,
            total_traded_volume  = excluded.total_traded_volume,
            fetched_at           = excluded.fetched_at
    """)
    cur.executemany(upsert_sql, rows)
    con.commit()

    deliver_to_signals(con, snapshot_date, snapshot_date)
    con.commit()

    # Summary
    gap_ups    = sum(1 for r in rows if r[4] is not None and r[4] > 1.0)
    gap_downs  = sum(1 for r in rows if r[4] is not None and r[4] < -1.0)
    buy_heavy  = sum(1 for r in rows if r[7] is not None and r[7] > 0.3)
    sell_heavy = sum(1 for r in rows if r[7] is not None and r[7] < -0.3)
    with_vol   = sum(1 for r in rows if r[9] is not None)
    print(
        f"[NSE PreOpen] {len(rows)} stocks | "
        f"Gap-up >1%: {gap_ups} | Gap-down <-1%: {gap_downs} | "
        f"Buy-heavy (>0.3): {buy_heavy} | Sell-heavy (<-0.3): {sell_heavy} | "
        f"With traded volume: {with_vol}"
    )
    return len(rows)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def run(now: datetime.datetime | None = None) -> None:
    now = now or datetime.datetime.now()
    if not in_preopen_window(now):
        print(f"[PreOpen] {now:%H:%M} is outside the 09:00-09:20 IST pre-open window -- nothing written",
              file=sys.stderr)
        return
    snapshot_date = now.strftime("%Y-%m-%d")
    snapshot_time = now.strftime("%H:%M:%S")

    # ── Fetch MI section (GIFT Nifty, Dow Futures, Nasdaq Futures, …) ──────
    mi_items = fetch_section(MI_URL)

    gift_row = _find(mi_items, "gift", "nifty")
    djf_row  = _find(mi_items, "dow", "jones", "futures") or _find(mi_items, "dow jones")
    nas_row  = _find(mi_items, "nasdaq")

    gift_nifty     = _parse_float(gift_row.get("ltp")    if gift_row else None)
    gift_nifty_chg = _parse_float(gift_row.get("chg")    if gift_row else None)
    gift_nifty_pct = _parse_float(gift_row.get("chgper") if gift_row else None)
    dj_futures     = _parse_float(djf_row.get("ltp")     if djf_row  else None)
    dj_futures_pct = _parse_float(djf_row.get("chgper")  if djf_row  else None)
    nasdaq_pct     = _parse_float(nas_row.get("chgper")  if nas_row  else None)

    # ── Fetch II section (Hang Seng, Nikkei, …) ────────────────────────────
    ii_items = fetch_section(II_URL)

    hs_row  = _find(ii_items, "hang seng") or _find(ii_items, "hang", "seng")
    nik_row = _find(ii_items, "nikkei")

    hang_seng_pct = _parse_float(hs_row.get("chgper")  if hs_row  else None)
    nikkei_pct    = _parse_float(nik_row.get("chgper") if nik_row else None)

    # ── Derived features ────────────────────────────────────────────────────
    asia_vals = [v for v in (hang_seng_pct, nikkei_pct) if v is not None]
    asia_sentiment = sum(asia_vals) / len(asia_vals) if asia_vals else None

    if gift_nifty_pct is not None and dj_futures_pct is not None and asia_sentiment is not None:
        global_risk_score = (
            0.5 * gift_nifty_pct
            + 0.2 * dj_futures_pct
            + 0.3 * asia_sentiment
        )
    elif gift_nifty_pct is not None:
        # Fallback: use only GIFT Nifty when others are unavailable
        global_risk_score = gift_nifty_pct
    else:
        global_risk_score = None

    # ── Persist ─────────────────────────────────────────────────────────────
    con = connect()
    ensure_schema(con)
    cur = con.cursor()

    cur.execute(translate("""
        INSERT INTO preopen_snapshot
            (snapshot_date, snapshot_time, gift_nifty, gift_nifty_chg,
             gift_nifty_pct, dj_futures, dj_futures_pct,
             hang_seng_pct, nikkei_pct, nasdaq_pct,
             asia_sentiment, global_risk_score, fetched_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(snapshot_date) DO UPDATE SET
            snapshot_time    = excluded.snapshot_time,
            gift_nifty       = excluded.gift_nifty,
            gift_nifty_chg   = excluded.gift_nifty_chg,
            gift_nifty_pct   = excluded.gift_nifty_pct,
            dj_futures       = excluded.dj_futures,
            dj_futures_pct   = excluded.dj_futures_pct,
            hang_seng_pct    = excluded.hang_seng_pct,
            nikkei_pct       = excluded.nikkei_pct,
            nasdaq_pct       = excluded.nasdaq_pct,
            asia_sentiment   = excluded.asia_sentiment,
            global_risk_score= excluded.global_risk_score,
            fetched_at       = excluded.fetched_at
    """), (
        snapshot_date, snapshot_time,
        gift_nifty, gift_nifty_chg, gift_nifty_pct,
        dj_futures, dj_futures_pct,
        hang_seng_pct, nikkei_pct, nasdaq_pct,
        asia_sentiment, global_risk_score,
        now.isoformat(),
    ))
    con.commit()

    # ── Write to macro_asset_prices for ml_ensemble join ────────────────────
    macro_rows = [
        ("GIFT_NIFTY_CHG_PCT", snapshot_date, gift_nifty_pct),
        ("ASIA_SENTIMENT",     snapshot_date, asia_sentiment),
        ("GLOBAL_RISK_SCORE",  snapshot_date, global_risk_score),
    ]
    for asset_name, date, close in macro_rows:
        if close is None:
            continue
        cur.execute(translate("""
            INSERT INTO macro_asset_prices (symbol, date, close)
            VALUES (?, ?, ?)
            ON CONFLICT(symbol, date) DO UPDATE SET close = excluded.close
        """), (asset_name, date, close))
    con.commit()

    # ── NSE per-stock IEP pre-open data ─────────────────────────────────────
    fetch_nse_preopen(con, now=now)

    con.close()

    # ── Console summary ─────────────────────────────────────────────────────
    gift_str = (
        f"{gift_nifty:,.1f} ({gift_nifty_pct:+.2f}%)"
        if gift_nifty is not None and gift_nifty_pct is not None
        else "N/A"
    )
    asia_str  = f"{asia_sentiment:+.2f}%"  if asia_sentiment    is not None else "N/A"
    risk_str  = f"{global_risk_score:+.2f}" if global_risk_score is not None else "N/A"
    print(f"[PreOpen] GIFT Nifty: {gift_str} | Asia: {asia_str} | Risk score: {risk_str}")


if __name__ == "__main__":
    run()
