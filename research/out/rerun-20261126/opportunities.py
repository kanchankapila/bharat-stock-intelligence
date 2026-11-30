"""Pre-registered: docs/audits/2026-11-26-rerun-and-opportunities-preregistration.md (Parts B and C). Read-only."""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "research", "out", "intraday-open-signals-20261126"))
sys.path.insert(0, os.path.join(ROOT, "src", "server"))
import study as S  # noqa: E402
import forward_test_report as F  # noqa: E402
from db_compat import connect  # noqa: E402

T_BAR = 2.47


def tstat(x):
    x = pd.Series(x).dropna()
    return x.mean() / (x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 2 else float("nan")


def halves(x):
    x = pd.Series(x).dropna()
    h = len(x) // 2
    return x.iloc[:h].mean(), x.iloc[h:].mean()


def leg(u, mask, sign, cost):
    g = u[mask].copy()
    g["v"] = sign * g.r930 - cost
    return g.groupby("d").agg(v=("v", "mean"), n=("v", "size"))


def o1(u):
    out = ["O1 extreme gap fade (point-in-time F&O, ADT>=10cr; entry 09:30 open, exit 15:00 close)"]
    u = u.dropna(subset=["H3", "r930"])
    for thr, judged in [(2.0, True), (3.0, False)]:
        for name, mask, sign in [("long gap<=-%.0f%%" % thr, u.H3 <= -thr, 1), ("short gap>=+%.0f%%" % thr, u.H3 >= thr, -1)]:
            r = leg(u, mask, sign, S.RT)
            st = leg(u, mask, sign, 0.50)
            a, b = halves(r.v)
            ok = judged and r.v.mean() > 0 and tstat(r.v) >= T_BAR and a > 0 and b > 0
            out.append(f"  {name}: days {len(r)}, trades {int(r.n.sum())}, net30 {r.v.mean():+.3f}% t {tstat(r.v):+.2f} "
                       f"halves {a:+.3f}/{b:+.3f} | gross {(r.v + S.RT).mean():+.3f}% | net50 {st.v.mean():+.3f}%"
                       + (f" | {'PASS' if ok else 'FAIL'}" if judged else " | (reported, not judged)"))
    return "\n".join(out)


def o2(w, daily):
    con = connect()
    sessions = F.load_sessions(con)
    calls = F.latest_call_per_session(F.load_calls(con, S.START), sessions)
    nxt = {s: sessions[i + 1] for i, s in enumerate(sessions[:-1])}
    calls["d"] = [nxt.get(s) for s in calls.session]
    calls = calls.dropna(subset=["d"])
    calls["d"] = pd.to_datetime(calls.d).dt.date
    buys = calls[calls.classification.isin(["Buy", "Strong Buy"])][["symbol", "d"]]
    dopen = daily.copy()
    dopen["d"] = pd.to_datetime(dopen.d).dt.date
    u = w[(w.adt >= 10)].dropna(subset=["H3"]).merge(buys, on=["symbol", "d"]).merge(
        dopen[["symbol", "d", "open"]].rename(columns={"open": "dopen"}), on=["symbol", "d"], how="left")
    u = u[u.dopen > 0]
    u["save"] = ((u.dopen - u["close_15:00"]) / u.dopen * 100).clip(-20, 20)
    u["up"] = u.H3 >= 1.0
    rows = []
    for d, g in u.groupby("d"):
        gu, go = g[g.up], g[~g.up]
        all_save = g.save.mean()
        if len(gu) >= 1 and len(go) >= 3:
            rows.append((d, gu.save.mean() - go.save.mean(), gu.save.mean(), all_save, len(gu), len(go)))
        else:
            rows.append((d, np.nan, gu.save.mean() if len(gu) else np.nan, all_save, len(gu), len(go)))
    r = pd.DataFrame(rows, columns=["d", "D", "up_save", "all_save", "nu", "no"])
    rd = r.dropna(subset=["D"])
    a, b = halves(rd.D)
    ok = rd.D.mean() > 0 and tstat(rd.D) >= T_BAR and a > 0 and b > 0
    return (f"O2 gap-up delay for Buy/Strong Buy entries (ADT>=10cr; open -> 15:00 close)\n"
            f"  sessions with Buy names and pre-open {len(r)}; graded days {len(rd)}; gap-up names "
            f"{int(r.nu.sum())}, other {int(r.no.sum())}\n"
            f"  D (gap-up minus other, same day) {rd.D.mean():+.3f}% t {tstat(rd.D):+.2f} halves {a:+.3f}/{b:+.3f}"
            f" | {'PASS' if ok else 'FAIL'}\n"
            f"  raw saving of gap-up names {r.up_save.mean():+.3f}% (t {tstat(r.up_save):+.2f}) | "
            f"always-delay saving, all Buy names {r.all_save.mean():+.3f}% (t {tstat(r.all_save):+.2f})")


def part_c(w, ehp, scr, bars, fut):
    pit = set(zip(fut.symbol, fut.d))
    fdays = set(fut.d)
    w = w[w.d.isin(fdays)].copy()
    w["fno"] = [(s, d) in pit for s, d in zip(w.symbol, w.d)]
    prim = w[w.fno & (w.adt >= 10)]
    print("\n===== PART C: H1-H6 on point-in-time F&O, ADT>=10cr (judgement after results) =====")
    print(f"futures sessions {len(fdays)}; median pit F&O names/day "
          f"{int(w[w.fno].groupby('d').symbol.nunique().median())}")
    print(S.h1(w, ehp, prim))
    for h, rc in [("H2", "r930"), ("H3", "r930"), ("H4", "r930"), ("H5", "r1015")]:
        print(S.ic_study(prim, h, rc, h))
    print(S.h6(scr, bars, prim))
    return prim


def main():
    bars, sessions, daily, pre, ca, stocks, ehp, scr = S.load()
    w = S.build(bars, sessions, daily, pre, ca, stocks)
    fut = S.q("SELECT DISTINCT symbol, trade_date AS d FROM stock_futures_eod_history WHERE trade_date >= %s", (S.START,))
    fut["d"] = pd.to_datetime(fut.d).dt.date
    daily_o = S.q("SELECT symbol, date AS d, open FROM stock_ohlcv WHERE date >= %s", (S.START,))
    prim = part_c(w, ehp, scr, bars, fut)
    print("\n===== PART B =====")
    print(o1(prim))
    print(o2(w, daily_o))


if __name__ == "__main__":
    main()
