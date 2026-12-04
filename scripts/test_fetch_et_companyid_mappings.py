"""AF-20261203-16: an ET companyid is accepted only when ET's own company page carries our ISIN.

The old matcher took a ticker-prefix hit or the only search result, which is the name-match
guess the provider-identifier rules forbid (bugs-data-layer.md, AF-20261118-06).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import fetch_et_companyid_mappings as et  # noqa: E402

INFY = {"assetId": "10960", "symbol": "INFYEQ", "companyType": "equity"}
INFY_ETF = {"assetId": "99999", "symbol": "INFYBEESEQ", "companyType": "equity"}
PAGES = {"10960": "INE009A01021", "99999": "INF000000001"}


def test_accepts_the_candidate_whose_page_carries_our_isin():
    assert et.pick_verified_companyid("INFY", "INE009A01021", [INFY], PAGES.get) == "10960"


def test_rejects_a_candidate_whose_page_carries_another_isin():
    assert et.pick_verified_companyid("INFY", "INE999X01011", [INFY], PAGES.get) is None


def test_skips_a_prefix_lookalike_and_takes_the_verified_one():
    assert et.pick_verified_companyid("INFY", "INE009A01021", [INFY_ETF, INFY], PAGES.get) == "10960"


def test_a_lone_unrelated_result_is_not_accepted():
    assert et.pick_verified_companyid("INFY", "INE009A01021", [INFY_ETF], PAGES.get) is None


def test_no_page_isin_means_no_match():
    assert et.pick_verified_companyid("INFY", "INE009A01021", [INFY], lambda _id: None) is None


def test_no_isin_on_our_side_means_no_match():
    assert et.pick_verified_companyid("INFY", "", [INFY], PAGES.get) is None


def test_a_blocked_page_is_not_read_as_no_match():
    """A 403/429 on the verification page must surface as blocked, never as not_found
    (the throttled-vs-empty class, bugs-jobs-runtime.md)."""
    def blocked(_id):
        raise et.VendorBlocked("HTTP 403")
    try:
        et.pick_verified_companyid("INFY", "INE009A01021", [INFY], blocked)
    except et.VendorBlocked:
        return
    raise AssertionError("a blocked verification page was swallowed")


class _Resp:
    def __init__(self, status, text=""):
        self.status_code, self.text = status, text


class _Session:
    def __init__(self, status):
        self.status = status

    def get(self, *a, **k):
        return _Resp(self.status)


def test_page_isin_raises_on_a_vendor_block():
    for status in (403, 429):
        try:
            et.page_isin("10960", _Session(status))
        except et.VendorBlocked:
            continue
        raise AssertionError(f"HTTP {status} read as no ISIN")


def test_resolver_stops_at_the_first_block():
    calls = []

    def fetch(sym):
        calls.append(sym)
        return {"status": "forbidden"} if sym == "B" else {"status": "not_found"}

    seen = []
    stopped = et.resolve_serial(["A", "B", "C"], fetch, lambda s, r: seen.append(s), pause=0)
    assert calls == ["A", "B"] and stopped == "B"


def test_resolver_runs_everything_when_nothing_is_blocked():
    calls = []
    stopped = et.resolve_serial(["A", "B"], lambda s: calls.append(s) or {"status": "success"},
                                lambda s, r: None, pause=0)
    assert calls == ["A", "B"] and stopped is None


class _Seq:
    """Search answers with one equity hit; the verification page is refused."""

    def get(self, url, *a, **k):
        if "fuzzy-search" in url:
            r = _Resp(200)
            r.json = lambda: {"companies": [INFY]}
            return r
        return _Resp(403)


def test_fetch_et_data_reports_a_blocked_page_as_forbidden():
    assert et.fetch_et_data("INFY", _Seq(), isin="INE009A01021")["status"] == "forbidden"


# --- final-review minors (2026-12-04) ---

def test_page_isin_reports_an_unavailable_page_distinctly():
    """A 5xx/3xx (or a dropped connection) is not 'no ISIN': the audit must not record it as a verdict."""
    for status in (500, 503, 302):
        try:
            et.page_isin("10960", _Session(status))
        except et.PageUnavailable:
            continue
        raise AssertionError(f"HTTP {status} read as no ISIN")


def test_picker_skips_an_unavailable_candidate_page():
    first = {"assetId": "77777", "symbol": "INFYEQ", "companyType": "equity"}   # checked first

    def flaky(cid):
        if cid == "77777":
            raise et.PageUnavailable("HTTP 503")
        return PAGES[cid]
    assert et.pick_verified_companyid("INFY", "INE009A01021", [first, INFY], flaky) == "10960"


def test_existing_verified_mappings_survive_a_rerun():
    rows = [{"symbol": "AAA", "isin": "INE000A01011", "companyid": ""},
            {"symbol": "BBB", "isin": "INE000B01011", "companyid": ""}]
    existing = {"AAA": {"symbol": "AAA", "companyid": "1", "isin": "INE000A01011"},   # verified, unmerged
                "BBB": {"symbol": "BBB", "companyid": "2"}}                           # old unverified guess
    kept = et.reusable_mappings(existing, rows)
    assert set(kept) == {"AAA"}


def test_audit_without_a_path_is_a_usage_error():
    import pytest
    with pytest.raises(SystemExit) as e:
        et.main(["--audit"])
    assert e.value.code == 2
