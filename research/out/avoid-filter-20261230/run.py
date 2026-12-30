"""Do published Buys do better without the ones five known avoid rules would skip? (AF-20261230-24)

Rules, reasons and limits: docs/audits/2026-12-30-combined-avoid-filter-preregistration.md. Read-only; from the repo root:

    python research/out/avoid-filter-20261230/run.py --count      # how many past Buys each rule removes; reads no later price
    python research/out/avoid-filter-20261230/run.py --history    # the one look at past Buys
    python research/out/avoid-filter-20261230/run.py --forward    # the forward test: counts only until a verdict is due
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src" / "server"))
import forward_test_report as F
from news_leads_shadow import event_index, load_bars, load_filings
from signal_eval import calibrated_nw

RULES = ("up_weak_market", "up_no_results", "bonus_split", "ipo_lockin", "weak_cash")
P = {
    "history_start": "2026-08-10", "history_end": "2026-12-18",
    "adt_floor": 5e7, "adt_sessions": 20, "adt_min_sessions": 15, "min_price": 15.0, "max_abs_day": 0.35,
    "up": 0.03, "weak_market": -0.01, "results_sessions": 20, "max_period_age_days": 100,
    "bonus_wait": 5, "ipo_day": 83, "ipo_sessions": 8, "ipo_since": "2022-04-15",
    "cash_quantile": 0.20, "cash_sessions": 5, "cash_max_age_days": 75,
    "hold": 5, "max_abs_return": 0.60, "locked_gap": 0.045, "min_skipped": 3, "min_kept": 5, "draws": 2000,
    "forward_start": "2026-12-31", "futility_sessions": 100, "verdict_sessions": 200, "alpha": 0.05,
}


def rows(con, sql, args=(), columns=()):
    return pd.DataFrame([tuple(x) for x in con.execute(sql, args).fetchall()], columns=list(columns))


def load_calls(con, start: str, end: str) -> pd.DataFrame:
    """Every ranked name's calls. Filtered on the indexed label first: computed_at is at most a few days from generated_at."""
    lo, hi = pd.Timestamp(start) - pd.Timedelta(days=7), pd.Timestamp(end) + pd.Timedelta(days=7)
    f = rows(con, "SELECT symbol, generated_at, classification FROM unified_recommendations_history "
                  "WHERE computed_at >= ? AND computed_at <= ?", (lo.date().isoformat(), hi.date().isoformat()),
             ("symbol", "generated_at", "classification"))
    f["generated_at"] = pd.to_datetime(f.generated_at, utc=True).dt.tz_convert("Asia/Kolkata")
    return f


def first_per_month(days) -> list:
    """The first announcement in any 30 days, as in the bonus study; later notices of the same event do not restart the wait."""
    keep = []
    for d in sorted(set(days)):
        if not keep or (d - keep[-1]).days >= 30:
            keep.append(d)
    return keep


