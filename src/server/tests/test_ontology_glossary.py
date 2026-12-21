"""The shared glossary: every term names real code and real catalog signals, and both lookups work."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ontology import cli, glossary  # noqa: E402


def test_every_term_resolves_to_code_signals_and_itself():
    assert glossary.validate() == []


def test_the_named_code_really_mentions_the_term():
    """A module that was refactored away from a concept must drop out of the glossary."""
    words = {"smc": "bos|fvg", "momentum_12_1": "ret_12m|momentum_12", "beta": "beta", "ic": r"rank_ic|\bic\b", "win_rate": "win",
             "risk_reward": "risk_reward|riskReward|target", "oi_buildup": "buildup", "oi_change": "oi_change", "oi": "oi|open_interest",
             "iv_skew": "skew", "vix": "vix", "mmi": "mmi|mood", "bollinger": "bollinger|bb_", "pcr": "pcr", "rrg": "rrg|rs_"}
    for t in glossary.load()["terms"]:
        pattern = words.get(t["id"]) or f"{t['match']}|{t['id']}"
        for m in t["modules"]:
            with open(os.path.join(glossary.ROOT, m), encoding="utf-8") as fh:
                assert re.search(pattern, fh.read(), re.I), (t["id"], m)


def test_labels_pick_the_specific_term():
    ids = {q: [t["id"] for t in glossary.find(q)] for q in
           ("IV Rank", "Put IV", "OI Chg%", "Total Call OI", "ATM PCR", "INDIA VIX", "Live Hit Rates", "Symbol")}
    assert ids == {"IV Rank": ["iv_rank"], "Put IV": ["iv"], "OI Chg%": ["oi_change"], "Total Call OI": ["oi"],
                   "ATM PCR": ["pcr"], "INDIA VIX": ["vix"], "Live Hit Rates": [], "Symbol": []}


def test_command_answers_for_a_module(capsys):
    assert cli.main(["term", "unified_ranker.py"]) == 0
    out = capsys.readouterr().out
    assert "Market regime" in out and "Conviction" in out and "Used for:" in out
    assert cli.main(["term", "no such thing"]) == 1
