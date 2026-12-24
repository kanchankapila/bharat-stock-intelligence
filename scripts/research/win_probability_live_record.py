"""AF-20261223-42: grade win_probability by when each score was written. Read-only.
Rules: docs/audits/2026-12-25-win-probability-live-record-preregistration.md"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src", "server"))
from db_compat import connect  # noqa: E402
from factor_edge import _forward_returns, _mean_benchmark, _metrics, _verdict, _effective_dates  # noqa: E402

LAST = "2026-12-18"
MODEL_437 = pd.Timestamp("2026-12-08 20:07:47", tz="UTC")
H = (1, 5, 21)


def arms(scored_at: pd.Series, next_open: pd.Series) -> dict:
    unknown = scored_at.isna()
    late = ~unknown & (scored_at >= next_open)
    return {"stored": unknown | ~unknown, "no_late": ~late, "proven": ~unknown & ~late,
            "unknown": unknown, "current": scored_at >= MODEL_437}


def main():
    con = connect()
    con.execute("SET statement_timeout = '120s'")
    df = pd.DataFrame(con.execute(
        "SELECT symbol, date::text, win_probability, win_probability_scored_at AS scored_at FROM technical_signals "
        "WHERE win_probability IS NOT NULL AND win_probability <> 'NaN' AND date::text <= ?", (LAST,)).fetchall(),
        columns=["symbol", "date", "win_probability", "scored_at"])
    df["date"] = pd.to_datetime(df["date"])
    df["scored_at"] = pd.to_datetime(df["scored_at"], utc=True)
    assert df.scored_at.notna().any(), "write times not read (db_compat rows are keyed by column name)"
    oh = _forward_returns(con, (df.date.min() - pd.Timedelta(days=7)).strftime("%Y-%m-%d"), H, entry="open")
    con.close()
    # A session is a day most names traded; a handful of stray bars must not count as the next open.
    n = oh.groupby("date").symbol.nunique()
    days = pd.Series(sorted(n[n > 500].index))
    nxt = dict(zip(days, days.shift(-1)))
    df["next_open"] = (df.date.map(nxt) + pd.Timedelta(hours=9, minutes=15)).dt.tz_localize("Asia/Kolkata")
    m = df.merge(oh[["symbol", "date"] + [f"fwd_{N}" for N in H]], on=["symbol", "date"])
    for N in H:
        m[f"xs_{N}"] = m.groupby("date")[f"fwd_{N}"].transform(lambda x: x - x.median())
    parts = {k: m[v] for k, v in arms(m.scored_at, m.next_open).items()}
    parts |= {f"month {p}": g for p, g in m.groupby(m.date.dt.strftime("%Y-%m"))}  # description only
    print({k: (len(g), g.date.nunique()) for k, g in parts.items() if not k.startswith("month")})
    print(f"{'arm':14}{'h':>3}{'IC':>9}{'p':>8}{'dates':>7}{'eff':>7}{'top50 excess':>14}  verdict")
    for name, g in parts.items():
        for N in H:
            r = _metrics(g, "win_probability", N, 10, 100)
            if r is None:
                print(f"{name:14}{N:3}  too few rows"); continue
            ic, _, _, dates, syms, p = r
            exc = _mean_benchmark(g, "win_probability", N, 10)[0]
            print(f"{name:14}{N:3}{ic:9.4f}{p:8.3f}{dates:7}{_effective_dates(dates, N):7.1f}{exc * 100:13.3f}%  {_verdict(ic, p, dates, syms, N)}")


if __name__ == "__main__":
    t = pd.to_datetime(pd.Series(["2026-10-01 12:00", None, "2026-10-01 01:00"]), utc=True)
    o = pd.to_datetime(pd.Series(["2026-10-01 03:45"] * 3), utc=True)
    a = arms(t, o)
    assert a["no_late"].tolist() == [False, True, True] and a["proven"].tolist() == [False, False, True]
    main()
