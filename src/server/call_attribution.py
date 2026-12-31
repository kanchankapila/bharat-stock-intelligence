"""Failure attribution for published Buy calls: not just WIN/LOSS, but WHY a call missed (AF-20261119).

Each published Buy / Strong Buy (the latest call per symbol before the entry open, as in forward_test_report.py)
is graded after its window closes: entry the next session's open, exit `horizon` sessions later at the open,
25 bps per side, against the equal-weight mean of the same session's liquid ranked universe. A call HITs when its
net return beats that mean. A MISS is given ONE primary cause, checked in this order, because each cause points
at a different part of the system:

  UNFILLABLE      the entry session traded at one price above the prior close (locked limit-up)  -> tradeability
  EVENT           a corporate-action ex-date fell inside the hold                                   -> event handling
  STOP_TOO_TIGHT  the published stop was touched, yet the hold still beat the universe gross,
                  or the published target was reached later in the window                          -> stop placement
  COST            beat the universe gross, lost only to the round-trip cost                         -> cost / liquidity
  TOO_SLOW        lost in the window but a 2x-horizon hold would have beaten the universe net       -> plan validity
  SECTOR_DRAG     beat its own sector but the sector lagged the universe                            -> sector exposure
  WRONG_PICK      lagged its own sector                                                             -> stock selection

The summary also carries the inputs for two follow-up rules, as descriptions only:
  * stop placement: the drawdown (MAE) winners survived vs the published stop distance;
  * abstention: hit rate and excess by regime / liquidity band / sector, on independent windows.
Neither changes a score; a rule built on them goes through ranker_challenger_gate.py first.

Each Buy is judged over its own plan (owner, 2027-01-01, AF-20270101-01): 5 sessions for SWING, 15 for POSITIONAL. Rows are
stored for every Buy at every horizon; the summary at 5 and 15 counts only the plans meant for it, 21 and 63 are background
for all of them, and same-day calls are left out (plan_ledger.py grades them). What an average Buy made or lost after costs,
beside a random stock, is read first, then how often each made money. HIT only means "beat the average stock".

Horizons (AF-20261230-20): the published Buys held 5, 15, 21 and 63 sessions, and horizon 0 = the hidden intraday engine. Every hit
rate carries the random-pick rate: the share of that session's liquid universe that passes the same HIT rule.
  * Intraday re-uses intraday_outcome_resolver.py: its calls (the first Buy cycle of the day), its bars and its cost,
    entry at the first 15-minute open after the ranking, exit at the last bar's close. Only calls it graded are here.
    They are PRE-GATE calls: while the emission gate is closed the page shows Hold, so nobody was told to buy them.
  * A miss whose 2x-horizon window is still open cannot be told TOO_SLOW from WRONG_PICK. `cause_share_settled`
    leaves those out; at 63 sessions that is every miss until 126 sessions have passed.
  * WRONG_PICK is the usual shape of any miss: read `miss_lagged_sector_share` beside the random one (about equal).
  * `separators` compares WRONG_PICK with HIT on fields known before entry, within each date. Leads for a
    pre-registered test, never a rule.
No 10-session horizon: that is the frozen test AF-20261225-02, which gets one look. For the same reason the multi-day
summaries leave traded value blank for calls from its start date; the stored rows keep it.

Usage (from src/server):
    python call_attribution.py [--since 2026-09-01] [--horizons 5 15 21 63 0] [--json] [--persist]
--persist upserts `call_attribution` rows and one app_settings row 'call_attribution_summary' (the 5-session summary,
with the others under "horizons"). Without it the run only SELECTs.
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import sys
import traceback

import numpy as np
import pandas as pd

import forward_test_report as F
import intraday_outcome_resolver as I
from factor_edge import MIN_DATES_RELIABLE, _effective_dates
from liquid_hold_shadow import PROTOCOL as FROZEN_LIQUID_TEST
from plan_rule_measure import load_ex_dates
from signal_eval import calibrated_nw

KEY = "call_attribution_summary"
BUY = ("Buy", "Strong Buy")
CAUSES = ("UNFILLABLE", "EVENT", "STOP_TOO_TIGHT", "COST", "TOO_SLOW", "SECTOR_DRAG", "WRONG_PICK")
MIN_SECTOR_NAMES = 3
INTRADAY = 0
HORIZONS = (5, 15, 21, 63, INTRADAY)
PLAN_OF = {5: "SWING", 15: "POSITIONAL"}
INTRADAY_COST = (I.INTRADAY_SLIPPAGE_BPS + 2 * I.INTRADAY_COMMISSION_BPS) / 10_000
# Fixed before any result was read. Each run compares the ones its calls carry.
SEPARATOR_FIELDS = ("unified_score", "adt", "confluence_score", "technical_score", "engine_coverage_count",
                    "breakout_score", "reversal_score", "bullish_count")
MIN_PER_SIDE = 5
ADT_BANDS = ((1e7, "1-10cr"), (1e8, "10-50cr"), (5e8, "50cr+"))


# ── pure functions ────────────────────────────────────────────────────────────

def path_stats(bars: pd.DataFrame, entry: float, stop: float | None, target: float | None) -> dict:
    """bars: the holding sessions in order (open/high/low/close). MAE/MFE as fractions of entry; whether the
    stop / target were touched and whether the target came after the stop."""
    out = {"mae": float("nan"), "mfe": float("nan"), "stop_hit": False, "target_hit": False, "target_after_stop": False}
    if bars.empty or not entry or entry <= 0:
        return out
    lo, hi = bars["low"].to_numpy(float), bars["high"].to_numpy(float)
    out["mae"] = float(np.nanmin(lo) / entry - 1)
    out["mfe"] = float(np.nanmax(hi) / entry - 1)
    stop_k = next((k for k, v in enumerate(lo) if stop and stop > 0 and v <= stop), None)
    tgt_k = next((k for k, v in enumerate(hi) if target and target > entry and v >= target), None)
    out["stop_hit"] = stop_k is not None
    out["target_hit"] = tgt_k is not None
    out["target_after_stop"] = stop_k is not None and any(
        target and target > entry and v >= target for v in hi[stop_k + 1:])
    return out


def classify_cause(c: dict, cost: float) -> str:
    """c: excess (net of cost, vs universe), gross_excess, excess_2h (net, 2x horizon), sector_rel (sector minus
    universe), idio (stock minus sector), unfillable, has_exdate, stop_hit, target_after_stop."""
    if not (c["excess"] < 0):
        return "HIT"
    if c.get("unfillable"):
        return "UNFILLABLE"
    if c.get("has_exdate"):
        return "EVENT"
    if c.get("stop_hit") and (c.get("target_after_stop") or c["gross_excess"] >= 0):
        return "STOP_TOO_TIGHT"
    if c["gross_excess"] >= 0:
        return "COST"
    if c.get("excess_2h") is not None and c["excess_2h"] == c["excess_2h"] and c["excess_2h"] > 0:
        return "TOO_SLOW"
    if c.get("idio") is not None and c["idio"] == c["idio"] and c["idio"] >= 0 and c["sector_rel"] < 0:
        return "SECTOR_DRAG"
    return "WRONG_PICK"


def adt_band(adt: float) -> str:
    band = "below-floor"
    for lo, name in ADT_BANDS:
        if adt == adt and adt >= lo:
            band = name
    return band


def _bucket_stats(df: pd.DataFrame, horizon: int, cost: float) -> dict:
    """`hit_rate` pools the calls. The per-date fields are the ones to quote: each date counts once, beside the share of
    that date's universe passing the same rule."""
    hit = (df["cause"] == "HIT").astype(float)
    by = df.assign(hit=hit, lift=hit - df["base_hit"], won=(df["fwd"] - cost > 0).astype(float)).groupby("date")[["excess", "hit", "base_hit", "lift", "fwd", "won", "base_won", "u"]].mean()
    per_date = by["excess"]
    n = len(per_date)
    eff = _effective_dates(n, horizon)
    root = math.sqrt(max(eff, 1.0))
    sd = per_date.std(ddof=1) if n > 1 else float("nan")
    t = float(per_date.mean() / (sd / root)) if sd == sd and sd > 1e-12 else float("nan")
    return {"calls": int(len(df)), "dates": int(n), "eff_dates": float(eff), "hit_rate": float(hit.mean()),
            "hit_rate_per_date": float(by["hit"].mean()), "random_hit_rate": float(by["base_hit"].mean()),
            "lift": float(by["lift"].mean()),
            "lift_ci95": float(1.96 * by["lift"].std(ddof=1) / root) if eff >= 2 else float("nan"),
            "mean_net_return_pct": float((by["fwd"].mean() - cost) * 100),
            "random_net_return_pct": float((by["u"].mean() - cost) * 100),
            "win_rate": float(by["won"].mean()), "random_win_rate": float(by["base_won"].mean()),
            "mean_excess_pct": float(per_date.mean() * 100) if n else float("nan"), "t_eff": t,
            "low_data": bool(eff < MIN_DATES_RELIABLE)}


