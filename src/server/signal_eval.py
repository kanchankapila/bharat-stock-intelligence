"""Shared evaluation maths for cross-sectional signals (AF-20261202-12).

Every short-horizon study in this repo re-implemented daily IC, a t-test and a cost charge in its
own script. This module is the one copy, matching standard practice:

* daily Spearman rank IC (the Alphalens definition);
* Newey-West (HAC) t on the daily IC series instead of throwing away overlapping dates, lag at
  least horizon-1 (overlapping h-day windows make the IC an MA(h-1) process);
* a book that charges cost only on the names that actually change (turnover-aware), so a slow
  signal is not billed a full round trip every period;
* sector / control neutralisation, so a size or sector tilt is not read as skill;
* Holm and Benjamini-Hochberg across a study's family of tests, and the deflated Sharpe ratio
  (Bailey and Lopez de Prado) for a book picked from several variants;
* a within-date shuffled placebo.

Pure functions on a long panel (one row per date x symbol). No database access.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy.stats import norm

EULER_GAMMA = 0.5772156649015329


def daily_rank_ic(df: pd.DataFrame, sig: str, ret: str, date: str = "date", min_n: int = 30) -> pd.Series:
    """Spearman rank correlation of `sig` with `ret` across symbols, one value per date."""
    d = df[[date, sig, ret]].dropna()

    def one(g):
        if len(g) < min_n:
            return np.nan
        return g[sig].rank().corr(g[ret].rank())

    return d.groupby(date)[[sig, ret]].apply(one).dropna()


def newey_west_t(x: pd.Series, lags: int) -> tuple[float, float, float]:
    """Mean, HAC standard error (Bartlett kernel) and t of a time series."""
    v = pd.Series(x).dropna().to_numpy(dtype=float)
    n = len(v)
    if n < 3:
        return float("nan"), float("nan"), float("nan")
    e = v - v.mean()
    if math.sqrt(e @ e / n) <= 1e-12 * max(1.0, abs(float(v.mean()))):
        return float(v.mean()), float("nan"), float("nan")  # a constant series has no t (float noise would make one up)
    s = e @ e / n
    for k in range(1, min(lags, n - 1) + 1):
        s += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n
    se = math.sqrt(max(s, 0.0) / n) * math.sqrt(n / (n - 1))
    return float(v.mean()), se, (float(v.mean()) / se if se > 0 else float("nan"))


def _nw_t_rows(x: np.ndarray, lags: int) -> np.ndarray:
    """Vectorised Newey-West t of each row of `x` (same formula as newey_west_t)."""
    n = x.shape[1]
    e = x - x.mean(axis=1, keepdims=True)
    s = (e * e).sum(axis=1) / n
    for k in range(1, min(lags, n - 1) + 1):
        s = s + 2 * (1 - k / (lags + 1)) * (e[:, k:] * e[:, :-k]).sum(axis=1) / n
    se = np.sqrt(np.maximum(s, 0.0) / n) * math.sqrt(n / (n - 1))
    return x.mean(axis=1) / se


def calibrated_nw(x: pd.Series, horizon: int, reps: int = 4000, seed: int = 0) -> dict:
    """Newey-West t with a p-value read off a simulated null instead of the normal curve.

    The raw HAC t over-rejects in samples this short (measured 2026-12-03: at a 5% nominal level a true-null
    5-day series rejects 12.5% of the time with 100 dates, 19% with 32; a 21-day series 25% with 100 dates).
    The null here is iid daily excess summed over `horizon` days, which has the same overlap and length as the
    observed series; `p_cal` is the share of null |t| at least as large as the observed one. Not evaluable when
    the lag exceeds half the sample (the estimator is meaningless there).
    """
    v = pd.Series(x).dropna().to_numpy(dtype=float)
    n = len(v)
    lags = nw_lags(n, horizon) if n >= 3 else 0
    out = {"n": n, "lags": lags, "mean": float("nan"), "t_nw": float("nan"), "crit95": float("nan"),
           "p_cal": float("nan"), "evaluable": False}
    if n < 8 or lags > n / 2:
        return out
    mean, _, t = newey_west_t(pd.Series(v), lags)
    out["mean"], out["t_nw"] = mean, t
    rng = np.random.default_rng(seed)
    c = np.concatenate([np.zeros((reps, 1)), np.cumsum(rng.normal(size=(reps, n + horizon - 1)), axis=1)], axis=1)
    null_t = np.abs(_nw_t_rows(c[:, horizon:] - c[:, :-horizon], lags))
    out["crit95"] = float(np.quantile(null_t, 0.95))
    if t == t:
        out["p_cal"] = float((1 + np.sum(null_t >= abs(t))) / (reps + 1))
    out["evaluable"] = t == t
    return out


def nw_lags(n: int, horizon: int) -> int:
    """At least horizon-1 (the overlap), and at least the usual 4*(n/100)^(2/9) bandwidth."""
    return max(horizon - 1, int(math.floor(4 * (n / 100) ** (2 / 9))))


def ic_summary(ic: pd.Series, horizon: int) -> dict:
    ic = ic.dropna().sort_index()
    n = len(ic)
    if n < 3:
        return {"n_dates": n, "eff_dates": n / max(horizon, 1), "verdict": "NOT EVALUABLE"}
    mean, se, t_nw = newey_west_t(ic, nw_lags(n, horizon))
    cal = calibrated_nw(ic, horizon)
    half = n // 2
    years = ic.groupby(pd.to_datetime(ic.index).year).mean()
    return {
        "n_dates": n,
        "eff_dates": n / max(horizon, 1),
        "mean_ic": mean,
        "icir": float(ic.mean() / ic.std(ddof=1)) if ic.std(ddof=1) > 0 else float("nan"),
        "hit_rate": float((ic > 0).mean()),
        "t_nw": t_nw,
        # The normal-curve p of a HAC t is too small in short samples (see calibrated_nw); report the calibrated one.
        "p_cal": cal["p_cal"],
        "crit95": cal["crit95"],
        "half_1": float(ic.iloc[:half].mean()),
        "half_2": float(ic.iloc[half:].mean()),
        "years_same_sign": f"{int((np.sign(years) == np.sign(mean)).sum())}/{len(years)}",
    }


def select_book(g: pd.DataFrame, sig: str, q: float = 0.1, side: str = "top", prev: set | None = None,
                hold_q: float | None = None, symbol: str = "symbol") -> set:
    """The symbols of one tail decile of `g` (one date). With `hold_q`, a name in `prev` stays while it ranks
    inside the best `hold_q` share, and only the freed slots are refilled from the top."""
    k = max(int(len(g) * q), 1)
    pick = g.nlargest(k, sig) if side == "top" else g.nsmallest(k, sig)
    held = set(pick[symbol])
    if hold_q is not None and prev:
        rk = pd.Series(g[sig].rank(ascending=(side != "top"), method="first").to_numpy(), index=g[symbol].to_numpy())
        keep = sorted((s for s in prev if s in rk.index and rk[s] <= len(g) * hold_q), key=lambda s: rk[s])[:k]
        fill = [s for s in rk.sort_values().index if s not in set(keep)][: k - len(keep)]
        held = set(keep) | set(fill)
    return held


def turnover_book(df: pd.DataFrame, sig: str, ret: str, step: int, q: float = 0.1, side: str = "top",
                  cost_rt: float = 0.30, date: str = "date", symbol: str = "symbol", min_n: int = 30,
                  hold_q: float | None = None) -> pd.DataFrame:
    """Hold one tail decile from each rebalance date (every `step` dates) for that row's `ret`.

    Cost per period = turnover x cost_rt, where turnover is the share of the book that is new
    versus the previous holding (a name replaced pays its exit and the new name's entry, i.e. one
    round trip on that share). Returns per-period gross, turnover, net and the universe mean.

    `hold_q` (rank hysteresis): a name already held stays while it ranks inside the best `hold_q`
    share of the universe, and only the freed slots are refilled from the top. None = rebuild the
    decile from scratch every date.
    """
    d = df[[date, symbol, sig, ret]].dropna()
    dates = sorted(d[date].unique())[::step]
    prev: set = set()
    out = []
    for dt in dates:
        g = d[d[date] == dt]
        if len(g) < min_n:
            continue
        held = select_book(g, sig, q, side, prev, hold_q, symbol)
        pick = g[g[symbol].isin(held)]
        turnover = 1.0 if not prev else len(held - prev) / len(held)
        gross = float(pick[ret].mean())
        out.append((dt, gross, turnover, gross - turnover * cost_rt, float(g[ret].mean()), len(held)))
        prev = held
    return pd.DataFrame(out, columns=["date", "gross", "turnover", "net", "universe", "n"])


def book_summary(b: pd.DataFrame) -> dict:
    """Net excess over the universe per period; periods are disjoint, so a plain t applies."""
    if len(b) < 3:
        return {"periods": len(b), "verdict": "NOT EVALUABLE"}
    ex = b["net"] - b["universe"]
    t = float(ex.mean() / (ex.std(ddof=1) / math.sqrt(len(ex)))) if ex.std(ddof=1) > 0 else float("nan")
    yrs = ex.groupby(pd.to_datetime(b["date"]).dt.year).mean()
    return {"periods": len(b), "net_excess": float(ex.mean()), "t": t,
            "gross_excess": float((b["gross"] - b["universe"]).mean()),
            "avg_turnover": float(b["turnover"].iloc[1:].mean()) if len(b) > 1 else float("nan"),
            "years_positive": f"{int((yrs > 0).sum())}/{len(yrs)}"}


def neutralize(df: pd.DataFrame, sig: str, groups: list[str] | None = None, controls: list[str] | None = None,
               date: str = "date") -> pd.Series:
    """Per date: demean `sig` within each group (sector), then take the residual on numeric controls."""
    out = df[sig].astype(float).copy()
    keys = [date] + (groups or [])
    out = out - out.groupby([df[k] for k in keys]).transform("mean")
    if controls:
        for _, idx in df.groupby(date).groups.items():
            x = df.loc[idx, controls].astype(float)
            y = out.loc[idx]
            ok = x.notna().all(axis=1) & y.notna()
            if ok.sum() <= len(controls) + 2:
                out.loc[idx] = np.nan
                continue
            X = np.column_stack([np.ones(ok.sum()), x[ok].to_numpy()])
            beta, *_ = np.linalg.lstsq(X, y[ok].to_numpy(), rcond=None)
            out.loc[idx] = np.nan
            out.loc[y[ok].index] = y[ok].to_numpy() - X @ beta
    return out


def holm(pvals: list[float], alpha: float = 0.05) -> list[bool]:
    order = sorted(range(len(pvals)), key=lambda i: pvals[i])
    keep = [False] * len(pvals)
    m = len(pvals)
    for rank, i in enumerate(order):
        if pvals[i] <= alpha / (m - rank):
            keep[i] = True
        else:
            break
    return keep


def benjamini_hochberg(pvals: list[float], q: float = 0.05) -> list[bool]:
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    cut = -1
    for rank, i in enumerate(order, start=1):
        if pvals[i] <= q * rank / m:
            cut = rank
    return [order.index(i) < cut for i in range(m)]


def probabilistic_sharpe(r: pd.Series, sr_benchmark: float) -> float:
    """P(true per-period Sharpe > sr_benchmark), adjusting for skew and kurtosis."""
    r = pd.Series(r).dropna()
    n = len(r)
    sr = r.mean() / r.std(ddof=1)
    g3 = float(((r - r.mean()) ** 3).mean() / r.std(ddof=0) ** 3)
    g4 = float(((r - r.mean()) ** 4).mean() / r.std(ddof=0) ** 4)
    den = math.sqrt(max(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2, 1e-12))
    return float(norm.cdf((sr - sr_benchmark) * math.sqrt(n - 1) / den))


def deflated_sharpe(r: pd.Series, n_trials: int, var_trial_sr: float) -> float:
    """PSR against the expected maximum Sharpe of `n_trials` unskilled variants
    (variance `var_trial_sr` of the trials' per-period Sharpes)."""
    if n_trials <= 1 or var_trial_sr <= 0:
        return probabilistic_sharpe(r, 0.0)
    sr0 = math.sqrt(var_trial_sr) * ((1 - EULER_GAMMA) * norm.ppf(1 - 1 / n_trials)
                                     + EULER_GAMMA * norm.ppf(1 - 1 / (n_trials * math.e)))
    return probabilistic_sharpe(r, sr0)


def placebo_ic(df: pd.DataFrame, sig: str, ret: str, seeds: int = 5, date: str = "date") -> float:
    """Mean daily IC after shuffling `sig` within each date; should sit near zero."""
    vals = []
    for s in range(seeds):
        rng = np.random.default_rng(s)
        sh = df[[date, sig, ret]].copy()
        sh[sig] = sh.groupby(date)[sig].transform(lambda x: rng.permutation(x.to_numpy()))
        vals.append(daily_rank_ic(sh, sig, ret, date).mean())
    return float(np.mean(vals))
