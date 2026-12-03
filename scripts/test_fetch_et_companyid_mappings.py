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
