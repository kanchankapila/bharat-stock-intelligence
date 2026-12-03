"""AF-20261203-09. Protocol: docs/audits/2026-12-03-participant-positions-preregistration.md. Read-only."""
import random, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src" / "server"))
from db_compat import connect
from signal_eval import calibrated_nw, holm

RT, CARRY = 0.001437, 0.0002
c = connect(); c.execute("SET default_transaction_read_only = on")
q = lambda s, p=(): pd.DataFrame([dict(r) for r in c.execute(s, p).fetchall()])

px = q("SELECT date, open, close FROM stock_ohlcv WHERE symbol='NIFTY50' AND date >= '2021-12-01' "
       "AND COALESCE(is_suspect,0)=0 ORDER BY date")
px["date"] = pd.to_datetime(px.date)
px = px.set_index("date").astype(float)
fwd = {h: px.open.shift(-(1 + h)) / px.open.shift(-1) - 1 for h in (1, 5)}

# harness gate: independent SQL
for d in random.Random(0).sample(list(px.index[:-8]), 30):
    for h in (1, 5):
        r = q("SELECT open FROM stock_ohlcv WHERE symbol='NIFTY50' AND date > ? AND COALESCE(is_suspect,0)=0 "
              "ORDER BY date LIMIT 6", (d.strftime("%Y-%m-%d"),))
        want = float(r.open.iloc[h]) / float(r.open.iloc[0]) - 1
        assert abs(want - fwd[h][d]) < 1e-9, (d, h, want, fwd[h][d])
print("harness gate: 60/60 returns match independent SQL")

pos = q("SELECT trade_date, client_type, fut_idx_long l, fut_idx_short s FROM nse_participant_positions "
        "WHERE kind='oi' AND client_type IN ('FII','CLIENT')")
pos["date"] = pd.to_datetime(pos.trade_date)
pos["r"] = (pos.l.astype(float) - pos.s.astype(float)) / (pos.l.astype(float) + pos.s.astype(float))
r = pos.pivot(index="date", columns="client_type", values="r").reindex(px.index)
exp = set(pd.to_datetime(q("SELECT trade_date FROM stock_futures_eod_history WHERE symbol='RELIANCE' "
                           "AND expiry_rank=1 AND is_expiry_day::text IN ('1','t','true')").trade_date))
is_exp = pd.Series(px.index.isin(exp), index=px.index)
excluded = is_exp | is_exp.shift(1, fill_value=False)
roll = r.FII.rolling(250, min_periods=120)
signals = {"F1": (r.FII.diff(), +1), "F2": ((r.FII - roll.mean()) / roll.std(), +1), "C1": (r.CLIENT.diff(), -1)}
ret1 = px.close.pct_change(); ret5 = px.close.pct_change(5)
first = r.FII.first_valid_index()
print(f"sessions {px.index.min().date()}..{px.index.max().date()}, participant from {first.date()}, "
      f"expiry exclusions {int(excluded[first:].sum())}, files missing {int(r.FII[first:].isna().sum())}")

def residual(s):
    d = pd.DataFrame({"s": s, "a": ret1, "b": ret5}).dropna()
    X = np.column_stack([np.ones(len(d)), d.a, d.b])
    beta = np.linalg.lstsq(X, d.s.to_numpy(), rcond=None)[0]
    return pd.Series(d.s.to_numpy() - X @ beta, index=d.index)

def cov_test(s, h):
    d = pd.DataFrame({"s": s, "y": fwd[h]}).dropna()
    zs = ((d.s - d.s.mean()) / d.s.std()).to_numpy(); zy = ((d.y - d.y.mean()) / d.y.std()).to_numpy()
    x = pd.Series(zs * zy, index=d.index)
    cn = calibrated_nw(x, h)
    obs = float(x.mean()); n = len(zs)
    null = np.array([np.mean(np.roll(zs, k) * zy) for k in range(60, n - 59)])
    p_shift = float((1 + np.sum(np.abs(null) >= abs(obs))) / (len(null) + 1))
    half = n // 2
    years = x.groupby(x.index.year).mean()
    return {"n": n, "corr": obs, "t_nw": cn["t_nw"], "p_nw": cn["p_cal"], "p_shift": p_shift,
            "p": max(cn["p_cal"], p_shift), "h1": float(x.iloc[:half].mean()), "h2": float(x.iloc[half:].mean()),
            "years": years}

