"""What do Buys that reached their target have in common? Rules: docs/audits/2026-12-31-winners-vs-losers-preregistration.md

    python study.py <cache> <positions.pkl> --pull     writes the published positions (reads the database, changes nothing)
    python study.py <cache> <positions.pkl>            outcomes shuffled inside each day (the default)
    python study.py <cache> <positions.pkl> --real <commit>   refuses unless <commit> holds this exact file

<cache> is built by research/out/news-combinations-20261228/panel.py. Keep positions.pkl out of the repository.
"""
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "..")
sys.path[:0] = [os.path.join(ROOT, "src", "server"), os.path.join(HERE, "..", "news-combinations-20261228")]
from panel import load  # noqa: E402
from signal_eval import calibrated_nw, holm  # noqa: E402

SINCE, UNTIL, HIST_END, H, COST = "2026-10-06", "2026-12-28", "2026-09-30", 5, .5
SCORES = ["unified_score", "confluence_score", "technical_score", "breakout_score", "smart_money_score", "fundamental_score",
          "screener_stock_score", "engine_coverage_count", "win_probability"]
CTRL = ["atr", "atr2", "t_atr", "s_atr"]
OUT = ["target", "stop", "net"]


def pull(path):
    import plan_ledger as L
    from db_compat import connect
    con = connect()
    rows, _, bars, volumes, sessions, listed = L.load(con, SINCE)
    plans, _ = L.eligible_plans(rows, bars, volumes, sessions, listed)
    pos = pd.DataFrame(L.build_positions(plans, bars, sessions)[0])
    pos["atr"] = [L._atr_pct(bars[s], sessions, d) for s, d in zip(pos.symbol, pos.opened)]
    cols = [r[0] for r in con.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'unified_recommendations'").fetchall()]
    keep = [c for c in SCORES if c in cols]
    r = pd.DataFrame(con.execute(f"SELECT symbol, LEFT(CAST(computed_at AS TEXT), 10) AS opened, timeframe, sector, {', '.join(keep)} FROM unified_recommendations "
                                 "WHERE classification IN ('Buy', 'Strong Buy') AND CAST(computed_at AS TEXT) >= ?", (SINCE,)).fetchall(),
                     columns=["symbol", "opened", "timeframe", "sector", *keep]).drop_duplicates(["symbol", "opened", "timeframe"])
    sec = dict(con.execute("SELECT symbol, sector FROM nse_stocks").fetchall())
    con.close()
    pos = pos.merge(r, on=["symbol", "opened", "timeframe"], how="left")
    for c in keep:
        pos[c] = pd.to_numeric(pos[c], errors="coerce")
    pos.attrs["sectors"] = sec
    pd.to_pickle((pos, sec), path)
    print(len(pos), "positions;", "scores kept:", keep)


def replay(p, atr, i, s, t):
    """Bought at the open of session i+1 (arrays over stocks), stop and target as fractions of the entry. A bar touching both is a stop."""
    e = p.O[:, i + 1]
    out, done = {k: np.full(p.S, np.nan) for k in OUT}, np.zeros(p.S, bool)
    ok = np.isfinite(e) & (p.H[:, i + 1] > p.L[:, i + 1]) & np.isfinite(p.C[:, i + 1:i + 1 + H]).all(1) & np.isfinite(s) & np.isfinite(t) & (s > 0) & (t > 0)
    tgt, stp, px = np.zeros(p.S), np.zeros(p.S), np.full(p.S, np.nan)
    lo, hi = e * (1 - s), e * (1 + t)
    for d in range(i + 1, i + 1 + H):
        o = p.O[:, d]
        a = ~done & (p.L[:, d] <= lo)
        px[a], stp[a] = np.minimum(o, lo)[a], 1
        done |= a
        b = ~done & (p.H[:, d] >= hi)
        px[b], tgt[b] = np.maximum(o, hi)[b], 1
        done |= b
    px[~done] = p.C[:, i + H][~done]
    net = (px / e - 1) * 100 - COST
    ok &= np.abs(net) < 60
    for k, v in zip(OUT, (tgt, stp, net)):
        out[k][ok] = v[ok]
    return out


def table(p, atr, i, m, s_mult, t_mult):
    a = atr[:, i]
    r = replay(p, atr, i, np.where(m, a * s_mult, np.nan), np.where(m, a * t_mult, np.nan))
    k = np.where(np.isfinite(r["net"]))[0]
    return pd.DataFrame({"day": i, "s": k, "atr": a[k], **{c: r[c][k] for c in OUT}, **{f: np.asarray(p.F[f][k, i]) for f in p.feats}})


def slopes(d, x, y, controls):
    """Per-date slope of y on the within-day rank of x (lowest 0, highest 1), pooled scale, controls removed from both sides."""
    k = d[x].notna()
    q = d.loc[k]
    g = q.groupby("day")
    X = g[x].rank(pct=True) if x[:4] != "sec:" else q[x].astype(float)
    Z = pd.DataFrame({"x": X, "y": q[y].astype(float), **{c: (g["atr"].rank(pct=True) - .5) ** 2 if c == "atr2" else g[c].rank(pct=True) for c in controls if c == "atr2" or c in q}})
    Z = Z - Z.groupby(q["day"]).transform("mean")
    v = Z.to_numpy(float)
    ex, ey = v[:, 0], v[:, 1]
    if v.shape[1] > 2:
        C = v[:, 2:]
        ex, ey = ex - C @ np.linalg.lstsq(C, ex, rcond=None)[0], ey - C @ np.linalg.lstsq(C, ey, rcond=None)[0]
    days = pd.DataFrame({"day": q["day"].to_numpy(), "n": ex * ey, "v": ex * ex}).groupby("day").mean()
    return days["n"] / days["v"].mean() if days["v"].mean() > 1e-9 else days["n"] * np.nan


def stat(s, overlap):
    s = s.dropna()
    r = calibrated_nw(s, overlap)
    n = len(s) // 2
    return {"b": r["mean"], "t": r["t_nw"], "p": r["p_cal"], "h1": s.iloc[:n].mean(), "h2": s.iloc[n:].mean(), "n": len(s)}


def compare(d, fields, overlap):
    rows = {}
    for f in fields:
        drop = {"volatility": ("atr", "atr2")}.get(f, ())
        ctl = [c for c in CTRL if c not in drop and c != f and not (f == "atr" and c == "atr2")]
        rows[f] = {**{f"raw_{y}": stat(slopes(d, f, y, []), overlap) for y in OUT}, **{y: stat(slopes(d, f, y, ctl), overlap) for y in OUT}}
    return rows


def show(title, rows, order=None):
    print(f"\n{title}\n  {'fact (lowest to highest of the day)':<36}{'RAW target':>11}{'stop':>7}{'net%':>7}  |{'CONTROLLED target':>18}{'t':>6}{'stop':>7}{'t':>6}{'net%':>7}{'t':>6}{'p':>8}  halves(net)")
    for f in order or rows:
        r = rows[f]
        print(f"  {f:<36}{r['raw_target']['b'] * 100:+11.1f}{r['raw_stop']['b'] * 100:+7.1f}{r['raw_net']['b']:+7.2f}  |{r['target']['b'] * 100:+18.1f}{r['target']['t']:+6.1f}"
              f"{r['stop']['b'] * 100:+7.1f}{r['stop']['t']:+6.1f}{r['net']['b']:+7.2f}{r['net']['t']:+6.1f}{r['net']['p']:8.4f}  {r['net']['h1']:+.2f}/{r['net']['h2']:+.2f}")


def shuffle(d, seed):
    rng = np.random.default_rng(seed)
    ix = d.groupby("day").indices
    v = d[OUT].to_numpy(float).copy()
    for k in ix.values():
        v[k] = v[rng.permutation(k)]
    return d.assign(**dict(zip(OUT, v.T)))


def halves(d, f, sign):
    """Share of winners and of the rest that sit in the better half of their day on this fact."""
    q = d[d[f].notna()]
    top = (q.groupby("day")[f].rank(pct=True) > .5) == (sign > 0)
    w = q["target"] > 0
    return top[w].mean() * 100, top[~w].mean() * 100


def main():
    cache, path = sys.argv[1:3]
    if "--pull" in sys.argv:
        return pull(path)
    real = "--real" in sys.argv
    if real:
        c = sys.argv[sys.argv.index("--real") + 1]
        held = subprocess.run(["git", "show", f"{c}:research/out/winners-vs-losers-20261231/study.py"], capture_output=True, cwd=ROOT).stdout
        if held.replace(b"\r\n", b"\n") != open(__file__, "rb").read().replace(b"\r\n", b"\n"):
            sys.exit("that commit does not hold this exact file")
    print("REAL OUTCOMES" if real else "SHUFFLED OUTCOMES (placebo): nothing below should stand out")
    p = load(cache)
    pc = np.full_like(p.C, np.nan)
    pc[:, 1:] = p.C[:, :-1]
    tr = np.maximum(p.H - p.L, np.maximum(np.abs(p.H - pc), np.abs(p.L - pc))) / pc
    atr = pd.DataFrame(tr.T).rolling(14, min_periods=12).mean().values.T
    pos, sectors = pd.read_pickle(path)
    pos = pos[(pos.opened >= SINCE) & (pos.opened < UNTIL) & (pos.state == "CLOSED") & pos.window_over]
    print("\nclosed positions, whole window passed:\n", pos.groupby("timeframe").reason.value_counts().unstack(fill_value=0).to_string())
    b = pos[pos.timeframe == "SWING"].copy()
    days = np.array(p.days)
    b["i"] = np.searchsorted(days, b.opened) - 1                      # the session before the entry day
    b["s"] = b.symbol.map(p.SI)
    print(f"SWING {len(b)}; not in the panel {b.s.isna().sum()}; no ATR {b.atr.isna().sum()}")
    b = b[b.s.notna() & b.atr.notna()].astype({"s": int})
    b["day"] = b["i"]
    b["s_atr"], b["t_atr"] = (1 - b.stop / b.entry) / b.atr, (b.target / b.entry - 1) / b.atr
    s_mult, t_mult = b.s_atr.median(), b.t_atr.median()
    print(f"median stop {s_mult:.2f} ATR ({(1 - b.stop / b.entry).median() * 100:.1f}%), target {t_mult:.2f} ATR ({(b.target / b.entry - 1).median() * 100:.1f}%)")
    print(f"distance quartiles in ATR: target {b.t_atr.quantile([.25, .5, .75]).round(2).tolist()} stop {b.s_atr.quantile([.25, .5, .75]).round(2).tolist()}")
    same = tot = 0
    for i, g in b.groupby("i"):
        if i + H > p.D - 2:
            continue
        s, t = np.full(p.S, np.nan), np.full(p.S, np.nan)
        s[g.s], t[g.s] = 1 - g.stop / g.entry, g.target / g.entry - 1
        r = replay(p, atr, i, s, t)
        mine = np.where(r["target"][g.s] == 1, "TARGET", np.where(r["stop"][g.s] == 1, "STOP", "TIME"))
        ok = np.isfinite(r["net"][g.s])
        same, tot = same + (mine[ok] == g.reason.values[ok]).sum(), tot + ok.sum()
    print(f"replay gives the ledger's outcome on {same} of {tot} positions ({same / tot * 100:.1f}%)")
    b["target"], b["stop"], b["net"] = (b.reason == "TARGET").astype(float), (b.reason == "STOP").astype(float), b.net_pct
    for f in p.feats:
        b[f] = np.asarray(p.F[f])[b.s, b.i]
    bought = set(zip(b.i, b.s))
    own = [table(p, atr, i, p.liq[:, i], s_mult, t_mult) for i in sorted(b.i.unique()) if i + H <= p.D - 2]
    own = pd.concat(own)
    un = own[[k not in bought for k in zip(own.day, own.s)]].reset_index(drop=True)
    end = np.searchsorted(days, HIST_END, "right") - H - 1
    hist = pd.concat([table(p, atr, i, p.liq[:, i], s_mult, t_mult) for i in range(250, end, H)], ignore_index=True)
    b = b.reset_index(drop=True)
    sec_un, sec_h = (pd.Series(np.array(p.syms)[x.s]).map(sectors) for x in (un, hist))
    names = [s for s, n in b.sector.value_counts().items() if n >= 60 and s not in ("", "Unknown", "OTHER", "NA")]
    for s in names:
        b["sec:" + s], un["sec:" + s], hist["sec:" + s] = (x == s for x in (b.sector, sec_un, sec_h))
    if not real:
        b, un, hist = shuffle(b, 1), shuffle(un, 2), shuffle(hist, 3)
    for n, d in (("our Buys", b), ("not picked, same days", un), ("all liquid, 2022 to Sep 2026", hist)):
        m = d.groupby("day")[OUT].mean().mean()
        print(f"{n:<32}{len(d):7d} trades {d.day.nunique():4d} days: target {m.target * 100:.1f}%  stop {m.stop * 100:.1f}%  net {m.net:+.2f}%")
    sec = ["sec:" + s for s in names]
    shared = ["atr", *p.feats, *sec]
    extra = ["t_atr", "s_atr", *[c for c in SCORES if c in b and b[c].notna().sum() > 300]]
    with ProcessPoolExecutor(3) as ex:
        B, U, A = ex.map(compare, (b, un, hist), (shared + extra, shared, shared), (H, H, 1))
    order = sorted(shared, key=lambda f: A[f]["net"]["p"])
    keep = dict(zip(shared, holm([A[f]["net"]["p"] if A[f]["net"]["p"] == A[f]["net"]["p"] else 1. for f in shared])))
    show("OUR BUYS (LOW-DATA)", B, order + extra)
    pv = [B[f][y]["p"] for f in B for y in OUT]
    pv = [x if x == x else 1. for x in pv]
    print(f"  tried {len(B)} facts x 3 outcomes; p < 0.05: {sum(x < .05 for x in pv)} (chance alone gives about {len(pv) * .05:.0f}); pass Holm: {sum(holm(pv))}")
    ci = np.nanmedian([1.96 * abs(B[f]['target']['b'] / B[f]['target']['t']) * 100 for f in shared])
    print(f"  typical 95% error of a target-rate difference: +/-{ci:.1f} points")
    show("NOT PICKED, SAME DAYS", U, order)
    show("ALL LIQUID STOCKS, every fifth session, to 30 Sep 2026", A, order)

    print(f"\nVERDICTS ({len(shared)} facts; Holm on net return)")
    fifth = lambda d, f, sg: d[(d.groupby("day")[f].rank(pct=True) * sg) > (.8 if sg > 0 else -.2)] if f[:4] != "sec:" else d[d[f] == (sg > 0)]  # noqa: E731
    for f in order:
        a, o = A[f], B[f]
        sg = np.sign(a["net"]["b"])
        if not keep[f] or not np.isfinite(sg) or sg == 0:
            continue
        r1 = a["target"]["b"] * sg > 0 and a["stop"]["b"] * sg <= 0 and a["net"]["h1"] * sg > 0 and a["net"]["h2"] * sg > 0
        r2 = o["target"]["b"] * sg > 0 and o["stop"]["b"] * sg <= 0 and o["net"]["b"] * sg > 0
        top = fifth(hist, f, sg).groupby("day")[OUT].mean()
        n = len(top) // 2
        n1, n2 = top.net.iloc[:n].mean(), top.net.iloc[n:].mean()
        w, l_ = halves(b, f, sg) if f[:4] != "sec:" else (np.nan, np.nan)
        uw, ul = halves(un, f, sg) if f[:4] != "sec:" else (np.nan, np.nan)
        kind = "COMMON PATTERN" if r1 and r2 else "holds in history, not in our Buys" if r1 else "moves more / mixed"
        print(f"  {f:<24}{'high' if sg > 0 else 'low':<5}{kind:<34} best fifth: target {top.target.mean() * 100:.1f}% stop {top.stop.mean() * 100:.1f}% net {n1:+.2f}/{n2:+.2f}"
              f"{'  WORTH A FORWARD TEST' if r1 and r2 and min(n1, n2) > 0 else ''} | in the better half: winners {w:.0f}% rest {l_:.0f}%; not picked {uw:.0f}% / {ul:.0f}%")

    print("\nMARKET")
    mk = np.nan_to_num(p.mkt.ravel())
    near = np.array([np.nanmean(np.asarray(p.F["dist_high_250d"][:, i])[p.liq[:, i]] > -.05) if i >= 250 else np.nan for i in range(p.D)])
    rng = np.array([np.nanmean(atr[:, i][p.liq[:, i]]) if i >= 20 else np.nan for i in range(p.D)])
    for n, d, ov in (("our Buys", b, H), ("history", hist, 1)):
        g = d.groupby("day")[OUT].mean()
        size = d.groupby("day").size()
        chance = (g.target * (1 - g.target) / size).mean()
        fw = pd.Series({i: mk[i + 1:i + 1 + H].sum() * 100 for i in g.index})
        print(f"  {n}: target rate by day has spread {g.target.std() * 100:.1f} points, luck alone {chance ** .5 * 100:.1f}; rank correlation with the market's next 5 sessions {g.target.corr(fw, method='spearman'):+.2f}")
        q = pd.qcut(fw, 3, labels=["market fell most", "middle", "market rose most"])
        print("   ", g.assign(net=g.net).groupby(q, observed=True).agg({"target": lambda x: f"{x.mean() * 100:.1f}%", "stop": lambda x: f"{x.mean() * 100:.1f}%", "net": lambda x: f"{x.mean():+.2f}%"}).to_string().replace("\n", "\n    "))
        for nm, v in (("market last 5 sessions", [mk[i - 4:i + 1].sum() for i in g.index]), ("market last 20 sessions", [mk[i - 19:i + 1].sum() for i in g.index]),
                      ("share near 250-session high", near[g.index]), ("average daily range", rng[g.index])):
            v = pd.Series(v, index=g.index)
            z = (v - v.mean()) / v.std()
            r = stat(z * (g.net - g.net.mean()), ov)
            print(f"    known before: {nm:<30} rank corr with target rate {g.target.corr(v, method='spearman'):+.2f}, with net {g.net.corr(v, method='spearman'):+.2f}; net p {r['p']:.3f} halves {r['h1']:+.2f}/{r['h2']:+.2f}")
    print("\nAFTER ENTRY (not knowable when buying): sessions taken by winners")
    k = pd.Series(np.searchsorted(days, b.closed.astype(str)) - b.i, index=b.index)
    print("  winners by session reached:", k[b.reason == "TARGET"].value_counts().sort_index().to_dict())


if __name__ == "__main__":
    main()