def summarise(att: pd.DataFrame, horizon: int, cost: float) -> dict:
    """Cause mix, abstention buckets and the stop-placement inputs. Descriptive: the abstention buckets carry
    their own effective-window count and are not a rule."""
    if att.empty:
        return {"calls": 0}
    misses = att[att["cause"] != "HIT"]
    mix = {c: int((misses["cause"] == c).sum()) for c in CAUSES}
    settled = misses[misses["excess_2h"].notna()]
    out = {"calls": int(len(att)), "hits": int((att["cause"] == "HIT").sum()), "misses": int(len(misses)),
           "overall": _bucket_stats(att, horizon, cost),
           "cause_counts": mix,
           "cause_share": {c: (v / len(misses) if len(misses) else float("nan")) for c, v in mix.items()},
           "misses_longer_window_open": int(len(misses) - len(settled)),
           "cause_share_settled": {c: float((settled["cause"] == c).mean()) for c in CAUSES},
           "miss_lagged_sector_share": float((misses["idio"] < 0).groupby(misses["date"]).mean().mean()),
           "random_miss_lagged_sector_share": float(misses.groupby("date")["base_miss_lag"].mean().mean()),
           "buckets": {}}
    for col in ("regime", "adt_band", "sector"):
        groups = {str(k): _bucket_stats(g, horizon, cost) for k, g in att.groupby(col) if len(g) >= 10}
        out["buckets"][col] = dict(sorted(groups.items(), key=lambda kv: kv[1]["mean_excess_pct"]))
    winners = att[(att["cause"] == "HIT") & att["mae"].notna() & att["stop_dist"].notna()]
    if len(winners):
        # MAE is negative: "80% of winners dipped no deeper than X" is the 20th percentile of MAE.
        q = winners["mae"].quantile([0.5, 0.2, 0.1])
        out["stops"] = {"winners": int(len(winners)),
                        "winner_mae_p50_pct": float(q[0.5] * 100), "winner_mae_p80_pct": float(q[0.2] * 100),
                        "winner_mae_p90_pct": float(q[0.1] * 100),
                        "median_stop_dist_pct": float(winners["stop_dist"].median() * 100),
                        "winners_whose_mae_crossed_stop": float((winners["mae"] <= winners["stop_dist"]).mean()),
                        "note": "a stop inside the drawdown most winners survived converts winners into STOP_TOO_TIGHT"}
    return out


