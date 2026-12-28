"""Replay for PREREGISTRATION.md. Read-only. Usage: python research/out/screener-alpha-20261228/replay.py"""
import datetime as dt
import os
import statistics
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "src", "server"))
import screener_performance as sp  # noqa: E402
from db_compat import connect  # noqa: E402


def scores(g: pd.DataFrame) -> pd.DataFrame:
    by = {k: v for k, v in g.groupby("key")}
    wrs = [sp._wr_from_list(list(v.sr)) for v in by.values() if len(v) >= 10]
    prior = statistics.mean([w for w in wrs if w is not None]) if wrs else 0.52
    k = sp.K_PRIOR_STARTUP if len(by) < 50 else sp.K_PRIOR_MATURE
    out = {}
    for key, v in by.items():
        if len(v) < 30:
            continue
        m = sp._metrics_from_list(list(v.sr), [None if pd.isna(x) else x for x in v.nf])
        b = v.dropna(subset=["nf"])
        alpha = {"live": m["alpha"] or 0, "rows": (b.sr - b.nf).mean() if len(b) else 0, "signed": (b.sr - b.sign * b.nf).mean() if len(b) else 0}
        rest = (0.40 * (len(v) * sp._wr_from_list(list(v.sr)) + k * prior) / (len(v) + k)
                + 0.20 * min(max(m["sharpe"] / 3, 0), 1) + 0.10 * (1 - min(abs(m["max_drawdown"]) / 20, 1)))
        out[key] = {a: rest + 0.30 * min(max((x + 5) / 15, 0), 1) for a, x in alpha.items()}
    return pd.DataFrame.from_dict(out, orient="index")


def main() -> None:
    with connect() as c:
        sent = {f"{r[1].lower()}/{r[0]}": r[2] for r in c.execute("SELECT scan_id, source, inferred_sentiment FROM screener_master").fetchall()}
        d = pd.DataFrame([tuple(r) for r in c.execute(
            "SELECT screener_id, source, symbol, CAST(appeared_date AS date), return_20d, nifty_ret_20d FROM screener_appearances "
            "WHERE outcome_20d IN ('WIN','LOSS','NEUTRAL') AND return_20d IS NOT NULL").fetchall()], columns=["sid", "src", "sym", "day", "r", "nf"])
    d["day"] = pd.to_datetime(d.day)
    d["key"] = d.src + "/" + d.sid
    d["tag"] = d.key.map(sent)
    d["sign"] = d.tag.map(sp._sign_for_sentiment)
    d["sr"] = d.sign * d.r
    d["ex"] = d.sign * (d.r - d.day.map(d.drop_duplicates(["day", "sym"]).groupby("day").r.mean()))
    days = sorted(d.day.unique())
    print(f"rows {len(d)}, days {len(days)}, {days[0]:%Y-%m-%d} to {days[-1]:%Y-%m-%d}, with Nifty {d.nf.notna().mean():.1%}")
    res = []
    for i in range(20, len(days), 20):
        past = d[d.day < days[i] - dt.timedelta(days=sp.RESOLUTION_LAG_DAYS)]
        win = d[(d.day >= days[i]) & (d.day <= days[min(i + 19, len(days) - 1)]) & d.tag.isin(["bullish", "bearish"])]
        if past.empty:
            continue
        s = scores(past)
        t = win.groupby("key").ex.agg(["mean", "size"])
        j = s.join(t[t["size"] >= 10], how="inner") if len(s) else s
        if len(j) >= 30:
            res.append({"date": f"{days[i]:%Y-%m-%d}", "screeners": len(j), **{a: j[a].corr(j["mean"], method="spearman") for a in ("live", "rows", "signed")}})
    r = pd.DataFrame(res)
    print(r.round(3).to_string(index=False))
    for a in ("rows", "signed"):
        x = r[a] - r.live
        print(f"{a} minus live: mean {x.mean():+.4f}, better on {(x > 0).sum()} of {len(x)}, t {x.mean() / (x.std() / len(x) ** .5):.2f}"
              f" -> {'LOW-DATA' if len(x) < 20 else 'grade it'}")


if __name__ == "__main__":
    main()
