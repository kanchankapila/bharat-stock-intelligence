"""extra_endpoints_fetcher: a host that keeps timing out stops costing the other hosts' requests.

AF-20261210-10: on 2026-12-10 investsights.in timed out on TLS handshakes and reads for most of
the 18:50 IST run. Every investsights_score task held one of the 8 workers for its 20s timeout, so
the run hit its 30-minute kill and the other parsed endpoints (marketsmojo_header_info,
trading80_header_info, marketservices_shareholding, tapetide_score) refreshed ~700 of ~1,830 symbols.
"""
import os
import socket
import sys
import urllib.error

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import extra_endpoints_fetcher as eef  # noqa: E402

SLOW = "https://investsights.in/api/v2/stocks/{}/score"
OTHER = "https://www.marketsmojo.com/x/{}"


def _trip(breaker, n=eef.BREAKER_WINDOW):
    for i in range(n):
        breaker.record(SLOW.format(i), urllib.error.URLError(socket.timeout("handshake timed out")))


def test_sustained_timeouts_open_the_circuit_for_that_host_only():
    b = eef.HostBreaker()
    _trip(b)
    with pytest.raises(eef.HostCircuitOpen):
        b.check(SLOW.format("BEL"))
    b.check(OTHER.format("BEL"))  # another host is untouched


def test_http_errors_and_a_healthy_mix_do_not_open_it():
    b = eef.HostBreaker()
    for i in range(eef.BREAKER_WINDOW):
        b.record(SLOW.format(i), urllib.error.HTTPError(SLOW, 404, "nf", {}, None))
    b.check(SLOW.format("BEL"))
    b = eef.HostBreaker()
    for i in range(eef.BREAKER_WINDOW):
        b.record(SLOW.format(i), TimeoutError("read timed out") if i % 2 else None)
    b.check(SLOW.format("BEL"))


def test_fetch_url_fails_fast_once_open(monkeypatch):
    calls = []

    def urlopen(req, context=None, timeout=None):
        calls.append(req.full_url)
        raise urllib.error.URLError(socket.timeout("handshake timed out"))

    monkeypatch.setattr(eef, "_BREAKER", eef.HostBreaker())
    monkeypatch.setattr(eef.urllib.request, "urlopen", urlopen)
    for i in range(eef.BREAKER_WINDOW):
        with pytest.raises(urllib.error.URLError):
            eef.fetch_url(SLOW.format(i))
    with pytest.raises(eef.HostCircuitOpen):
        eef.fetch_url(SLOW.format("LAST"))
    assert len(calls) == eef.BREAKER_WINDOW