def _gap_stats(per_date: pd.Series, horizon: int) -> dict:
    """Mean of a per-date gap (a fraction) in points, with an overlap-aware p-value and both halves."""
    s, half = per_date.sort_index(), len(per_date) // 2
    eff = _effective_dates(len(s), horizon)
    return {"points": float(s.mean() * 100), "dates": int(len(s)), "eff_dates": float(eff),
            "p": calibrated_nw(s, max(horizon, 1))["p_cal"],
            "halves": [float(s.iloc[:half].mean() * 100), float(s.iloc[half:].mean() * 100)],
            "low_data": bool(eff < MIN_DATES_RELIABLE)}


def separators(att: pd.DataFrame, horizon: int) -> dict:
    """What was different, before entry, about the calls that became WRONG_PICK against those that HIT.

    fields: a call's percentile among that date's calls, mean of the wrong picks minus mean of the hits, so +5 means
    wrong picks sat 5 points higher. `shuffled` repeats it with the causes shuffled inside each date and should read
    about zero. sectors: the sector's wrong-pick share minus the whole day's. regimes: one label a day, so they are
    compared between days. `tried` counts the comparisons: a lone p near 0.05 is what chance gives."""
    d = att[att["cause"].isin(("HIT", "WRONG_PICK"))]
    wrong = d["cause"] == "WRONG_PICK"
    rng = np.random.default_rng(0)
    shuffled = wrong.groupby(d["date"]).transform(lambda x: rng.permutation(x.to_numpy()))

    def gap(pct, flag):
        g = pd.DataFrame({"date": d["date"], "pct": pct, "flag": flag}).dropna(subset=["pct"])
        g = g.groupby(["date", "flag"])["pct"].agg(["mean", "count"]).unstack("flag")
        if g.empty or g["mean"].shape[1] < 2:
            return pd.Series(dtype=float)
        return (g["mean"][True] - g["mean"][False])[(g["count"] >= MIN_PER_SIDE).all(axis=1)]

    out = {"fields": {}, "sectors": {}, "regimes": {}}
    for f in (f for f in SEPARATOR_FIELDS if f in d):
        by = d.groupby("date")[f]
        pct = by.rank(pct=True).where(by.transform("nunique") > 1)      # one value for all that day compares nothing
        real = gap(pct, wrong)
        if len(real):
            r = _gap_stats(real, horizon)
            out["fields"][f] = {"gap_points": r.pop("points"), **r,
                                "shuffled_gap_points": float(gap(pct, shuffled).mean() * 100)}
    day = wrong.groupby(d["date"]).mean()
    sec = wrong.groupby([d["date"], d["sector"]]).agg(["mean", "count"])
    sec = sec[sec["count"] >= MIN_SECTOR_NAMES]["mean"].unstack("sector")
    for name in sec:
        r = _gap_stats((sec[name] - day).dropna(), horizon)
        if r["dates"] >= MIN_DATES_RELIABLE:
            out["sectors"][str(name)] = {"wrong_share_vs_day_points": r.pop("points"), **r}
    out["sectors"] = dict(sorted(out["sectors"].items(), key=lambda kv: -kv[1]["wrong_share_vs_day_points"]))
    for name, g in wrong.groupby(d["regime"]):
        per = g.groupby(d["date"]).mean()
        eff = _effective_dates(len(per), horizon)
        out["regimes"][str(name)] = {"wrong_share": float(per.mean()), "dates": int(len(per)), "eff_dates": float(eff),
                                     "low_data": bool(eff < MIN_DATES_RELIABLE)}
    out["tried"] = len(out["fields"]) + len(out["sectors"])
    return out


