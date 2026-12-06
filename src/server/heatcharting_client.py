#!/usr/bin/env python3
"""HeatCharting India (/app/in/*) SSE stream and orderflow-history client.

Requires a valid HeatCharting session cookie supplied via the
``HEATCHARTING_COOKIE`` environment variable (either ``hc_sess=<token>`` or
the raw token value). Never hardcode or commit session cookies.

Endpoints used:
  - GET  /app/auth/me          -> verify session & plan status
  - GET  /app/in/history       -> OHLCV + buy-volume (``bv``) + OI bars
  - GET  /app/in/stream        -> SSE stream (emits ``hello`` with ``cid``)
  - POST /app/in/subs          -> subscribe ``cid`` to ``q`` (quotes), ``d`` (depth), ``w`` (watchlist/flow)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

BASE_URL = "https://heatcharting.com"
AUTH_RETRY_SEC = 300
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STOCKLIST = REPO_ROOT / "scripts" / "stocklist.json"


class HeatChartingError(RuntimeError):
    """Base error for HeatCharting client failures."""


class HeatChartingAuthError(HeatChartingError):
    """Raised when HEATCHARTING_COOKIE is missing, expired, or rejected (401/403)."""


def _normalize_cookie(raw: str) -> str:
    val = raw.strip().strip('"').strip("'")
    if not val:
        raise HeatChartingAuthError("HEATCHARTING_COOKIE is empty.")
    if "=" not in val:
        return f"hc_sess={val}"
    return val


def load_cookie_from_env(env_path: Path | None = None, prefer_file: bool = False) -> str:
    """Read HEATCHARTING_COOKIE from os.environ, falling back to repo .env if present. `prefer_file`
    reads .env first: a cookie refreshed there (scripts/heatcharting_auth_sync.ts) must win over the
    stale value a long-running process inherited at spawn."""
    if os.environ.get("HEATCHARTING_COOKIE") and not prefer_file:
        return _normalize_cookie(os.environ["HEATCHARTING_COOKIE"])

    candidate = env_path or (REPO_ROOT / ".env")
    if candidate.is_file():
        for line in candidate.read_text(encoding="utf-8", errors="ignore").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, _, val = stripped.partition("=")
            if key.strip() == "HEATCHARTING_COOKIE" and val.strip():
                return _normalize_cookie(val)

    if os.environ.get("HEATCHARTING_COOKIE"):
        return _normalize_cookie(os.environ["HEATCHARTING_COOKIE"])
    raise HeatChartingAuthError(
        "HEATCHARTING_COOKIE is not set. Add HEATCHARTING_COOKIE=hc_sess=... to .env or the environment."
    )


def load_scripcode_map(stocklist_path: Path = DEFAULT_STOCKLIST) -> dict[str, str]:
    """Load uppercase NSE symbol -> BSE scripcode string from scripts/stocklist.json."""
    if not stocklist_path.is_file():
        return {}
    rows = json.loads(stocklist_path.read_text(encoding="utf-8-sig"))
    out: dict[str, str] = {}
    for row in rows:
        sym = str(row.get("symbol") or "").strip().upper()
        scrip = row.get("scripcode")
        if sym and isinstance(scrip, (int, str)) and str(scrip).strip().isdigit() and int(scrip) > 0:
            out[sym] = str(int(scrip))
    return out


def to_heatcharting_sym(
    symbol: str,
    exchange: str = "NSE_EQ",
    scripcode_map: dict[str, str] | None = None,
    nse_id_map: dict[str, str] | None = None,
) -> str:
    """Convert an NSE ticker or BSE scripcode into a HeatCharting instrument key."""
    raw = symbol.strip()
    if not raw:
        raise ValueError("symbol must be non-empty")
    if raw.upper().startswith("IN:"):
        return raw

    ex = exchange.strip().upper()
    if ex == "NSE_EQ":
        if raw.isdigit():
            return f"IN:NSE_EQ:{raw}"
        if nse_id_map and raw.upper() in nse_id_map:
            return f"IN:NSE_EQ:{nse_id_map[raw.upper()]}"
        raise ValueError(
            f"No HeatCharting NSE_EQ security ID found for {raw!r}; pass IN:NSE_EQ:<id> or load_nse_id_map()"
        )
    if ex == "BSE_EQ":
        if raw.isdigit():
            return f"IN:BSE_EQ:{raw}"
        mapping = scripcode_map if scripcode_map is not None else load_scripcode_map()
        scrip = mapping.get(raw.upper())
        if not scrip:
            raise ValueError(f"No BSE scripcode found in stocklist.json for symbol {raw!r}")
        return f"IN:BSE_EQ:{scrip}"
    raise ValueError(f"Unsupported exchange {exchange!r}; expected 'NSE_EQ' or 'BSE_EQ'")


def _positive_levels(levels: object) -> list[tuple[float, float]]:
    if not isinstance(levels, list):
        return []
    out: list[tuple[float, float]] = []
    for item in levels:
        if not isinstance(item, (list, tuple)) or len(item) < 2:
            continue
        p, q = item[0], item[1]
        if isinstance(p, (int, float)) and isinstance(q, (int, float)) and p > 0 and q > 0:
            out.append((float(p), float(q)))
    return out


def _imbalance(bid_qty: float, ask_qty: float) -> float | None:
    total = bid_qty + ask_qty
    if total <= 0:
        return None
    return (bid_qty - ask_qty) / total


def parse_depth_event(event: dict, observed_at: datetime | None = None) -> dict | None:
    """Parse a HeatCharting SSE ``d`` (200-level) or ``d5`` (5-level) depth event."""
    kind = event.get("k")
    if kind not in ("d", "d5"):
        return None
    hc_sym = event.get("s") or event.get("sym")
    if not isinstance(hc_sym, str) or not hc_sym:
        return None

    bids = _positive_levels(event.get("bids"))
    asks = _positive_levels(event.get("asks"))
    if not bids and not asks:
        return None

    best_bid = max((p for p, _ in bids), default=None)
    best_ask = min((p for p, _ in asks), default=None)
    mid = (best_bid + best_ask) / 2.0 if (best_bid is not None and best_ask is not None) else None
    spread = (best_ask - best_bid) if (best_bid is not None and best_ask is not None) else None
    spread_bps = (spread / mid * 10_000.0) if (spread is not None and mid and mid > 0) else None

    top5_bid = sum(q for _, q in bids[:5])
    top5_ask = sum(q for _, q in asks[:5])
    total_bid = sum(q for _, q in bids)
    total_ask = sum(q for _, q in asks)
    ts = observed_at or datetime.now(timezone.utc)

    return {
        "k": kind,
        "hc_sym": hc_sym,
        "observed_at": ts.isoformat(),
        "best_bid": best_bid,
        "best_ask": best_ask,
        "mid_price": mid,
        "spread": spread,
        "spread_bps": spread_bps,
        "bid_levels": len(bids),
        "ask_levels": len(asks),
        "top5_bid_qty": top5_bid,
        "top5_ask_qty": top5_ask,
        "top5_imbalance": _imbalance(top5_bid, top5_ask),
        "total_bid_qty": total_bid,
        "total_ask_qty": total_ask,
        "total_imbalance": _imbalance(total_bid, total_ask),
        "bids": [[p, q] for p, q in bids],
        "asks": [[p, q] for p, q in asks],
    }


def parse_quote_event(event: dict) -> dict | None:
    """Parse a HeatCharting SSE ``q`` (live quote/LTP) event."""
    if event.get("k") != "q":
        return None
    hc_sym = event.get("s") or event.get("sym")
    if not isinstance(hc_sym, str) or not hc_sym:
        return None
    ltp = event.get("ltp") or event.get("p") or event.get("last_price") or event.get("c")
    return {
        "k": "q",
        "hc_sym": hc_sym,
        "ltp": float(ltp) if isinstance(ltp, (int, float)) and ltp > 0 else None,
        "volume": event.get("v") if isinstance(event.get("v"), (int, float)) else None,
        "oi": event.get("oi") if isinstance(event.get("oi"), (int, float)) else None,
        "ts": event.get("t") or event.get("ts"),
    }


def parse_trade_event(event: dict) -> dict | None:
    """Parse a HeatCharting SSE ``t`` (trade/tick print) event."""
    if event.get("k") != "t":
        return None
    hc_sym = event.get("s") or event.get("sym")
    if not isinstance(hc_sym, str) or not hc_sym:
        return None
    price = event.get("p") or event.get("price")
    qty = event.get("q") or event.get("qty") or event.get("v")
    return {
        "k": "t",
        "hc_sym": hc_sym,
        "price": float(price) if isinstance(price, (int, float)) and price > 0 else None,
        "qty": float(qty) if isinstance(qty, (int, float)) and qty > 0 else None,
        "side": event.get("side") or event.get("dir"),
        "ts": event.get("t") or event.get("ts"),
    }


def parse_option_chain(payload: dict, observed_at: datetime | None = None) -> list[dict]:
    """Flatten /app/in/chain response rows into strike-level CE/PE records."""
    rows = payload.get("rows")
    if not isinstance(rows, list):
        return []
    underlying = payload.get("underlying")
    expiry = payload.get("expiry")
    spot = payload.get("spot")
    ts = (observed_at or datetime.now(timezone.utc)).isoformat()
    out: list[dict] = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("k"), (int, float)):
            continue
        ce = row.get("ce") if isinstance(row.get("ce"), dict) else {}
        pe = row.get("pe") if isinstance(row.get("pe"), dict) else {}
        out.append({
            "underlying": underlying,
            "expiry": expiry,
            "observed_at": ts,
            "spot": float(spot) if isinstance(spot, (int, float)) and spot > 0 else None,
            "strike": float(row["k"]),
            "ce_security_id": ce.get("security_id"),
            "ce_last_price": ce.get("last_price"),
            "ce_oi": ce.get("oi"),
            "ce_volume": ce.get("volume"),
            "ce_iv": ce.get("implied_volatility"),
            "ce_bid": ce.get("top_bid_price"),
            "ce_ask": ce.get("top_ask_price"),
            "pe_security_id": pe.get("security_id"),
            "pe_last_price": pe.get("last_price"),
            "pe_oi": pe.get("oi"),
            "pe_volume": pe.get("volume"),
            "pe_iv": pe.get("implied_volatility"),
            "pe_bid": pe.get("top_bid_price"),
            "pe_ask": pe.get("top_ask_price"),
        })
    return out


def parse_history_bars(payload: dict) -> list[dict]:
    """Normalize /app/in/history bars and compute sell_volume & orderflow_delta from buy volume (bv)."""
    bars = payload.get("bars")
    if not isinstance(bars, list):
        return []
    out: list[dict] = []
    for b in bars:
        if not isinstance(b, dict):
            continue
        v = b.get("v")
        bv = b.get("bv")
        sell_vol = None
        delta = None
        if isinstance(v, (int, float)) and isinstance(bv, (int, float)):
            sell_vol = max(0.0, float(v) - float(bv))
            delta = 2.0 * float(bv) - float(v)
        out.append({
            "t": b.get("t"),
            "o": b.get("o"),
            "h": b.get("h"),
            "l": b.get("l"),
            "c": b.get("c"),
            "v": v,
            "bv": bv,
            "sell_volume": sell_vol,
            "orderflow_delta": delta,
            "oi": b.get("oi"),
        })
    return out


class HeatChartingClient:
    """HTTP + SSE client for HeatCharting India endpoints."""

    def __init__(
        self,
        cookie: str | None = None,
        base_url: str = BASE_URL,
        timeout_sec: float = 15.0,
    ) -> None:
        self.cookie = _normalize_cookie(cookie) if cookie else load_cookie_from_env()
        self.base_url = base_url.rstrip("/")
        self.timeout_sec = timeout_sec

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {
            "Cookie": self.cookie,
            "Referer": f"{self.base_url}/chart/IN:NSE_EQ:HDFCBANK",
            "User-Agent": "Mozilla/5.0",
        }
        if extra:
            headers.update(extra)
        return headers

    def _request_json(
        self,
        path: str,
        method: str = "GET",
        body: dict | None = None,
    ) -> dict:
        url = f"{self.base_url}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        extra = {"Content-Type": "application/json"} if body is not None else None
        req = urllib.request.Request(url, data=data, headers=self._headers(extra), method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise HeatChartingAuthError(
                    f"HeatCharting rejected session cookie ({exc.code}) on {path}"
                ) from exc
            raise HeatChartingError(f"HTTP {exc.code} on {path}") from exc
        except urllib.error.URLError as exc:
            raise HeatChartingError(f"Network error on {path}: {exc.reason}") from exc

    def check_auth(self) -> dict:
        """Verify the session cookie against /app/auth/me."""
        return self._request_json("/app/auth/me")

    def fetch_nifty50(self) -> list[dict]:
        """Fetch Nifty 50 instrument metadata including IN:NSE_EQ:<id> keys."""
        raw = self._request_json("/app/in/nifty50")
        syms = raw.get("symbols")
        return syms if isinstance(syms, list) else []

    def load_nse_id_map(self) -> dict[str, str]:
        """Build uppercase NSE symbol -> HeatCharting numeric security ID map from /app/in/nifty50."""
        out: dict[str, str] = {}
        for item in self.fetch_nifty50():
            sym = str(item.get("sym") or "").strip().upper()
            sec_id = str(item.get("id") or "").strip()
            if sym and sec_id.isdigit():
                out[sym] = sec_id
        return out

    def fetch_meta(self, syms: list[str]) -> dict:
        """Fetch instrument metadata for one or more HeatCharting keys (e.g. IN:NSE_EQ:383)."""
        qs = urllib.parse.urlencode({"syms": ",".join(syms)})
        return self._request_json(f"/app/in/meta?{qs}")

    def fetch_expiries(self, underlying: str = "NIFTY") -> list[str]:
        """Fetch available F&O expiry dates for an underlying."""
        qs = urllib.parse.urlencode({"u": underlying})
        raw = self._request_json(f"/app/in/expiries?{qs}")
        exps = raw.get("expiries")
        return exps if isinstance(exps, list) else []

    def fetch_option_chain(self, underlying: str = "NIFTY", expiry: str | None = None) -> dict:
        """Fetch live option chain snapshot for an underlying (and optional YYYY-MM-DD expiry)."""
        params = {"u": underlying}
        if expiry:
            params["expiry"] = expiry
        qs = urllib.parse.urlencode(params)
        raw = self._request_json(f"/app/in/chain?{qs}")
        return {
            "underlying": raw.get("underlying") or underlying,
            "expiry": raw.get("expiry") or expiry,
            "spot": raw.get("spot"),
            "rows": parse_option_chain(raw),
        }

    def fetch_history(self, sym: str, interval_ms: int = 300_000, want: int = 50) -> dict:
        """Fetch historical OHLCV + buy-volume (bv) + OI bars for one instrument."""
        qs = urllib.parse.urlencode({"sym": sym, "ms": interval_ms, "want": want})
        raw = self._request_json(f"/app/in/history?{qs}")
        return {
            "sym": sym,
            "provider": raw.get("provider"),
            "bars": parse_history_bars(raw),
        }

    def subscribe(
        self,
        cid: int,
        q: list[str] | None = None,
        d: list[str] | None = None,
        w: list[str] | None = None,
    ) -> dict:
        """Subscribe an active SSE connection cid to quote (q), depth (d), or watchlist (w) feeds."""
        return self._request_json(
            "/app/in/subs",
            method="POST",
            body={"cid": cid, "q": q or [], "d": d or [], "w": w or []},
        )

    def stream_events(
        self,
        q: list[str] | None = None,
        d: list[str] | None = None,
        w: list[str] | None = None,
        duration_sec: float | None = None,
        max_events: int | None = None,
        read_timeout_sec: float = 5.0,
    ) -> Iterator[dict]:
        """Connect to /app/in/stream, subscribe on hello, and yield parsed SSE JSON payloads."""
        url = f"{self.base_url}/app/in/stream"
        req = urllib.request.Request(
            url,
            headers=self._headers({"Accept": "text/event-stream", "Cache-Control": "no-cache"}),
            method="GET",
        )
        start = time.monotonic()
        emitted = 0
        subscribed = False

        timeout = duration_sec if duration_sec is not None else read_timeout_sec
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                while True:
                    if duration_sec is not None and (time.monotonic() - start) >= duration_sec:
                        break
                    if max_events is not None and emitted >= max_events:
                        break
                    try:
                        raw_line = resp.readline()
                    except (TimeoutError, OSError):
                        break
                    if not raw_line:
                        break
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line.startswith("data:"):
                        continue
                    payload_str = line[5:].strip()
                    if not payload_str:
                        continue
                    try:
                        event = json.loads(payload_str)
                    except ValueError:
                        continue   # one malformed line must not end the stream
                    if not subscribed and event.get("k") == "hello" and event.get("cid") is not None:
                        if q or d or w:
                            self.subscribe(int(event["cid"]), q=q, d=d, w=w)
                        subscribed = True
                    emitted += 1
                    yield event
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise HeatChartingAuthError(
                    f"HeatCharting rejected session cookie ({exc.code}) on /app/in/stream"
                ) from exc
            raise HeatChartingError(f"HTTP {exc.code} on /app/in/stream") from exc
        except (urllib.error.URLError, OSError) as exc:
            raise HeatChartingError(f"network error on /app/in/stream: {exc}") from exc


def ensure_heatcharting_schema(conn) -> None:
    """Create PostgreSQL tables for HeatCharting depth snapshots and option chain if absent."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS heatcharting_depth_snapshots (
            symbol          TEXT NOT NULL,
            hc_sym          TEXT NOT NULL,
            observed_at     TIMESTAMPTZ NOT NULL,
            best_bid        DOUBLE PRECISION,
            best_ask        DOUBLE PRECISION,
            mid_price       DOUBLE PRECISION,
            spread_bps      DOUBLE PRECISION,
            bid_levels      INTEGER,
            ask_levels      INTEGER,
            top5_bid_qty    DOUBLE PRECISION,
            top5_ask_qty    DOUBLE PRECISION,
            top5_imbalance  DOUBLE PRECISION,
            total_bid_qty   DOUBLE PRECISION,
            total_ask_qty   DOUBLE PRECISION,
            total_imbalance DOUBLE PRECISION,
            bids_json       JSONB,
            asks_json       JSONB,
            PRIMARY KEY (hc_sym, observed_at)
        )""")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS heatcharting_option_chain (
            underlying      TEXT NOT NULL,
            expiry          DATE NOT NULL,
            observed_at     TIMESTAMPTZ NOT NULL,
            strike          DOUBLE PRECISION NOT NULL,
            spot            DOUBLE PRECISION,
            ce_last_price   DOUBLE PRECISION,
            ce_oi           DOUBLE PRECISION,
            ce_volume       DOUBLE PRECISION,
            ce_iv           DOUBLE PRECISION,
            ce_bid          DOUBLE PRECISION,
            ce_ask          DOUBLE PRECISION,
            pe_last_price   DOUBLE PRECISION,
            pe_oi           DOUBLE PRECISION,
            pe_volume       DOUBLE PRECISION,
            pe_iv           DOUBLE PRECISION,
            pe_bid          DOUBLE PRECISION,
            pe_ask          DOUBLE PRECISION,
            PRIMARY KEY (underlying, expiry, observed_at, strike)
        )""")
    conn.commit()