def load_events(con, sessions: pd.DatetimeIndex, since: pd.Timestamp, p: dict) -> dict:
    """Event session index per rule input: results {symbol: [i]}, bonus {symbol: [i]}, ipo {symbol: first blocked entry i},
    cash {symbol: [i]} for filings whose cash gap is under last year's bottom-fifth cut."""
    fil = load_filings(con, since - pd.Timedelta(days=60), p)
    results = {}
    for r in fil.itertuples():
        results.setdefault(r.symbol, []).append(event_index(r.ts, sessions))
    b = rows(con, """SELECT symbol, (COALESCE(announced_at, disseminated_at) AT TIME ZONE 'Asia/Kolkata')::date::text AS d
                       FROM nse_corporate_announcements WHERE category IN ('Bonus', 'Stock split')
                     UNION SELECT symbol, announce_date::text FROM stock_corporate_action_history
                      WHERE action_type IN ('bonus', 'split') AND announce_date IS NOT NULL""", (), ("symbol", "d"))
    b["d"] = pd.to_datetime(b.d.str[:10])
    bonus = {y: [int(sessions.searchsorted(d, side="right")) - 1 for d in first_per_month(g.d)]
             for y, g in b[b.d >= since - pd.Timedelta(days=120)].groupby("symbol")}
    ld = rows(con, """SELECT n.symbol, n.listing_date::text, (SELECT min(o.date)::text FROM stock_ohlcv o WHERE o.symbol = n.symbol)
                        FROM nse_stocks n WHERE n.listing_date::text >= ?""",
              (max(pd.Timestamp(p["ipo_since"]), since - pd.Timedelta(days=130)).date().isoformat(),), ("symbol", "listed", "first"))
    ld = ld.dropna()
    ld["listed"], ld["first"] = pd.to_datetime(ld.listed.str[:10]), pd.to_datetime(ld["first"].str[:10])
    ld = ld[(ld["first"] - ld.listed).dt.days.abs() <= 7]
    ipo = {y: int(sessions.searchsorted(d + pd.Timedelta(days=p["ipo_day"]))) for y, d in zip(ld.symbol, ld["first"])}
    fin = set(rows(con, "SELECT symbol FROM nse_stocks WHERE concat(sector, ' ', industry) ~* 'financ|bank|insur'", (), ("symbol",)).symbol)
    c = rows(con, """SELECT symbol, period_end::text, cfo_ytd::float8, pat_ytd::float8, revenue_ytd::float8 FROM nse_filing_financials
                      WHERE is_original AND cfo_ytd IS NOT NULL AND pat_ytd IS NOT NULL AND revenue_ytd > 0
                      ORDER BY consolidated DESC, broadcast_ts""", (), ("symbol", "pe", "cfo", "pat", "rev"))
    c["pe"] = pd.to_datetime(c.pe.str[:10])
    c = c[c.pe.dt.month.isin([3, 9]) & ~c.symbol.isin(fin)].drop_duplicates(["symbol", "pe"])
    c["gap"] = (c.cfo - c.pat) / c.rev
    cut = c.groupby("pe").gap.quantile(p["cash_quantile"])
    c["cut"] = (c.pe - pd.DateOffset(years=1)).map(cut)
    c = c.merge(fil.assign(pe=pd.to_datetime(fil.period_end.astype(str)))[["symbol", "pe", "ts"]], on=["symbol", "pe"])
    c = c[((c.ts - c.pe).dt.days <= p["cash_max_age_days"]) & (c.gap <= c.cut)]
    cash = {}
    for r in c.itertuples():
        cash.setdefault(r.symbol, []).append(event_index(r.ts, sessions))
    return {"results": results, "bonus": bonus, "ipo": ipo, "cash": cash, "cash_cuts": cut.to_dict()}