# Exact exchange closes against the bars, 2026-06-01 to 12-24, 356,924 pairs: every gap of 5 to 20% is a recorded rights
# issue and none lies between 0.5 and 5% (AF-20261227-24).
PRICE_BASIS_MIN = 0.04


def price_basis(adjusted: float | None, raw: float | None) -> float:
    """Factor taking a price published on a session to today's back-adjusted bars. 1.0 unless the two closes differ
    by more than PRICE_BASIS_MIN: a smaller gap is vendor noise, not a corporate action."""
    if not adjusted or not raw or not (adjusted > 0 and raw > 0):
        return 1.0
    f = adjusted / raw
    return f if abs(f - 1) > PRICE_BASIS_MIN else 1.0


def _add_benchmarks(p: pd.DataFrame, col: str, by: str, cost: float) -> None:
    """Per `by` group: u = universe mean, base_hit = share of it that HITs, base_won = share that made money, sector_mean (u when the sector is thin),
    base_miss_lag = share of the universe's own misses that lagged their sector, the yardstick for WRONG_PICK."""
    p["u"] = p.groupby(by)[col].transform("mean")
    p["base_hit"] = (p[col] - cost > p["u"]).astype(float).where(p[col].notna()).groupby(p[by]).transform("mean")
    p["base_won"] = (p[col] - cost > 0).astype(float).where(p[col].notna()).groupby(p[by]).transform("mean")
    sec = p.groupby([by, "sector"])[col]
    p["sector_mean"] = sec.transform("mean").where((sec.transform("count") >= MIN_SECTOR_NAMES) & p["sector"].notna(), p["u"])
    p["base_miss_lag"] = (p[col] < p["sector_mean"]).astype(float).where(p[col] - cost < p["u"]).groupby(p[by]).transform("mean")


def attribute(panel: pd.DataFrame, bars: dict, sessions: pd.DatetimeIndex, horizon: int, cost: float,
              ex_dates: dict, raw_closes: dict | None = None) -> pd.DataFrame:
    """panel: one row per (date, symbol) of the liquid ranked universe with classification, sector, regime, adt,
    stop_loss, target_1, fwd_{h}, fwd_{2h}. bars: symbol -> DataFrame(date index; open, high, low, close).
    raw_closes: (symbol, call session) -> the unadjusted exchange close. The bars are rewritten by every later split
    or bonus while the published stop and target are not, so both are moved onto the bars' basis first."""
    raw_closes = raw_closes or {}
    h, h2 = f"fwd_{horizon}", f"fwd_{2 * horizon}"
    p = panel.copy()
    _add_benchmarks(p, h, "date", cost)
    p["u2"] = p.groupby("date")[h2].transform("mean")
    buys = p[p["classification"].isin(BUY) & p[h].notna()]
    rows = []
    for r in buys.itertuples(index=False):
        i = sessions.get_indexer([r.date])[0]
        if i < 0 or i + 1 + horizon >= len(sessions):
            continue
        b = bars.get(r.symbol)
        hold = b.loc[(b.index >= sessions[i + 1]) & (b.index <= sessions[i + horizon])] if b is not None else pd.DataFrame()
        entry = float(hold["open"].iloc[0]) if len(hold) else float("nan")
        prev = b.loc[b.index <= sessions[i], "close"] if b is not None else pd.Series(dtype=float)
        first = hold.iloc[0] if len(hold) else None
        unfillable = bool(first is not None and len(prev) and first["open"] == first["high"] == first["low"] == first["close"]
                          and first["open"] > float(prev.iloc[-1]))
        stop = float(r.stop_loss) if r.stop_loss == r.stop_loss and r.stop_loss else None
        target = float(r.target_1) if r.target_1 == r.target_1 and r.target_1 else None
        basis = price_basis(b["close"].get(r.date) if b is not None else None, raw_closes.get((r.symbol, r.date)))
        stop, target = stop and stop * basis, target and target * basis
        ps = path_stats(hold, entry, stop, target)
        lo, hi = sessions[i + 1].date(), sessions[i + horizon].date()
        fwd, fwd2 = float(getattr(r, h)), getattr(r, h2)
        c = {"excess": fwd - cost - r.u, "gross_excess": fwd - r.u,
             "excess_2h": (fwd2 - cost - r.u2) if fwd2 == fwd2 else float("nan"),
             "sector_rel": r.sector_mean - r.u, "idio": fwd - r.sector_mean, "unfillable": unfillable,
             "has_exdate": any(lo <= e <= hi for e in ex_dates.get(r.symbol, ())), **ps}
        rows.append({"symbol": r.symbol, "call_session": r.date.date(), "horizon": horizon,
                     "classification": r.classification, "unified_score": float(r.unified_score),
                     "sector": r.sector, "regime": r.regime, "adt": float(r.adt), "adt_band": adt_band(float(r.adt)),
                     "entry_open": entry, "stop_dist": (stop / entry - 1) if stop and entry == entry and entry > 0 else float("nan"),
                     "fwd": fwd, "u": r.u, "base_hit": r.base_hit, "base_won": r.base_won, "base_miss_lag": r.base_miss_lag,
                     "timeframe": getattr(r, "timeframe", None),
                     **{f: getattr(r, f) for f in SEPARATOR_FIELDS[2:] if hasattr(r, f)},
                     **c, "cause": classify_cause(c, cost)})
    out = pd.DataFrame(rows)
    if not out.empty:
        out["date"] = pd.to_datetime(out["call_session"])
    return out


