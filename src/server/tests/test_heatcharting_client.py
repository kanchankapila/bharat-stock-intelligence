"""Unit tests for src/server/heatcharting_client.py."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import heatcharting_client as hc  # noqa: E402


def test_load_cookie_from_env_normalizes_bare_token(monkeypatch):
    monkeypatch.setenv("HEATCHARTING_COOKIE", "abc123token")
    assert hc.load_cookie_from_env() == "hc_sess=abc123token"


def test_load_cookie_from_env_preserves_full_cookie(monkeypatch):
    monkeypatch.setenv("HEATCHARTING_COOKIE", "hc_sess=abc123token; other=1")
    assert hc.load_cookie_from_env() == "hc_sess=abc123token; other=1"


def test_load_cookie_missing_raises(monkeypatch, tmp_path):
    monkeypatch.delenv("HEATCHARTING_COOKIE", raising=False)
    with pytest.raises(hc.HeatChartingAuthError):
        hc.load_cookie_from_env(env_path=tmp_path / "missing.env")


def test_to_heatcharting_sym_resolves_nse_and_bse():
    smap = {"HDFCBANK": "500180"}
    nse_map = {"HDFCBANK": "1333", "BEL": "383"}
    assert hc.to_heatcharting_sym("hdfcbank", "NSE_EQ", nse_id_map=nse_map) == "IN:NSE_EQ:1333"
    assert hc.to_heatcharting_sym("383", "NSE_EQ") == "IN:NSE_EQ:383"
    assert hc.to_heatcharting_sym("500180", "BSE_EQ") == "IN:BSE_EQ:500180"
    assert hc.to_heatcharting_sym("HDFCBANK", "BSE_EQ", smap) == "IN:BSE_EQ:500180"
    assert hc.to_heatcharting_sym("IN:BSE_EQ:500049", "NSE_EQ") == "IN:BSE_EQ:500049"
    with pytest.raises(ValueError):
        hc.to_heatcharting_sym("UNKNOWN", "BSE_EQ", smap)
    with pytest.raises(ValueError):
        hc.to_heatcharting_sym("UNKNOWN", "NSE_EQ", nse_id_map=nse_map)


def test_parse_depth_event_computes_spread_and_imbalance():
    ev = {
        "k": "d",
        "s": "IN:NSE_EQ:383",
        "bids": [[419.15, 100], [419.10, 200]],
        "asks": [[419.25, 50], [419.30, 50]],
    }
    parsed = hc.parse_depth_event(ev)
    assert parsed is not None
    assert parsed["best_bid"] == pytest.approx(419.15)
    assert parsed["best_ask"] == pytest.approx(419.25)
    assert parsed["mid_price"] == pytest.approx(419.20)
    assert parsed["spread"] == pytest.approx(0.10)
    assert parsed["bid_levels"] == 2
    assert parsed["ask_levels"] == 2
    assert parsed["top5_bid_qty"] == pytest.approx(300.0)
    assert parsed["top5_ask_qty"] == pytest.approx(100.0)
    assert parsed["top5_imbalance"] == pytest.approx(0.5)


def test_parse_quote_and_trade_events():
    q = hc.parse_quote_event({"k": "q", "s": "IN:NSE_EQ:1333", "ltp": 865.3, "v": 1200})
    assert q is not None and q["ltp"] == pytest.approx(865.3) and q["volume"] == 1200
    t = hc.parse_trade_event({"k": "t", "s": "IN:NSE_EQ:1333", "p": 865.35, "q": 25, "side": "B"})
    assert t is not None and t["price"] == pytest.approx(865.35) and t["qty"] == pytest.approx(25.0)
    assert hc.parse_quote_event({"k": "d"}) is None


def test_parse_option_chain_flattens_strikes():
    payload = {
        "underlying": "NIFTY",
        "expiry": "2026-12-08",
        "spot": 25716.7,
        "rows": [{
            "k": 25700,
            "ce": {"security_id": "1", "last_price": 120.5, "oi": 5000, "volume": 1000, "implied_volatility": 14.2, "top_bid_price": 120.0, "top_ask_price": 121.0},
            "pe": {"security_id": "2", "last_price": 98.0, "oi": 4500, "volume": 900, "implied_volatility": 14.8, "top_bid_price": 97.5, "top_ask_price": 98.5},
        }],
    }
    rows = hc.parse_option_chain(payload)
    assert len(rows) == 1
    assert rows[0]["strike"] == 25700.0
    assert rows[0]["ce_last_price"] == 120.5
    assert rows[0]["pe_oi"] == 4500


class _FakeConn:
    def __init__(self):
        self.executed = []
        self.commits = 0

    def execute(self, sql, params=None):
        self.executed.append((sql, params))

    def commit(self):
        self.commits += 1


def test_save_depth_and_option_chain_persist_rows():
    conn = _FakeConn()
    snap = hc.parse_depth_event({"k": "d", "s": "IN:NSE_EQ:383", "bids": [[419.15, 10]], "asks": [[419.25, 20]]})
    assert hc.save_depth_snapshots(conn, [snap], symbol_map={"IN:NSE_EQ:383": "BEL"}) == 1

    chain_rows = hc.parse_option_chain({
        "underlying": "NIFTY", "expiry": "2026-12-08", "spot": 25716.7,
        "rows": [{"k": 25700, "ce": {"last_price": 100}, "pe": {"last_price": 90}}],
    })
    assert hc.save_option_chain(conn, chain_rows) == 1
    assert conn.commits >= 2


def test_parse_history_bars_computes_orderflow_delta():
    payload = {
        "provider": "dhan",
        "bars": [
            {"t": 1796290200000, "o": 861.4, "h": 862.75, "l": 861.4, "c": 862.75, "v": 1000, "bv": 650, "oi": 0},
            {"t": 1796290500000, "o": 862.5, "h": 862.6, "l": 861.65, "c": 862.5, "v": 500, "oi": 0},
        ],
    }
    bars = hc.parse_history_bars(payload)
    assert len(bars) == 2
    assert bars[0]["sell_volume"] == pytest.approx(350.0)
    assert bars[0]["orderflow_delta"] == pytest.approx(300.0)
    assert bars[1]["sell_volume"] is None
    assert bars[1]["orderflow_delta"] is None


class _FakeSSEResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_stream_events_subscribes_on_hello():
    sse_bytes = (
        b"retry: 6000\n\n"
        b'data: {"k":"hello","cid":364,"status":{"connected":true}}\n\n'
        b'data: {"k":"q","sym":"IN:BSE_EQ:500180","ltp":861.4}\n\n'
    )
    client = hc.HeatChartingClient(cookie="hc_sess=test")
    sub_calls = []

    def fake_subscribe(cid, q=None, d=None, w=None):
        sub_calls.append((cid, q, d, w))
        return {"ok": True}

    with patch("urllib.request.urlopen", return_value=_FakeSSEResp(sse_bytes)), \
         patch.object(client, "subscribe", side_effect=fake_subscribe):
        events = list(client.stream_events(q=["IN:BSE_EQ:500180"], d=["IN:BSE_EQ:500180"], max_events=2))

    assert len(events) == 2
    assert events[0]["cid"] == 364
    assert events[1]["ltp"] == 861.4
    assert sub_calls == [(364, ["IN:BSE_EQ:500180"], ["IN:BSE_EQ:500180"], None)]


# AF-20261204-05 review: a network blip or one malformed SSE line ended the stream process for good,
# quote/trade events went out keyed by HeatCharting's numeric id, and a refreshed cookie in .env was
# never seen because the stale process variable won.
def test_a_network_error_is_a_reconnectable_heatcharting_error():
    import urllib.error
    client = hc.HeatChartingClient(cookie="hc_sess=test")
    with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
        with pytest.raises(hc.HeatChartingError):
            list(client.stream_events(q=["IN:NSE_EQ:1333"]))


def test_a_malformed_sse_line_is_skipped_not_fatal():
    sse = b'data: {not json\n\ndata: {"k":"q","sym":"IN:NSE_EQ:1333","ltp":865.3}\n\n'
    client = hc.HeatChartingClient(cookie="hc_sess=test")
    with patch("urllib.request.urlopen", return_value=_FakeSSEResp(sse)):
        events = list(client.stream_events())
    assert [e.get("ltp") for e in events] == [865.3]


def test_quote_and_trade_events_carry_the_nse_symbol(capsys):
    client = hc.HeatChartingClient(cookie="hc_sess=test")
    evs = [{"k": "q", "sym": "IN:NSE_EQ:1333", "ltp": 865.3}, {"k": "t", "sym": "IN:NSE_EQ:1333", "p": 865.4, "q": 10}]
    with patch.object(client, "stream_events", return_value=iter(evs)):
        hc._emit_stream_once(client, ["IN:NSE_EQ:1333"], {"IN:NSE_EQ:1333": "HDFCBANK"}, 1.0, False)
    out = [json.loads(l) for l in capsys.readouterr().out.splitlines()]
    assert [o.get("symbol") for o in out] == ["HDFCBANK", "HDFCBANK"]


def test_a_depth_event_with_an_empty_book_does_not_end_the_stream(capsys):
    # AF-20261206-05: parse_depth_event returns None for a book with no positive levels, the raw
    # event fell through to the depth branch and `parsed["hc_sym"]` raised KeyError, so the stream
    # process exited and respawned every 30s (~1,080 times in one weekend).
    client = hc.HeatChartingClient(cookie="hc_sess=test")
    evs = [
        {"k": "d", "s": "IN:NSE_EQ:1333", "bids": [], "asks": []},
        {"k": "d5", "s": "IN:NSE_EQ:1333", "bids": [[0, 0]], "asks": [[0, 0]]},
        {"k": "d", "s": "IN:NSE_EQ:1333", "bids": [[100.0, 5]], "asks": [[100.1, 7]]},
    ]
    with patch.object(client, "stream_events", return_value=iter(evs)):
        hc._emit_stream_once(client, ["IN:NSE_EQ:1333"], {"IN:NSE_EQ:1333": "HDFCBANK"}, 1.0, False)
    out = [json.loads(l) for l in capsys.readouterr().out.splitlines()]
    assert [o.get("symbol") for o in out] == ["HDFCBANK"]
    assert out[0]["best_bid"] == 100.0


def test_an_unmapped_depth_snapshot_is_not_stored_under_the_provider_id():
    conn = _FakeConn()
    snap = hc.parse_depth_event({"k": "d", "s": "IN:NSE_EQ:383", "bids": [[419.15, 10]], "asks": [[419.25, 20]]})
    assert hc.save_depth_snapshots(conn, [snap], symbol_map={}) == 0
    assert not [s for s, _ in conn.executed if "INSERT" in s]


def test_reload_reads_the_refreshed_env_file_over_a_stale_process_variable(monkeypatch, tmp_path):
    monkeypatch.setenv("HEATCHARTING_COOKIE", "hc_sess=old")
    env = tmp_path / ".env"
    env.write_text("HEATCHARTING_COOKIE=hc_sess=new\n", encoding="utf-8")
    assert hc.load_cookie_from_env(env, prefer_file=True) == "hc_sess=new"
    assert hc.load_cookie_from_env(env) == "hc_sess=old"