def save_depth_snapshots(conn, snapshots: list[dict], symbol_map: dict[str, str] | None = None) -> int:
    """Persist parsed depth snapshots to heatcharting_depth_snapshots."""
    if not snapshots:
        return 0
    ensure_heatcharting_schema(conn)
    sql = """
        INSERT INTO heatcharting_depth_snapshots (
            symbol, hc_sym, observed_at, best_bid, best_ask, mid_price, spread_bps,
            bid_levels, ask_levels, top5_bid_qty, top5_ask_qty, top5_imbalance,
            total_bid_qty, total_ask_qty, total_imbalance, bids_json, asks_json
        ) VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CAST(? AS JSONB), CAST(? AS JSONB)
        )
        ON CONFLICT (hc_sym, observed_at) DO NOTHING
    """
    written = 0
    for s in snapshots:
        hc_sym = s["hc_sym"]
        sym = (symbol_map or {}).get(hc_sym)
        if not sym:
            continue   # never store HeatCharting's numeric id as the symbol
        conn.execute(sql, [
            sym, hc_sym, s["observed_at"], s["best_bid"], s["best_ask"], s["mid_price"],
            s["spread_bps"], s["bid_levels"], s["ask_levels"], s["top5_bid_qty"],
            s["top5_ask_qty"], s["top5_imbalance"], s["total_bid_qty"], s["total_ask_qty"],
            s["total_imbalance"], json.dumps(s["bids"]), json.dumps(s["asks"]),
        ])
        written += 1
    conn.commit()
    return written