def attribute_intraday(day: str, calls: list[dict], bars: dict, universe: pd.DataFrame, prev_close: dict,
                       min_adt: float, cost: float) -> pd.DataFrame:
    """One session of intraday Buys, held from the first bar that opens after the ranking to the last bar's close.

    calls: intraday_outcome_resolver._load_recs rows. bars: its _load_bars. universe: symbol, adt (up to the session
    before), sector. The benchmark is every liquid ranked name bought by the same rule at the same moment."""
    b = pd.DataFrame([(s, *x) for s, series in bars.items() for x in series],
                     columns=["symbol", "ts", "open", "high", "low", "close"])
    liquid = universe[universe["adt"] >= min_adt].set_index("symbol")
    by_cycle: dict = {}
    for c in calls:
        by_cycle.setdefault(I._parse_ts(c["cycle_at"]), []).append(c)
    rows = []
    for ts, group in by_cycle.items():
        g = b[b["ts"] > ts].groupby("symbol")
        p = pd.DataFrame({"entry": g["open"].first(), "exit": g["close"].last()}).join(liquid, how="inner")
        p["fwd"], p["cycle"] = F._winsorise(p["exit"] / p["entry"] - 1), 0
        _add_benchmarks(p, "fwd", "cycle", cost)
        for r in group:
            if r["symbol"] not in p.index or not float(r["entry_price"]) > 0:
                continue
            u, hold = p.loc[r["symbol"]], g.get_group(r["symbol"])
            entry, first = float(u["entry"]), hold.iloc[0]
            stop, target = (entry * float(r[k]) / float(r["entry_price"]) for k in ("stop_loss", "target_1"))
            # The resolver tests stop and target from the second bar on; the dip and the high include the entry bar.
            ps = {**path_stats(hold.iloc[1:], entry, stop, target),
                  **{k: v for k, v in path_stats(hold, entry, None, None).items() if k in ("mae", "mfe")}}
            c = {"excess": u["fwd"] - cost - u["u"], "gross_excess": u["fwd"] - u["u"], "excess_2h": float("nan"),
                 "sector_rel": u["sector_mean"] - u["u"], "idio": u["fwd"] - u["sector_mean"],
                 "unfillable": bool(first["open"] == first["high"] == first["low"] == first["close"]
                                    and first["open"] > prev_close.get(r["symbol"], float("inf"))),
                 "has_exdate": False, **ps}
            rows.append({"symbol": r["symbol"], "call_session": datetime.date.fromisoformat(day), "horizon": INTRADAY,
                         "classification": r["classification"], "unified_score": r["intraday_score"], "sector": u["sector"],
                         "regime": r["intraday_regime"], "adt": float(u["adt"]), "adt_band": adt_band(float(u["adt"])),
                         "entry_open": entry, "exit_close": float(u["exit"]), "stop_dist": stop / entry - 1, "fwd": u["fwd"],
                         "u": u["u"], "base_hit": u["base_hit"], "base_won": u["base_won"], "base_miss_lag": u["base_miss_lag"],
                         "timeframe": "INTRADAY", **{f: r[f] for f in SEPARATOR_FIELDS[5:]},
                         **c, "cause": classify_cause(c, cost)})
    out = pd.DataFrame(rows)
    if not out.empty:
        out["date"] = pd.to_datetime(out["call_session"])
    return out