def book(s, sign, h, rt):
    daily = (np.sign(s) * sign).where(~excluded.reindex(s.index).fillna(False))
    daily = daily.reindex(px.index)
    start, end = s.first_valid_index(), s.last_valid_index()
    daily = daily[start:end].ffill()
    p = daily.rolling(h, min_periods=1).mean()
    y = fwd[1].reindex(p.index)                       # one-session open-to-open, from D+1
    d = pd.DataFrame({"p": p, "y": y}).dropna()
    cost = d.p.diff().abs().fillna(d.p.abs()) * rt / 2
    alpha = (d.p - d.p.mean()) * (d.y - CARRY) - cost
    net = d.p * (d.y - CARRY) - cost
    lf = d.p.clip(lower=0) * (d.y - CARRY) - d.p.clip(lower=0).diff().abs().fillna(0) * rt / 2
    a = calibrated_nw(alpha, h)
    return {"alpha_bps": alpha.mean() * 1e4, "alpha_t": a["t_nw"], "alpha_p": a["p_cal"], "net_bps": net.mean() * 1e4,
            "gross_alpha_bps": ((d.p - d.p.mean()) * (d.y - CARRY)).mean() * 1e4, "turn": d.p.diff().abs().mean(),
            "longflat_bps": lf.mean() * 1e4, "buyhold_bps": (d.y - CARRY).mean() * 1e4, "avg_pos": d.p.mean()}

rows = []
for name, (raw, sign) in signals.items():
    clean = raw.where(~excluded)
    res = residual(clean)
    print(f"\n{name}: leak check corr(signal, same-day return) {clean.corr(ret1):+.3f}; after controls {res.corr(ret1):+.3f}")
    for h in (1, 5):
        t = cov_test(res, h); tr = cov_test(clean, h)
        b = book(res, sign, h, RT); b20 = book(res, sign, h, 0.0020); b0 = book(res, sign, h, 0.0)
        rows.append((name, sign, h, t, tr, b, b20, b0))
keep = holm([t[3]["p"] for t in rows])
for (name, sign, h, t, tr, b, b20, b0), ok in zip(rows, keep):
    yrs = t["years"]; agree = int((np.sign(yrs) == sign).sum())
    passed = (ok and np.sign(t["corr"]) == sign and np.sign(t["h1"]) == sign and np.sign(t["h2"]) == sign
              and agree >= 4 and b["alpha_bps"] > 0 and b["alpha_p"] < 0.05)
    print(f"\n{name} h{h} n={t['n']} corr {t['corr']:+.4f} (raw {tr['corr']:+.4f}, raw p {tr['p']:.3f}) "
          f"t_nw {t['t_nw']:+.2f} p_nw {t['p_nw']:.3f} p_shift {t['p_shift']:.3f} Holm {'yes' if ok else 'no'}")
    print(f"   halves {t['h1']:+.4f} / {t['h2']:+.4f}; years with expected sign {agree}/{len(yrs)}: "
          + " ".join(f"{y}:{v:+.3f}" for y, v in yrs.items()))
    print(f"   book alpha {b['alpha_bps']:+.2f} bps/day (t {b['alpha_t']:+.2f}, p {b['alpha_p']:.3f}); gross {b['gross_alpha_bps']:+.2f}; "
          f"at 0.20% {b20['alpha_bps']:+.2f}; no cost {b0['alpha_bps']:+.2f}; turnover {b['turn']:.2f}/day")
    print(f"   raw net {b['net_bps']:+.2f}; long-or-flat {b['longflat_bps']:+.2f} vs buy-and-hold {b['buyhold_bps']:+.2f}; "
          f"avg position {b['avg_pos']:+.2f}")
    print(f"   VERDICT: {'PASS' if passed else ('ranks, does not pay' if ok else 'no evidence at this size')}")