def save_option_chain(conn, rows: list[dict]) -> int:
    """Persist flattened option chain rows to heatcharting_option_chain."""
    if not rows:
        return 0
    ensure_heatcharting_schema(conn)
    sql = """
        INSERT INTO heatcharting_option_chain (
            underlying, expiry, observed_at, strike, spot,
            ce_last_price, ce_oi, ce_volume, ce_iv, ce_bid, ce_ask,
            pe_last_price, pe_oi, pe_volume, pe_iv, pe_bid, pe_ask
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (underlying, expiry, observed_at, strike) DO NOTHING
    """
    written = 0
    for r in rows:
        if not r.get("underlying") or not r.get("expiry"):
            continue
        conn.execute(sql, [
            r["underlying"], r["expiry"], r["observed_at"], r["strike"], r["spot"],
            r["ce_last_price"], r["ce_oi"], r["ce_volume"], r["ce_iv"], r["ce_bid"], r["ce_ask"],
            r["pe_last_price"], r["pe_oi"], r["pe_volume"], r["pe_iv"], r["pe_bid"], r["pe_ask"],
        ])
        written += 1
    conn.commit()
    return written


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="HeatCharting India SSE + orderflow history client")
    p.add_argument("--check-auth", action="store_true", help="Check /app/auth/me and exit")
    p.add_argument("--history", action="store_true", help="Fetch /app/in/history bars")
    p.add_argument("--stream", action="store_true", help="Connect to /app/in/stream SSE")
    p.add_argument("--chain", action="store_true", help="Fetch /app/in/chain option chain snapshot")
    p.add_argument("--underlying", default="NIFTY", help="Option chain underlying (default NIFTY)")
    p.add_argument("--expiry", default=None, help="Option chain expiry YYYY-MM-DD")
    p.add_argument("--symbols", nargs="+", default=["HDFCBANK"], help="NSE symbols, BSE scripcodes, or IN:... keys")
    p.add_argument("--nifty50", action="store_true", help="Subscribe/fetch all Nifty 50 constituents via /app/in/nifty50")
    p.add_argument("--exchange", default="NSE_EQ", choices=["NSE_EQ", "BSE_EQ"])
    p.add_argument("--ms", type=int, default=300_000, help="Bar interval in ms (default 300000 = 5m)")
    p.add_argument("--want", type=int, default=5, help="Number of history bars to request")
    p.add_argument("--duration", type=float, default=None, help="SSE capture window in seconds (omit for continuous reconnect)")
    p.add_argument("--persist", action="store_true", help="Persist depth snapshots / option chain to Postgres")
    return p