def known_at_close(bars: dict, p: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    """Per session and symbol, from bars up to that session's close: tradeable, day return, and the average tradeable stock's day."""
    c, v = bars["close"], bars["volume"]
    adt = (c * v).rolling(p["adt_sessions"], min_periods=p["adt_min_sessions"]).median()
    liquid = (adt >= p["adt_floor"]) & (c >= p["min_price"])
    day = c / c.shift(1) - 1
    day = day.where(day.abs() <= p["max_abs_day"])
    return liquid, day, day.where(liquid).mean(axis=1)


def flag(calls: pd.DataFrame, sessions: pd.DatetimeIndex, day: pd.DataFrame, mkt: pd.Series, ev: dict, p: dict) -> pd.DataFrame:
    """One boolean column per rule for calls with `symbol` and `session`; the trade would open at the next session."""
    out = calls.copy()
    k = sessions.get_indexer(pd.DatetimeIndex(out.session))
    d = np.array([day.at[s, y] if y in day.columns else np.nan for s, y in zip(out.session, out.symbol)], float)
    m = mkt.reindex(out.session).to_numpy(float)

    def recent(events, n):
        return np.array([any(0 <= i - e < n for e in events.get(y, ())) for i, y in zip(k, out.symbol)], bool)
    out["up_weak_market"] = (d >= p["up"]) & (m <= p["weak_market"])
    out["up_no_results"] = (d - m >= p["up"]) & ~recent(ev["results"], p["results_sessions"] + 1)
    out["bonus_split"] = recent(ev["bonus"], p["bonus_wait"])
    out["ipo_lockin"] = [y in ev["ipo"] and 0 <= i + 1 - ev["ipo"][y] < p["ipo_sessions"] for i, y in zip(k, out.symbol)]
    out["weak_cash"] = recent(ev["cash"], p["cash_sessions"])
    out["skip"] = out[list(RULES)].any(axis=1)
    return out


def flagged_calls(con, start: str, end: str, p: dict = P):
    sessions = F.load_sessions(con)
    since = pd.Timestamp(start)
    bars = {c: x.reindex(sessions[sessions >= since - pd.Timedelta(days=50)]) for c, x in load_bars(con, since - pd.Timedelta(days=50)).items()}
    liquid, day, mkt = known_at_close(bars, p)
    calls = F.latest_call_per_session(load_calls(con, start, end), sessions)
    calls = calls[calls.session.between(since, pd.Timestamp(end))]
    ok = [y in liquid.columns and bool(liquid.at[s, y]) for s, y in zip(calls.session, calls.symbol)]
    f = flag(calls[ok].reset_index(drop=True), sessions, day, mkt, load_events(con, sessions, since, p), p)
    f["buy"] = f.classification.isin(F.LONG_CLASSES)
    return f, sessions, bars


def count(f: pd.DataFrame) -> str:
    b = f[f.buy]
    per = b.groupby("session").agg(buys=("skip", "size"), skipped=("skip", "sum"))
    lines = [f"tradeable ranked names {len(f)}, Buys {len(b)}, sessions with a Buy {len(per)} ({per.index.min().date()} to {per.index.max().date()})"]
    for r in (*RULES, "skip"):
        only = b[r] & (b[list(RULES)].sum(axis=1) == 1) if r != "skip" else b[r]
        lines.append(f"  {r:16s} Buys removed {int(b[r].sum()):5d} ({b[r].mean():6.2%}), by no other rule {int(only.sum()):5d}, "
                     f"sessions {b[b[r]].session.nunique():3d}, stocks {b[b[r]].symbol.nunique():4d} | same rule on all names {f[r].mean():6.2%}")
    lines.append(f"Buys a session: median {per.buys.median():.0f}, min {per.buys.min()}; skipped: median {per.skipped.median():.0f}")
    for lo in (1, 3, 5):
        lines.append(f"  sessions with >= {lo} skipped and >= 5 kept: {int(((per.skipped >= lo) & (per.buys - per.skipped >= 5)).sum())}")
    lines.append("by month, Buys/skipped: " + str({str(m): (int(g.buys.sum()), int(g.skipped.sum())) for m, g in per.groupby(per.index.to_period('M'))}))
    return "\n".join(lines)


def add_returns(f: pd.DataFrame, sessions: pd.DatetimeIndex, bars: dict, p: dict) -> pd.DataFrame:
    """Next open to the open `hold` sessions later. Opens locked at the band and series breaks are left out of every group."""
    o, h, l, c = (bars[x] for x in ("open", "high", "low", "close"))
    jump = ((c / c.shift(1) - 1).abs() > p["max_abs_day"])
    at, n, out = {s: i for i, s in enumerate(c.index)}, p["hold"], []
    for s, g in f.groupby("session"):
        i = at[s]
        if i + 1 + n >= len(c.index) or o.iloc[i + 1 + n].count() < 500:
            continue
        gap = o.iloc[i + 1] / c.iloc[i] - 1
        locked = (h.iloc[i + 1] == l.iloc[i + 1]) | ((gap >= p["locked_gap"]) & (o.iloc[i + 1] >= h.iloc[i + 1] * 0.9999))
        r = o.iloc[i + 1 + n] / o.iloc[i + 1] - 1
        r = r.where((r.abs() <= p["max_abs_return"]) & ~locked & ~jump.iloc[i + 1:i + 2 + n].any())
        g = g.assign(raw=r.reindex(g.symbol).to_numpy(float), locked=locked.reindex(g.symbol).to_numpy())
        out.append(g.assign(fwd=F._winsorise(g.raw)))
    return pd.concat(out, ignore_index=True) if out else f.iloc[:0].assign(raw=np.nan, locked=False, fwd=np.nan)


def gap_by_session(g: pd.DataFrame, p: dict, col: str = "fwd", rule: str = "skip") -> pd.Series:
    """Mean of the kept Buys minus mean of the skipped ones, in percent, on sessions with enough of both."""
    b = g[g.buy].dropna(subset=["fwd"])
    out = {}
    for s, x in b.groupby("session"):
        a, k = x.loc[x[rule], col], x.loc[~x["skip"], col]
        if x["skip"].sum() >= p["min_skipped"] and len(k) >= p["min_kept"] and len(a):
            out[s] = (k.mean() - a.mean()) * 100
    return pd.Series(out, dtype=float)


def random_removal(g: pd.DataFrame, used, p: dict, seed: int = 0) -> np.ndarray:
    """The same statistic when as many Buys are removed at random on each session."""
    b, rng, tot = g[g.buy & g.session.isin(used)].dropna(subset=["fwd"]), np.random.default_rng(seed), np.zeros(p["draws"])
    for _, x in b.groupby("session"):
        v, m = x.fwd.to_numpy() * 100, int(x["skip"].sum())
        take = np.argpartition(rng.random((p["draws"], len(v))), m - 1, axis=1)[:, :m]
        a = v[take].sum(axis=1)
        tot += (v.sum() - a) / (len(v) - m) - a / m
    return tot / len(used)


def judge(d: pd.Series, raw: pd.Series, draws: np.ndarray, p: dict) -> dict:
    s, half = calibrated_nw(d, p["hold"]), len(d) // 2
    one = s["p_cal"] / 2 if s["mean"] > 0 else 1 - s["p_cal"] / 2
    a, b = float(d.iloc[:half].mean()), float(d.iloc[half:].mean())
    beat = float((draws < d.mean()).mean())
    ok = one < p["alpha"] and a > 0 and b > 0 and raw.mean() > 0 and beat >= 0.95
    se = abs(s["mean"] / s["t_nw"])
    return {"sessions": len(d), "effective": len(d) / p["hold"], "gap_pct": s["mean"], "t": s["t_nw"], "p_one_sided": one, "first_half": a,
            "second_half": b, "unclipped": float(raw.mean()), "beats_random_removals": beat, "provable_gap_pct": (s["crit95"] + 0.84) * se,
            "conditions_met": bool(ok), "verdict": "LOW-DATA" if len(d) / p["hold"] < F.MIN_DATES_RELIABLE else "PASS" if ok else "FAIL"}


def levels(g: pd.DataFrame, used) -> pd.DataFrame:
    """Per-session means, then averaged, percent: own return and return against the average tradeable ranked name."""
    x = g[g.session.isin(used)].dropna(subset=["fwd"])
    base = x.groupby("session").fwd.mean()
    groups = {"all Buys": x.buy, "kept Buys": x.buy & ~x["skip"], "skipped Buys": x.buy & x["skip"], "every ranked name": x.buy | True}
    out = {}
    for name, m in groups.items():
        own = x[m].groupby("session").fwd.mean()
        e = (own - base).mean() * 100
        out[name] = {"trades": int(m.sum()), "own, before costs": own.mean() * 100, "own, 0.30%": own.mean() * 100 - .3, "own, 0.50%": own.mean() * 100 - .5,
                     "v average, before costs": e, "v average, 0.30%": e - .3, "v average, 0.50%": e - .5}
    return pd.DataFrame(out).T


def history(f, sessions, bars, p: dict) -> str:
    g = add_returns(f, sessions, bars, p)
    b, d = g[g.buy], gap_by_session(g, p)
    j = judge(d, gap_by_session(g, p, "raw"), random_removal(g, d.index, p), p)
    lines = [f"graded Buys {int(b.fwd.notna().sum())} of {len(b)}; locked at the open {int(b.locked.sum())} ({b.locked.mean():.1%}); calls {g.session.min().date()} to {g.session.max().date()}",
             "PRIMARY kept minus skipped: " + str({k: round(v, 4) if isinstance(v, float) else v for k, v in j.items()}),
             levels(g, d.index).round(2).to_string(), "each rule alone, kept minus skipped (descriptive):"]
    for r in RULES:
        x = gap_by_session(g, p, rule=r)
        lines.append(f"  {r:16s} Buys {int((b[r] & b.fwd.notna()).sum()):4d} sessions {len(x):3d} gap {x.mean():+.2f}%" if len(x) else f"  {r:16s} no graded Buy")
    return "\n".join(lines)


def forward(f, sessions, bars, p: dict) -> str:
    """Counts only, until a decision is due; then the decision and the combined gap, nothing by rule or against the market."""
    g = add_returns(f, sessions, bars, p)
    d = gap_by_session(g, p)
    n, stop, end = len(d), p["futility_sessions"], p["verdict_sessions"]
    if n >= stop and d.iloc[:stop].mean() <= 0:
        return f"STOPPED (futile) after {stop} sessions: kept minus skipped is zero or less"
    if n < end:
        return f"WAIT: {n} of {end} sessions graded" + ("; past the futility point, continues" if n >= stop else "")
    d = d.iloc[:end]
    return str(judge(d, gap_by_session(g, p, "raw").loc[d.index], random_removal(g, d.index, p), p))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    m = ap.add_mutually_exclusive_group(required=True)
    for x in ("--count", "--history", "--forward"):
        m.add_argument(x, action="store_true")
    a = ap.parse_args(argv)
    from db_compat import connect
    con = connect()
    try:
        sessions = F.load_sessions(con)
        start, end = (P["forward_start"], sessions[-1].date().isoformat()) if a.forward else (P["history_start"], P["history_end"])
        if pd.Timestamp(end) < pd.Timestamp(start):
            print("WAIT: no session yet")
            return 0
        f, sessions, bars = flagged_calls(con, start, end)
    finally:
        con.close()
    print(count(f) if a.count else history(f, sessions, bars, P) if a.history else forward(f, sessions, bars, P))
    return 0


if __name__ == "__main__":
    sys.exit(main())
