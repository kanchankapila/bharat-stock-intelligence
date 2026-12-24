"""AF-20261126-10: does the intraday blend order stocks better without breakout? Read-only.

Rules: docs/audits/2026-11-26-intraday-blend-arms-preregistration.md. One look: it refuses, before
reading any return, until 20 completed sessions carry reversal_score.
  python research/out/af-20261126-10/grade_arms.py              # production, from the repo root
  python research/out/af-20261126-10/grade_arms.py --self-test  # made-up data, no database

Readings of the protocol fixed on 2026-12-22, before any cohort return was read:
- "beats P as well as A" = mean paired daily IC difference against P above 0.
- Returns are graded unclipped; the same bar with returns clipped at +/-20% is printed as a check only.
- Bars with a price of 0 or less are dropped (vendor empty slots, AF-20261221-05).
Added 2026-12-24, from bar and cycle counts only, still before any cohort return was read:
- 2026-12-18 (laptop outage: 11 cycles) counts as a session, because it carries reversal_score. The verdict
  without it is printed as a check only.
- A symbol whose stored bars stop before 15:00 IST has no session-close exit and is dropped for that day.
- The last session is graded on the bars of its 15:30 fetch, before the evening vendor step.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

START, SESSIONS, MIN_SYMBOLS = "2026-11-27", 20, 50
W_SCREENER, W_BREAKOUT, W_REVERSAL, NEWS_TILT = 0.2982, 0.3018, 0.40, 0.155
COST_ROUND_TRIP, SEEDS, T_BAR, IC_BAR = 0.30, 5, 2.43, 0.010
PLACEBO = [f"P{i}" for i in range(SEEDS)]


def blend(g, scr, brk, rev):
    parts = np.column_stack([g["screener_score"], brk, g["reversal_score"]]).astype(float)
    w = np.where(np.isfinite(parts), np.array([scr, W_BREAKOUT, rev]), 0.0)
    news = np.clip(np.nan_to_num(g["news_sentiment"].to_numpy(float)), -1, 1)
    return np.nansum(np.nan_to_num(parts) * w, axis=1) / w.sum(axis=1) * (1 + NEWS_TILT * news)


def scores(g, rng):
    brk = g["breakout_score"].to_numpy(float)
    none = np.full(len(g), np.nan)
    out = {"A": blend(g, W_SCREENER, brk, W_REVERSAL), "B": blend(g, W_SCREENER, none, W_REVERSAL),
           "C": blend(g, 0.0, none, W_REVERSAL)}
    out.update({p: blend(g, W_SCREENER, rng.permutation(brk), W_REVERSAL) for p in PLACEBO})
    return out


def rebuild_corr(h):
    """Validity gate: Spearman of rebuilt arm A with the stored score, per cycle."""
    return [pd.Series(blend(g, W_SCREENER, g["breakout_score"].to_numpy(float), W_REVERSAL)).rank()
            .corr(g["intraday_score"].reset_index(drop=True).astype(float).rank())
            for _, g in h.groupby("cycle_at") if len(g) >= MIN_SYMBOLS]


def grade_day(h, b, seed):
    """One session's rows (day, arm) -> mean IC, top-decile excess and gross over its cycles."""
    h, b = h.copy(), b[(b["open"] > 0) & (b["close"] > 0)].copy()
    h["t"] = pd.to_datetime(h["cycle_at"], format="ISO8601").dt.tz_localize("UTC").astype("datetime64[ns, UTC]")
    b["t"] = pd.to_datetime(b["datetime"], utc=True).astype("datetime64[ns, UTC]")
    b = b.sort_values("t")
    last = b.groupby("symbol")["t"].transform("max").dt.tz_convert("Asia/Kolkata")
    b = b[last.dt.hour >= 15]
    m = pd.merge_asof(h.sort_values("t"), b[["symbol", "t", "open"]].rename(columns={"t": "bar_t"}), left_on="t",
                      right_on="bar_t", by="symbol", direction="forward", allow_exact_matches=False)
    m = m[m["open"].notna()].join(b.groupby("symbol")["close"].last().rename("exit"), on="symbol")
    m["ret"] = (m["exit"] / m["open"] - 1) * 100
    rng, rows = np.random.default_rng(seed), []
    for _, g in m.sort_values("symbol").groupby("cycle_at"):
        if len(g) < MIN_SYMBOLS:
            continue
        ret, rank = g["ret"].to_numpy(), g["ret"].rank().to_numpy()
        clipped, n = np.clip(ret, -20, 20), max(1, len(g) // 10)
        for arm, s in scores(g, rng).items():
            top = np.argsort(-s, kind="stable")[:n]
            ic = np.corrcoef(pd.Series(s).rank(), rank)[0, 1] if np.ptp(s) > 0 else np.nan
            rows.append((arm, ic, ret[top].mean() - ret.mean(), ret[top].mean(), clipped[top].mean() - clipped.mean()))
    return pd.DataFrame(rows, columns=["arm", "ic", "excess", "gross", "excess_clip"]).groupby("arm").mean()


def verdict(daily):
    """daily: MultiIndex (day, arm). Prints each arm and returns {arm: passed}."""
    w = {c: daily[c].unstack("arm").sort_index() for c in daily.columns}
    for c in w:
        w[c]["P"] = w[c][PLACEBO].mean(axis=1)
    for arm in "ABCP":
        print(f"{arm}  IC {w['ic'][arm].mean():+.4f}  top-decile excess {w['excess'][arm].mean():+.3f}% "
              f"(clipped {w['excess_clip'][arm].mean():+.3f}%)  gross {w['gross'][arm].mean():+.3f}%  "
              f"net {w['gross'][arm].mean() - COST_ROUND_TRIP:+.3f}%")
    passed = {}
    for arm in "BC":
        d = w["ic"][arm] - w["ic"]["A"]
        t, half = d.mean() / (d.std(ddof=1) / np.sqrt(len(d))), len(d) // 2
        bars = {"IC diff >= 0.010": d.mean() >= IC_BAR, "t >= 2.43": t >= T_BAR,
                "both halves": d.iloc[:half].mean() > 0 and d.iloc[half:].mean() > 0,
                "top decile not lower": w["excess"][arm].mean() >= w["excess"]["A"].mean(),
                "beats placebo": (w["ic"][arm] - w["ic"]["P"]).mean() > 0}
        passed[arm] = all(bool(v) for v in bars.values())
        print(f"{arm} - A: {d.mean():+.4f} (t {t:+.2f}), halves {d.iloc[:half].mean():+.4f} / {d.iloc[half:].mean():+.4f}, "
              f"minus placebo {(w['ic'][arm] - w['ic']['P']).mean():+.4f}  {'PASS' if passed[arm] else 'FAIL'}  "
              + ", ".join(k for k, v in bars.items() if not v))
    return passed


def run(days, load):
    """load(day) -> (history rows, bars). Two passes so the gate is read before any return."""
    if len(days) < SESSIONS:
        print(f"LOW-DATA: {len(days)} of {SESSIONS} sessions; nothing graded")
        return None
    corr = [c for d in days for c in rebuild_corr(load(d, False)[0])]
    print(f"validity: median rank correlation with the stored score {np.median(corr):.4f} over {len(corr)} cycles")
    if not np.median(corr) >= 0.99:
        print("INVALID: arm A does not reproduce the published score; nothing graded")
        return None
    daily = pd.concat({d: grade_day(*load(d, True), seed=i) for i, d in enumerate(days)}, names=["day"])
    return verdict(daily), daily


def production():
    sys.path.insert(0, "src/server")
    from db_compat import connect
    conn = connect()
    conn.execute("SET default_transaction_read_only = on")
    conn.execute("SET statement_timeout = '120s'")

    def frame(sql, params):
        return pd.DataFrame([dict(r) for r in conn.execute(sql, params).fetchall()])

    # A session is complete once its closing bars are in: the last fetch starts at 15:30 and takes minutes.
    cutoff = (pd.Timestamp.now(tz="Asia/Kolkata") - pd.Timedelta(hours=16)).strftime("%Y-%m-%d")
    found = frame("SELECT DISTINCT CAST(computed_at AS TEXT) AS day FROM intraday_recommendations_history "
                  "WHERE CAST(computed_at AS TEXT) >= ? AND reversal_score IS NOT NULL", (START,))
    days = sorted(d for d in found.get("day", []) if d <= cutoff)[:SESSIONS]
    print(f"cohort {days[:1]}..{days[-1:]} ({len(days)} sessions)")

    def load(day, bars):
        h = frame("SELECT symbol, cycle_at, intraday_score, screener_score, breakout_score, reversal_score, news_sentiment "
                  "FROM intraday_recommendations_history WHERE computed_at = ? AND reversal_score IS NOT NULL", (day,))
        b = frame("SELECT symbol, datetime, open, close FROM intraday_ohlcv WHERE interval='15m' AND datetime >= ? "
                  "AND datetime <= ?", (f"{day}T00:00:00+05:30", f"{day}T23:59:59+05:30")) if bars else None
        conn.rollback()
        return h, b

    result = run(days, load)
    if result:
        result[1].to_csv(Path(__file__).with_name("daily.csv"))
        print("\ncheck only, without 2026-12-18 (not the verdict):")
        verdict(result[1].drop("2026-12-18", level="day", errors="ignore"))


def self_test():
    def world(effect, stored_noise=0.0):
        def load(day, bars):
            rng = np.random.default_rng(int(day[-2:]) + 100)
            n, open_ts = 150, pd.Timestamp(f"{day}T09:15:00+05:30")
            sym = [f"S{i:03d}" for i in range(n)]
            hs = []
            for k in range(1, 6):
                g = pd.DataFrame({"symbol": sym, "screener_score": 50.0, "breakout_score": rng.uniform(0, 100, n),
                                  "reversal_score": rng.uniform(0, 100, n) if k == 1 else hs[0]["reversal_score"],
                                  "news_sentiment": np.where(rng.random(n) < .1, .5, np.nan)})
                g["cycle_at"] = (open_ts + pd.Timedelta(minutes=15 * k + 2)).tz_convert("UTC").tz_localize(None).isoformat()
                g["intraday_score"] = scores(g, rng)["A"] * 0.8 + rng.normal(0, 1, n) * stored_noise
                hs.append(g)
            rate = effect * (hs[0]["reversal_score"].to_numpy() - 50) / 50 + rng.normal(0, .3, n)
            bs = []
            for k in range(25):
                ts = (open_ts + pd.Timedelta(minutes=15 * k)).isoformat()
                bs.append(pd.DataFrame({"symbol": sym, "datetime": ts, "open": 100 + rate * k / 10,
                                        "close": 100 + rate * (k + 1) / 10}))
            bs = [x[x["symbol"] != "S001"] if k > 10 else x for k, x in enumerate(bs)]  # an outage: no exit
            bs[-1].loc[0, "close"] = 0.0  # a vendor empty slot must not grade as -100%
            return pd.concat(hs), pd.concat(bs)
        return load

    days = [f"2026-12-{i:02d}" for i in range(1, 21)]
    passed, daily = run(days, world(0.3))
    assert passed == {"B": True, "C": True} and daily["gross"].min() > -50
    h, b = world(0.3)(days[0], True)
    without = [x[x["symbol"] != "S001"] for x in (h, b)]
    assert grade_day(h.assign(breakout_score=50.0), b, 1).equals(
        grade_day(without[0].assign(breakout_score=50.0), without[1], 1)), "no close bar, no grade"
    assert run(days, world(0.0))[0] == {"B": False, "C": False}
    assert run(days, world(-0.3))[0] == {"B": False, "C": False}
    assert run(days, world(0.3, stored_noise=30.0)) is None, "validity gate"
    assert run(days[:19], None) is None, "under 20 sessions must not load anything"
    print("self-test ok")


if __name__ == "__main__":
    self_test() if "--self-test" in sys.argv else production()