def _resolve_symbols(
    client: HeatChartingClient,
    symbols: list[str],
    exchange: str,
    nifty50: bool = False,
) -> tuple[list[str], dict[str, str]]:
    if nifty50:
        nse_map = client.load_nse_id_map()
        keys = [f"IN:NSE_EQ:{sec_id}" for sec_id in nse_map.values()]
        reverse_map = {f"IN:NSE_EQ:{sec_id}": sym for sym, sec_id in nse_map.items()}
        return keys, reverse_map

    need_nse = exchange == "NSE_EQ" and any(not s.upper().startswith("IN:") and not s.isdigit() for s in symbols)
    nse_map = client.load_nse_id_map() if need_nse else None
    scrip_map = load_scripcode_map() if exchange == "BSE_EQ" else None
    keys: list[str] = []
    reverse_map: dict[str, str] = {}
    for s in symbols:
        hc_sym = to_heatcharting_sym(s, exchange, scripcode_map=scrip_map, nse_id_map=nse_map)
        keys.append(hc_sym)
        if not s.upper().startswith("IN:"):
            reverse_map[hc_sym] = s.upper()
    return keys, reverse_map


def _emit_stream_once(
    client: HeatChartingClient,
    keys: list[str],
    reverse_map: dict[str, str],
    duration_sec: float | None,
    persist: bool,
) -> None:
    depth_batch: list[dict] = []
    read_timeout = 2.0 if duration_sec is not None else 60.0
    for ev in client.stream_events(q=keys, d=keys, duration_sec=duration_sec, read_timeout_sec=read_timeout):
        parsed = parse_depth_event(ev) or parse_quote_event(ev) or parse_trade_event(ev) or ev
        if parsed is ev and ev.get("k") in ("d", "d5"):
            continue   # an empty book has no hc_sym key and nothing to store
        if parsed.get("k") in ("d", "d5"):
            depth_batch.append(parsed)
            summary = {k: v for k, v in parsed.items() if k not in ("bids", "asks")}
            if parsed["hc_sym"] in reverse_map:
                summary["symbol"] = reverse_map[parsed["hc_sym"]]
            print(json.dumps(summary), flush=True)
        else:
            if parsed.get("hc_sym") in reverse_map:
                parsed = {**parsed, "symbol": reverse_map[parsed["hc_sym"]]}
            print(json.dumps(parsed), flush=True)
    if persist and depth_batch:
        from db_compat import connect
        with connect() as conn:
            written = save_depth_snapshots(conn, depth_batch, symbol_map=reverse_map)
            print(json.dumps({"persisted_depth_snapshots": written}), flush=True)


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    client = HeatChartingClient()

    if args.check_auth or (not args.history and not args.stream and not args.chain):
        me = client.check_auth()
        user = me.get("user") or {}
        print(json.dumps({
            "handle": user.get("handle"),
            "plan": user.get("plan"),
        }))

    if args.history:
        keys, _ = _resolve_symbols(client, args.symbols, args.exchange, nifty50=args.nifty50)
        for hc_sym in keys:
            res = client.fetch_history(hc_sym, interval_ms=args.ms, want=args.want)
            print(json.dumps(res))

    if args.chain:
        chain = client.fetch_option_chain(args.underlying, expiry=args.expiry)
        print(json.dumps({
            "underlying": chain["underlying"],
            "expiry": chain["expiry"],
            "spot": chain["spot"],
            "strikes": len(chain["rows"]),
            "sample": chain["rows"][:2],
        }))
        if args.persist and chain["rows"]:
            from db_compat import connect
            with connect() as conn:
                written = save_option_chain(conn, chain["rows"])
                print(json.dumps({"persisted_chain_rows": written}))

    if args.stream:
        keys, reverse_map = _resolve_symbols(client, args.symbols, args.exchange, nifty50=args.nifty50)
        if args.duration is not None:
            _emit_stream_once(client, keys, reverse_map, args.duration, args.persist)
        else:
            backoff = 2.0
            while True:
                try:
                    _emit_stream_once(client, keys, reverse_map, None, args.persist)
                    backoff = 2.0
                except HeatChartingAuthError as exc:
                    # Wait for a refreshed cookie in .env instead of exiting: the sync script writes it
                    # there and no server restart is needed.
                    print(f"[HEATCHARTING] Auth error: {exc}; waiting {AUTH_RETRY_SEC}s for a refreshed cookie",
                          file=sys.stderr, flush=True)
                    time.sleep(AUTH_RETRY_SEC)
                    try:
                        client.cookie = load_cookie_from_env(prefer_file=True)
                    except HeatChartingAuthError:
                        pass
                    continue
                except HeatChartingError as exc:
                    print(f"[HEATCHARTING] Stream error ({exc}); reconnecting in {backoff:.0f}s", file=sys.stderr, flush=True)
                time.sleep(backoff)
                backoff = min(backoff * 2.0, 30.0)

    return 0


if __name__ == "__main__":
    sys.exit(main())