# ── database reads / writes ───────────────────────────────────────────────────

CALL_COLS = ["symbol", "generated_at", "unified_score", "classification", "regime", "sector", "stop_loss", "target_1",
             "confluence_score", "technical_score", "engine_coverage_count"]


def load_sectors(con) -> dict:
    return dict(con.execute("SELECT symbol, sector FROM nse_stocks WHERE sector NOT IN ('', 'Unknown', 'OTHER', 'NA')").fetchall())


def fill_sector(sector: pd.Series, symbol: pd.Series, known: dict) -> pd.Series:
    """The sector stored with the call, or today's where the ranker left it blank. They agree wherever both exist."""
    return sector.where(sector.notna() & ~sector.isin(("", "Unknown", "OTHER", "NA"))).fillna(symbol.map(known))


def load_calls(con, since: str) -> pd.DataFrame:
    lo = (pd.Timestamp(since) - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
    # The history has no plan length. A run missing from unified_recommendations leaves it blank.
    df = pd.DataFrame(con.execute(f"SELECT {', '.join('h.' + c for c in CALL_COLS)}, r.timeframe FROM unified_recommendations_history h "
                                  "LEFT JOIN unified_recommendations r ON r.symbol = h.symbol AND r.computed_at = h.computed_at "
                                  "WHERE h.generated_at >= ? AND h.unified_score IS NOT NULL", (lo,)).fetchall(),
                      columns=[*CALL_COLS, "timeframe"])
    df["generated_at"] = pd.to_datetime(df["generated_at"], utc=True).dt.tz_convert("Asia/Kolkata")
    for c in ("unified_score", *CALL_COLS[6:]):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["sector"] = fill_sector(df["sector"], df["symbol"], load_sectors(con))
    return df


def load_bars(con, symbols, start: str) -> dict:
    if not symbols:
        return {}
    syms = sorted(symbols)
    ph = ",".join("?" for _ in syms)
    rows = con.execute(f"SELECT symbol, date, open, high, low, close FROM stock_ohlcv WHERE symbol IN ({ph}) "
                       "AND date >= ? AND (is_suspect IS NULL OR is_suspect = 0) ORDER BY symbol, date",
                       (*syms, start)).fetchall()
    df = pd.DataFrame(rows, columns=["symbol", "date", "open", "high", "low", "close"])
    df["date"] = pd.to_datetime(df["date"])
    for c in ("open", "high", "low", "close"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return {s: g.set_index("date")[["open", "high", "low", "close"]] for s, g in df.groupby("symbol")}


def load_raw_closes(con, symbols, start: str) -> dict:
    if not symbols:
        return {}
    syms = sorted(symbols)
    ph = ",".join("?" for _ in syms)
    rows = con.execute(f"SELECT DISTINCT ON (symbol, date) symbol, date, close FROM nse_universe_history "
                       f"WHERE symbol IN ({ph}) AND date >= ? AND close > 0 "
                       "ORDER BY symbol, date, (series <> 'EQ'), series", (*syms, start)).fetchall()
    return {(s, pd.Timestamp(d)): float(c) for s, d, c in rows}


def load_adt_before(con, start: str, sessions: pd.DatetimeIndex) -> dict:
    """(symbol, session) -> 20-session average traded value up to the session BEFORE it: all an intraday call can know."""
    v = pd.DataFrame(con.execute(
        "SELECT symbol, date, close * volume AS dv FROM stock_ohlcv WHERE date >= ? AND (is_suspect IS NULL OR is_suspect = 0) "
        "ORDER BY symbol, date", (start,)).fetchall(), columns=["symbol", "date", "dv"])
    v["adt"] = pd.to_numeric(v["dv"], errors="coerce").groupby(v["symbol"]).transform(lambda x: x.rolling(20, min_periods=15).mean())
    v["next"] = sessions.searchsorted(pd.to_datetime(v["date"]), side="right")
    v = v[(v["next"] < len(sessions)) & v["adt"].notna()]
    return dict(zip(zip(v["symbol"], sessions[v["next"]]), v["adt"]))


def load_context(con, since: str, horizons: list[int]) -> dict:
    """Everything the multi-day runs share, read once."""
    sessions = F.load_sessions(con)
    calls = F.apply_protocol_start(F.latest_call_per_session(load_calls(con, since), sessions), since)
    if calls.empty:
        return {"since": since, "panel": None}
    panel = F.build_panel(con, calls, sessions, sorted({k for h in horizons for k in (h, 2 * h)}), F.PROTOCOL["min_adt"])
    buys = set(panel.loc[panel["classification"].isin(BUY), "symbol"])
    start = (pd.Timestamp(since) - pd.Timedelta(days=10)).strftime("%Y-%m-%d")
    return {"since": since, "panel": panel, "sessions": sessions, "bars": load_bars(con, buys, start),
            "ex_dates": load_ex_dates(con, since), "raw_closes": load_raw_closes(con, buys, start)}


def on_plan(att: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """The Buys whose plan lasts `horizon` sessions; for any other horizon every multi-day Buy. A blank plan is left out."""
    plan = att["timeframe"].replace("LONG_TERM", "POSITIONAL")          # the older name of the same 15-session plan
    return att[plan == PLAN_OF[horizon]] if horizon in PLAN_OF else att[plan.isin(PLAN_OF.values())]


def _summary(att: pd.DataFrame, since: str, horizon: int, cost: float) -> dict:
    blank = 0
    if horizon != INTRADAY and not att.empty:
        blank, att = int(att["timeframe"].isna().sum()), on_plan(att, horizon)
    if horizon != INTRADAY and not att.empty:
        # AF-20261225-02 judges heavily traded Buys from this date, once. Remove after its verdict (about October 2027).
        att = att.assign(**{c: att[c].where(att["date"] < FROZEN_LIQUID_TEST["start_date"]) for c in ("adt", "adt_band")})
    out = {"since": since, "horizon": horizon, "plan": PLAN_OF.get(horizon), "calls_without_plan": blank, "cost_round_trip": cost,
           "generated_at": datetime.datetime.now().isoformat(timespec="seconds"), **summarise(att, horizon, cost)}
    return out if att.empty else {**out, "separators": separators(att, horizon)}


def attribute_horizon(ctx: dict, horizon: int) -> tuple[pd.DataFrame, dict]:
    cost = 2 * F.PROTOCOL["cost_per_side"]
    att = pd.DataFrame() if ctx["panel"] is None else attribute(
        ctx["panel"], ctx["bars"], ctx["sessions"], horizon, cost, ctx["ex_dates"], ctx["raw_closes"])
    return att, _summary(att, ctx["since"], horizon, cost)


def run_intraday(con, since: str) -> tuple[pd.DataFrame, dict]:
    """Every session the resolver graded whose ranking cycles are still stored (they are pruned after 90 days; the
    rows written here stay)."""
    graded = pd.DataFrame(con.execute(
        "SELECT symbol, computed_at AS day, entry_price AS entry, day_close AS exit FROM intraday_recommendation_outcomes "
        "WHERE direction = 'LONG' AND computed_at >= ?", (since,)).fetchall(), columns=["symbol", "day", "entry", "exit"])
    graded["day"] = graded["day"].astype(str).str[:10]
    ranked = pd.DataFrame(con.execute("SELECT symbol, computed_at AS day, classification AS shown FROM intraday_recommendations "
                                      "WHERE computed_at >= ?", (since,)).fetchall(), columns=["symbol", "day", "shown"])
    ranked["day"] = ranked["day"].astype(str).str[:10]
    sessions = F.load_sessions(con)
    adt = load_adt_before(con, (pd.Timestamp(since) - pd.Timedelta(days=45)).strftime("%Y-%m-%d"), sessions)
    sector = {**load_sectors(con), **dict(con.execute(
        "SELECT DISTINCT ON (symbol) symbol, sector FROM unified_recommendations_history WHERE generated_at >= ? "
        "AND sector NOT IN ('', 'Unknown', 'OTHER', 'NA') ORDER BY symbol, generated_at DESC", (since,)).fetchall())}
    raw = load_raw_closes(con, set(graded["symbol"]), (pd.Timestamp(since) - pd.Timedelta(days=10)).strftime("%Y-%m-%d"))
    parts = []
    for day, g in graded.groupby("day"):
        d, wanted = pd.Timestamp(day), sorted(g["symbol"])
        calls = I._load_recs(con, day, "LONG", wanted)
        k = sessions.searchsorted(d) - 1
        if not calls or k < 0:
            continue
        syms = sorted(x for x in ranked.loc[ranked["day"] == day, "symbol"] if adt.get((x, d), 0) >= F.PROTOCOL["min_adt"])
        universe = pd.DataFrame({"symbol": syms, "adt": [adt[(x, d)] for x in syms],
                                 "sector": [sector.get(x) for x in syms]})
        parts.append(attribute_intraday(day, calls, I._load_bars(con, day, syms), universe,
                                        {x: raw[(x, sessions[k])] for x in wanted if (x, sessions[k]) in raw},
                                        F.PROTOCOL["min_adt"], INTRADAY_COST))
    att = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    summary = _summary(att, since, INTRADAY, INTRADAY_COST)
    if not att.empty:
        m = att.merge(graded, left_on=[att["call_session"].astype(str), "symbol"], right_on=["day", "symbol"])
        # The resolver stores prices to the paisa. A larger gap means the bars changed after it graded the call.
        summary["resolver_mismatch"] = int(((m["entry"] - m["entry_open"]).abs().gt(0.006) | (m["exit"] - m["exit_close"]).abs().gt(0.006)).sum())
        summary["calls_shown"] = int(ranked["shown"].isin(BUY).sum())
    return att, summary


def run_all(con, since: str, horizons: list[int], do_persist: bool = False) -> tuple[dict, list[int]]:
    """Each horizon is computed and stored on its own, so one failure leaves the rest intact and is still reported."""
    results, failed = {}, []
    longer = [h for h in horizons if h != INTRADAY]
    ctx = load_context(con, since, longer) if longer else None
    for h in horizons:
        try:
            att, summary = run_intraday(con, since) if h == INTRADAY else attribute_horizon(ctx, h)
            if do_persist:
                persist_rows(con, att)
            results[h] = summary
        except Exception:
            traceback.print_exc()
            con.rollback()
            failed.append(h)
    if do_persist and 5 in results:
        persist_summary(con, results)
    return results, failed


DB_COLS = ["symbol", "call_session", "horizon", "classification", "unified_score", "sector", "regime", "adt",
           "entry_open", "fwd", "excess", "gross_excess", "excess_2h", "sector_rel", "idio", "mae", "mfe",
           "stop_dist", "stop_hit", "target_hit", "target_after_stop", "unfillable", "has_exdate", "cause", "timeframe"]


def _sql_value(v):
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, (np.floating, float)):
        return None if not math.isfinite(float(v)) else float(v)
    if isinstance(v, np.integer):
        return int(v)
    return v


def persist_rows(con, att: pd.DataFrame) -> None:
    if not att.empty:
        cols = ", ".join(DB_COLS)
        upd = ", ".join(f"{c} = excluded.{c}" for c in DB_COLS if c not in ("symbol", "call_session", "horizon", "timeframe"))
        upd += ", timeframe = COALESCE(excluded.timeframe, call_attribution.timeframe)"
        sql = (f"INSERT INTO call_attribution ({cols}, computed_at) VALUES ({', '.join('?' for _ in DB_COLS)}, now()) "
               f"ON CONFLICT (symbol, call_session, horizon) DO UPDATE SET {upd}, computed_at = now()")
        con.executemany(sql, [tuple(_sql_value(v) for v in rec) for rec in att[DB_COLS].itertuples(index=False)])
    con.commit()


def persist_summary(con, results: dict) -> None:
    """The top level stays the 5-session summary its readers already know; the other horizons sit under "horizons"."""
    value = {**results[5], "horizons": {str(h): r for h, r in results.items() if h != 5}}
    con.execute('INSERT INTO app_settings (key, value, "updatedAt") VALUES (?, ?, now()) '
                'ON CONFLICT (key) DO UPDATE SET value = excluded.value, "updatedAt" = excluded."updatedAt"',
                (KEY, json.dumps(value, default=str)))
    con.commit()


def main() -> int:
    from db_compat import connect
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--since", default="2026-09-01")
    ap.add_argument("--horizons", type=int, nargs="+", default=list(HORIZONS), help="sessions held; 0 = intraday")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--persist", action="store_true")
    a = ap.parse_args()
    con = connect()
    try:
        results, failed = run_all(con, a.since, a.horizons, a.persist)
    finally:
        con.close()
    if a.json:
        print(json.dumps(results, indent=2, default=str))
    else:
        for h, summary in results.items():
            o = summary.get("overall", {})
            print(f"[call_attribution] h={h}: {summary.get('calls', 0)} Buy calls since {a.since}, "
                  f"average {o.get('mean_net_return_pct', float('nan')):+.2f}% after costs vs random {o.get('random_net_return_pct', float('nan')):+.2f}%, "
                  f"made money {o.get('win_rate', float('nan')):.1%} vs {o.get('random_win_rate', float('nan')):.1%}, "
                  f"beat the average stock {o.get('hit_rate_per_date', float('nan')):.1%} vs {o.get('random_hit_rate', float('nan')):.1%} ({o.get('eff_dates', 0):.1f} independent windows"
                  f"{', LOW-DATA' if o.get('low_data') else ''})")
            for c, share in (summary.get("cause_share") or {}).items():
                print(f"  {c:<15} {share:6.1%}" if share == share else f"  {c:<15}    n/a")
    if failed:
        print(f"[call_attribution] FAILED horizons: {failed}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
