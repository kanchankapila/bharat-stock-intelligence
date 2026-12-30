"""nifty_pe_fetcher: MoneyControl's duration enum and its corrupt graph points (AF-20260913-08).

MoneyControl's /indices/fundamentals/graph accepts duration in [1M, 3M, 6M, 1Y, 5Y, Max] only
(its own 422 says so); the fetcher sent '3Y' for 366-1095 days. Its graph also returns impossible
points that were stored verbatim: NIFTY50 2025-09-08 pe=1.1 among ~21.7s, and 2025-12-29/30 with
pe == pb (26.0/26.0, 25.0/25.0) against pb ~3.55.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
f = pytest.importorskip("nifty_pe_fetcher")


@pytest.mark.parametrize("days,expected", [
    (30, "1M"), (90, "3M"), (180, "6M"), (365, "1Y"), (400, "5Y"), (1095, "5Y"), (1825, "5Y"), (4000, "Max"),
])
def test_duration_maps_onto_mc_enum(days, expected):
    assert f._mc_duration(days) == expected


def _series(pes, pbs=None, start=1):
    out = {}
    for i, pe in enumerate(pes):
        out[f"2025-09-{start + i:02d}"] = {"pe": pe, "pb": (pbs[i] if pbs else 3.3)}
    return out


def test_isolated_spike_is_dropped_and_neighbours_kept():
    c = _series([21.7, 21.7, 21.8, 1.1, 21.9, 21.9, 22.0])
    kept = f._drop_implausible(c)
    assert "pe" not in kept["2025-09-04"]
    assert kept["2025-09-03"]["pe"] == 21.8 and kept["2025-09-05"]["pe"] == 21.9


def test_pe_equal_to_pb_is_dropped_as_both():
    c = _series([22.7, 22.7, 26.0, 25.0, 22.8, 22.8], pbs=[3.55, 3.55, 26.0, 25.0, 3.55, 3.56])
    kept = f._drop_implausible(c)
    for d in ("2025-09-03", "2025-09-04"):
        assert "pe" not in kept[d] and "pb" not in kept[d]
    assert kept["2025-09-01"] == {"pe": 22.7, "pb": 3.55}


def test_a_real_crash_is_not_flagged():
    # March 2020-style: PE falls ~30% over 15 sessions, max ~4%/day
    pes = [28.0 * (0.976 ** i) for i in range(16)]
    c = {f"2020-03-{i + 1:02d}": {"pe": round(p, 2), "pb": 3.0} for i, p in enumerate(pes)}
    kept = f._drop_implausible(c)
    assert all("pe" in v for v in kept.values())


def test_weekend_points_are_dropped_and_negative_values_kept():
    c = {"2026-09-04": {"pe": 20.2, "pb": 2.89}, "2026-09-05": {"pe": 20.2, "pb": 2.0},
         "2026-09-06": {"pe": 20.2, "pb": 2.0}, "2026-09-07": {"pe": 20.1, "pb": 2.88}}
    kept = f._drop_implausible(c)
    assert set(kept) == {"2026-09-04", "2026-09-07"}
    tel = {f"2026-09-{d:02d}": {"pe": 18.8, "pb": -16.3} for d in (1, 2, 3, 4, 7, 8)}
    assert all(v["pb"] == -16.3 for v in f._drop_implausible(tel).values())


def test_other_fields_survive_when_pe_is_dropped():
    c = _series([21.7, 21.7, 1.1, 21.8, 21.8])
    c["2025-09-03"]["div_yield"] = 1.27
    kept = f._drop_implausible(c)
    assert kept["2025-09-03"].get("div_yield") == 1.27


# AF-20261229-14: MoneyControl's graph and overview carry the previous session's values under the run's own date.
def _mc(monkeypatch, today):
    graph = [{"date": "2026-12-24", "data": 20.59}, {"date": "2026-12-28", "data": 20.68}, {"date": today, "data": 20.68}]

    class R:
        def __init__(self, d): self.d = d
        def raise_for_status(self): pass
        def json(self): return {"data": self.d}
    monkeypatch.setattr(f.requests, "get", lambda url, **k: R({"div_yield": "1.34", "ttmEps": "1,227.79"} if "overview" in url else {"graphData": graph}))
    monkeypatch.setattr(f.time, "sleep", lambda s: None)
    monkeypatch.setattr(f, "_today", lambda: f.datetime.date.fromisoformat(today))


@pytest.mark.parametrize("today", ["2026-12-29", "2026-12-30"])  # a session, and any later day such as a holiday
def test_moneycontrol_values_are_dated_to_the_last_finished_session(monkeypatch, today):
    _mc(monkeypatch, today)
    got = f.fetch_mc_pe_pb(9, 30)
    assert today not in got
    assert got["2026-12-28"] == {"pe": 20.68, "pb": 20.68, "div_yield": 1.34, "eps": 1227.79}


NSE = ("Index Name,Index Date,Open Index Value,High Index Value,Low Index Value,Closing Index Value,Points Change,Change(%),Volume,Turnover (Rs. Cr.),P/E,P/B,Div Yield\n"
       "Nifty 50,29-12-2026,1,1,1,25274.85,-115.8,-.46,1,1,20.59,3.1,1.35\n"
       "Nifty Total Market,29-12-2026,1,1,1,100,0,0,1,1,25,4,1\n"
       "India VIX,29-12-2026,1,1,1,14,0,0,-,-,-,-,-\n")


def test_nse_file_gives_official_ratios_under_platform_names():
    got = f.parse_nse_file(NSE, {"NIFTY50", "NIFTY750", "SENSEX"})
    assert got == {"NIFTY50": {"2026-12-29": {"pe": 20.59, "pb": 3.1, "div_yield": 1.35, "eps": 1227.53}},
                   "NIFTY750": {"2026-12-29": {"pe": 25.0, "pb": 4.0, "div_yield": 1.0, "eps": 4.0}}}


def test_indices_in_the_nse_file_are_not_asked_from_moneycontrol(monkeypatch):
    asked, rows = [], []
    monkeypatch.setattr(f, "_ensure_table", lambda: None)
    monkeypatch.setattr(f, "_build_index_map", lambda: {9: ("NIFTY50", 1887), 4: ("SENSEX", None)})
    monkeypatch.setattr(f, "fetch_nse", lambda names, days: {"NIFTY50": {"2026-12-29": {"pe": 20.59}}})
    monkeypatch.setattr(f, "fetch_mc_pe_pb", lambda i, days: asked.append(i) or {"2026-12-28": {"pe": 21.0}, "2026-12-24": {"pe": 21.1}})
    monkeypatch.setattr(f, "executemany", lambda sql, recs: rows.extend(recs))
    monkeypatch.setattr(f.time, "sleep", lambda s: None)
    f.run()
    assert asked == [4]
    assert ("NIFTY50", "2026-12-29", 20.59) in [r[:3] for r in rows]
