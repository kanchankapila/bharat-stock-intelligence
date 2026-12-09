"""Point-in-time price-structure features and daily swing setups for one symbol's daily OHLCV.

Ported from market-lab (https://github.com/heysanjeevv/market-lab, `lab/swing.py`, `sm/structure.py`,
`sm/smc.py`), Copyright (c) 2026 Market Lab contributors, MIT License -- the permission notice applies to
the ported portions:

    Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
    associated documentation files (the "Software"), to deal in the Software without restriction, including
    without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the
    following conditions: The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF
    ANY KIND.

Changes from the source: every value at bar t uses bars <= t only (market-lab's FVG / order-block "touched"
and "filled" flags look at later bars, which is fine for a chart and lookahead for a feature); a fractal
pivot must be strictly beyond the n bars before it, so flat runs do not mint pivots; warm-up stays NaN.

These are hypotheses, not signals: nothing here has a measured edge (AF-20261207-08 tests them). Nothing
writes to a table or feeds the ranker.
"""
import numpy as np
import pandas as pd

MIN_HISTORY = 260          # bars before a setup may fire: the 200-day trend filter plus warm-up


def _shift(x, k=1, fill=np.nan):
    x = np.asarray(x, float)
    out = np.full_like(x, fill)
    if k < len(x):
        out[k:] = x[:len(x) - k]
    return out


def _rma(x, n):
    return pd.Series(x).ewm(alpha=1 / n, adjust=False, min_periods=n).mean().values


def _ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False, min_periods=n).mean().values


def _true(cond):
    return np.nan_to_num(np.asarray(cond, float)) > 0


def _supertrend(h, l, c, atr, mult=3.0):
    n = len(c)
    direction, line = np.full(n, np.nan), np.full(n, np.nan)
    up_band = dn_band = np.nan
    d = 1
    for i in range(n):
        if not np.isfinite(atr[i]):
            continue
        mid = (h[i] + l[i]) / 2
        bu, bd = mid + mult * atr[i], mid - mult * atr[i]
        prev_c = c[i - 1] if i else c[i]
        up_band = bu if not np.isfinite(up_band) or bu < up_band or prev_c > up_band else up_band
        dn_band = bd if not np.isfinite(dn_band) or bd > dn_band or prev_c < dn_band else dn_band
        if d > 0 and c[i] < dn_band:
            d = -1
        elif d < 0 and c[i] > up_band:
            d = 1
        direction[i], line[i] = d, dn_band if d > 0 else up_band
    return direction, line


def indicators(df, nifty_close=None):
    """Daily indicator arrays aligned to df's rows. `nifty_close` is optional (for relative strength)."""
    o, h, l, c, v = (df[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
    s, hs, ls = pd.Series(c), pd.Series(h), pd.Series(l)
    f = {"o": o, "h": h, "l": l, "c": c, "v": v, "n": len(c)}
    tr = np.maximum(h - l, np.maximum(np.abs(h - _shift(c, 1, c[0])), np.abs(l - _shift(c, 1, c[0]))))
    f["atr"] = _rma(tr, 14)
    for k in (5, 20, 50, 200):
        f[f"sma{k}"] = s.rolling(k).mean().values
    for k in (10, 20):
        f[f"ema{k}"] = _ema(c, k)
    dlt = np.diff(c, prepend=c[0])
    gain, loss = _rma(np.maximum(dlt, 0), 2), _rma(np.maximum(-dlt, 0), 2)
    f["rsi2"] = 100 - 100 / (1 + gain / np.maximum(loss, 1e-12))
    sd = s.rolling(20).std().values
    f["bbu"], f["bbl"] = f["sma20"] + 2 * sd, f["sma20"] - 2 * sd
    f["bbw"] = 4 * sd / f["sma20"]
    f["bbw_min"] = pd.Series(f["bbw"]).rolling(120).min().values
    for k in (10, 20, 55, 252):
        f[f"hh{k}"] = _shift(hs.rolling(k).max().values)
    f["ll10"] = ls.rolling(10).min().values
    f["vavg"] = _shift(pd.Series(v).rolling(50).mean().values)
    m = _ema(c, 12) - _ema(c, 26)
    f["macd"], f["macds"] = m, pd.Series(m).ewm(span=9, adjust=False, min_periods=9).mean().values
    f["st"], f["stl"] = _supertrend(h, l, c, _rma(tr, 10))
    up, dn = h - _shift(h, 1, h[0]), _shift(l, 1, l[0]) - l
    pdm, mdm = np.where((up > dn) & (up > 0), up, 0.0), np.where((dn > up) & (dn > 0), dn, 0.0)
    a = np.maximum(np.nan_to_num(f["atr"], nan=0.0), 1e-12)
    pdi, mdi = 100 * _rma(pdm, 14) / a, 100 * _rma(mdm, 14) / a
    f["adx"] = _rma(np.nan_to_num(100 * np.abs(pdi - mdi) / np.maximum(pdi + mdi, 1e-12)), 14)
    f["pdi"], f["mdi"] = pdi, mdi
    rng = h - l
    f["nr7"] = rng <= pd.Series(rng).rolling(7).min().values
    f["inside"] = (h < _shift(h)) & (l > _shift(l))
    f["roc63"] = s.pct_change(63, fill_method=None).values * 100
    f["gap"] = (o / _shift(c) - 1) * 100
    body = np.abs(c - o)
    f["bull_engulf"] = (c > o) & (_shift(c) < _shift(o)) & (c >= _shift(o)) & (o <= _shift(c))
    f["hammer"] = ((np.minimum(o, c) - l) >= 2 * body) & ((h - np.maximum(o, c)) <= 0.3 * np.maximum(rng, 1e-9))
    f["uptrend"] = _true(c > f["sma200"]) & _true(f["sma50"] > f["sma200"]) & _true(f["ema20"] > f["sma50"])
    if nifty_close is not None:
        nx = pd.Series(nifty_close).reindex(df.index).to_numpy(float)
        f["rs63"] = f["roc63"] - pd.Series(nx).pct_change(63, fill_method=None).values * 100
    else:
        f["rs63"] = np.full(len(c), np.nan)
    return f


# ----------------------------------------------------------------------------- swing setups: (signal, stop)
# A signal at day t's close is acted on at day t+1's open; the stop is set before entry.
def _breakout20(f):
    return _true(f["c"] > f["hh20"]) & f["uptrend"], f["c"] - 2 * f["atr"]


def _breakout55(f):
    return _true(f["c"] > f["hh55"]) & f["uptrend"], f["c"] - 2.5 * f["atr"]


def _high52(f):
    return _true(f["c"] > f["hh252"]) & _true(f["v"] > 1.5 * f["vavg"]), f["c"] - 2.5 * f["atr"]


def _pullback20(f):
    touch = _true(f["l"] <= f["ema20"]) & _true(f["c"] > f["ema20"]) & _true(f["c"] > f["o"])
    return touch & f["uptrend"], np.fmin(f["l"], _shift(f["l"])) - 0.5 * f["atr"]


def _pullback50(f):
    touch = _true(f["l"] <= f["sma50"] * 1.01) & _true(f["c"] > f["sma50"]) & _true(f["c"] > f["o"])
    return touch & _true(f["c"] > f["sma200"]) & _true(f["sma50"] > f["sma200"]), f["l"] - 0.5 * f["atr"]


def _rsi2(f):
    return _true(f["rsi2"] < 10) & _true(f["c"] > f["sma200"]), f["c"] - 2.5 * f["atr"]


def _three_down(f):
    c = f["c"]
    d3 = _true(c < _shift(c)) & _true(_shift(c) < _shift(c, 2)) & _true(_shift(c, 2) < _shift(c, 3))
    return d3 & f["uptrend"], c - 2.5 * f["atr"]


def _bb_low(f):
    return _true(f["c"] < f["bbl"]) & _true(f["c"] > f["sma200"]), f["c"] - 2.5 * f["atr"]


def _squeeze(f):
    tight = _true(_shift(f["bbw"]) <= _shift(f["bbw_min"]) * 1.1)
    return tight & _true(f["c"] > f["bbu"]) & _true(f["c"] > f["sma200"]), f["sma20"] - 0.5 * f["atr"]


def _nr7(f):
    was = _shift(f["nr7"].astype(float), 1, 0) > 0
    return was & _true(f["c"] > _shift(f["h"])) & f["uptrend"], _shift(f["l"]) - 0.3 * f["atr"]


def _inside(f):
    was = _shift(f["inside"].astype(float), 1, 0) > 0
    return was & _true(f["c"] > _shift(f["h"], 2)) & f["uptrend"], _shift(f["l"]) - 0.3 * f["atr"]


def _flag(f):
    pole = (_shift(f["c"], 5) / _shift(f["c"], 15) - 1) * 100
    fh = _shift(pd.Series(f["h"]).rolling(5).max().values)
    fl = _shift(pd.Series(f["l"]).rolling(5).min().values)
    ok = _true(pole > 12) & _true((fh - fl) < 2.0 * f["atr"]) & _true(f["c"] > fh)
    return ok & _true(f["c"] > f["sma50"]), fl - 0.3 * f["atr"]


def _ema_cross(f):
    x = _true(f["ema20"] > f["sma50"]) & _true(_shift(f["ema20"]) <= _shift(f["sma50"]))
    return x & _true(f["c"] > f["sma200"]), f["c"] - 2.5 * f["atr"]


def _golden(f):
    return _true(f["sma50"] > f["sma200"]) & _true(_shift(f["sma50"]) <= _shift(f["sma200"])), f["c"] - 3 * f["atr"]


def _macd(f):
    x = _true(f["macd"] > f["macds"]) & _true(_shift(f["macd"]) <= _shift(f["macds"])) & _true(f["macd"] > 0)
    return x & f["uptrend"], f["c"] - 2.5 * f["atr"]


def _supertrend_flip(f):
    return _true(f["st"] > 0) & _true(_shift(f["st"]) < 0) & _true(f["c"] > f["sma200"]), f["stl"]


def _adx(f):
    strong = _true(f["adx"] > 25) & _true(f["pdi"] > f["mdi"])
    dip = _true(f["c"] > f["ema10"]) & _true(_shift(f["c"]) <= _shift(f["ema10"]))
    return strong & dip & f["uptrend"], f["ll10"] - 0.3 * f["atr"]


def _engulf(f):
    return f["bull_engulf"] & _true(f["l"] <= f["ema20"] * 1.01) & f["uptrend"], \
        np.fmin(f["l"], _shift(f["l"])) - 0.3 * f["atr"]


def _hammer(f):
    near = _true(f["l"] <= f["sma50"] * 1.01) | _true(f["l"] <= f["ema20"])
    return f["hammer"] & near & f["uptrend"], f["l"] - 0.3 * f["atr"]


def _pocket(f):
    v, c = f["v"], f["c"]
    mx = _shift(pd.Series(np.where(c < _shift(c), v, 0)).rolling(10).max().values)
    return _true(c > _shift(c)) & _true(v > mx) & _true(c > f["ema10"]) & f["uptrend"] & \
        _true(f["l"] <= f["sma50"] * 1.05), c - 2 * f["atr"]


def _gap_go(f):
    return _true(f["gap"] > 3) & _true(f["v"] > 2.5 * f["vavg"]) & _true(f["c"] > f["o"]) & \
        _true(f["c"] > f["sma50"]), f["l"] - 0.3 * f["atr"]


def _vcp(f):
    hs, ls = pd.Series(f["h"]), pd.Series(f["l"])
    r10 = _shift(hs.rolling(10).max().values) - _shift(ls.rolling(10).min().values)
    # market-lab's threshold, kept as written: 1.8 ATR x 2 = a 3.6 ATR 10-day range
    return _true(r10 < 1.8 * f["atr"] * 2) & _true(f["c"] >= 0.92 * f["hh252"]) & _true(f["c"] > f["hh10"]) & \
        f["uptrend"] & _true(f["v"] > 1.3 * f["vavg"]), _shift(ls.rolling(10).min().values) - 0.3 * f["atr"]


def _rs_leader(f):
    dip = _true(f["c"] > f["ema10"]) & _true(_shift(f["c"]) <= _shift(f["ema10"]))
    return dip & _true(f["rs63"] > 15) & f["uptrend"], f["ll10"] - 0.3 * f["atr"]


# name -> (function, kind); kind "mr" = mean reversion, the rest are trend setups
SETUP_FUNCS = {
    "20-day breakout": (_breakout20, "trend"), "55-day breakout": (_breakout55, "trend"),
    "52-week high + volume": (_high52, "trend"), "Pullback to 20 EMA": (_pullback20, "trend"),
    "Pullback to 50 SMA": (_pullback50, "trend"), "RSI(2) dip": (_rsi2, "mr"),
    "3 down days in uptrend": (_three_down, "mr"), "Close under lower Bollinger": (_bb_low, "mr"),
    "Volatility squeeze break": (_squeeze, "trend"), "NR7 breakout": (_nr7, "trend"),
    "Inside-day breakout": (_inside, "trend"), "Bull flag": (_flag, "trend"),
    "EMA20/SMA50 cross": (_ema_cross, "trend"), "Golden cross": (_golden, "trend"),
    "MACD cross > 0": (_macd, "trend"), "Supertrend flip": (_supertrend_flip, "trend"),
    "ADX trend dip-buy": (_adx, "trend"), "Bullish engulfing @EMA": (_engulf, "trend"),
    "Hammer @MA": (_hammer, "trend"), "Pocket pivot": (_pocket, "trend"),
    "Gap & go": (_gap_go, "trend"), "VCP tightening break": (_vcp, "trend"),
    "RS leader dip-buy": (_rs_leader, "trend"),
}
SETUPS = tuple(SETUP_FUNCS)


def swing_setups(df, nifty_close=None):
    """{setup name: (signal bool array, stop array)} for one symbol's daily bars (long side only)."""
    f = indicators(df, nifty_close)
    out = {}
    for name, (fn, _) in SETUP_FUNCS.items():
        sig, stop = fn(f)
        sig = np.asarray(sig, bool).copy()
        stop = np.asarray(stop, float)
        sig[:MIN_HISTORY] = False
        sig &= np.isfinite(stop) & (stop < f["c"])
        out[name] = (sig, stop)
    return out


# ----------------------------------------------------------------------------- market structure (SMC)
STRUCTURE_COLUMNS = ["struct_trend", "bos_up", "bos_down", "choch_up", "choch_down", "sweep_low", "sweep_high",
                     "fvg_bull_open", "fvg_bear_open", "fvg_bull_retest", "fvg_bear_retest",
                     "ob_bull_retest", "ob_bear_retest"]


def _structure_walk(df, swing_n, zone_max_age):
    h, l, c, o = (df[k].to_numpy(float) for k in ("high", "low", "close", "open"))
    n, k = len(c), swing_n
    pivots_by_confirm = {}
    for i in range(k, n - k):
        if h[i] == h[i - k:i + k + 1].max() and h[i] > h[i - k:i].max():
            pivots_by_confirm.setdefault(i + k, []).append(("H", i, h[i]))
        if l[i] == l[i - k:i + k + 1].min() and l[i] < l[i - k:i].min():
            pivots_by_confirm.setdefault(i + k, []).append(("L", i, l[i]))

    out = {col: np.zeros(n, bool) for col in STRUCTURE_COLUMNS}
    out["struct_trend"] = np.zeros(n, np.int64)
    out["fvg_bull_open"] = np.zeros(n, np.int64)
    out["fvg_bear_open"] = np.zeros(n, np.int64)
    sw_hi = sw_lo = None
    used_hi = used_lo = None
    trend = 0
    fvg_bull, fvg_bear, ob_bull, ob_bear = [], [], [], []
    events, pivots = [], []
    for t in range(n):
        for kind, i, p in pivots_by_confirm.get(t, ()):
            pivots.append((i, kind, p))
            if kind == "H":
                sw_hi = (i, p)
            else:
                sw_lo = (i, p)
        if sw_lo is not None and l[t] < sw_lo[1] and c[t] > sw_lo[1]:
            out["sweep_low"][t] = True
            events.append((t, "Sweep", 1, sw_lo[1]))
        if sw_hi is not None and h[t] > sw_hi[1] and c[t] < sw_hi[1]:
            out["sweep_high"][t] = True
            events.append((t, "Sweep", -1, sw_hi[1]))

        brk = 0
        if sw_hi is not None and c[t] > sw_hi[1] and used_hi != sw_hi[0]:
            out["choch_up" if trend < 0 else "bos_up"][t] = True
            events.append((t, "CHoCH" if trend < 0 else "BOS", 1, sw_hi[1]))
            trend, used_hi, brk = 1, sw_hi[0], 1
        elif sw_lo is not None and c[t] < sw_lo[1] and used_lo != sw_lo[0]:
            out["choch_down" if trend > 0 else "bos_down"][t] = True
            events.append((t, "CHoCH" if trend > 0 else "BOS", -1, sw_lo[1]))
            trend, used_lo, brk = -1, sw_lo[0], -1
        out["struct_trend"][t] = trend

        # order blocks: retest checks run on zones born before this bar
        for zones, side, col in ((ob_bull, 1, "ob_bull_retest"), (ob_bear, -1, "ob_bear_retest")):
            keep = []
            for z in zones:
                lo, hi, born = z
                if t - born > zone_max_age or (c[t] < lo if side > 0 else c[t] > hi):
                    continue
                if (l[t] <= hi and c[t] > hi) if side > 0 else (h[t] >= lo and c[t] < lo):
                    out[col][t] = True
                    continue                                   # used once
                keep.append(z)
            zones[:] = keep
        if brk:
            for m in range(t - 1, max(t - 15, -1), -1):
                if (c[m] < o[m]) if brk > 0 else (c[m] > o[m]):
                    (ob_bull if brk > 0 else ob_bear).append((l[m], h[m], t))
                    break

        # fair-value gaps: fill/retest checks on older gaps, then register a gap that this bar completes
        for gaps, side, col in ((fvg_bull, 1, "fvg_bull_retest"), (fvg_bear, -1, "fvg_bear_retest")):
            keep = []
            for g in gaps:
                lo, hi, born = g
                if t - born > zone_max_age or (l[t] <= lo if side > 0 else h[t] >= hi):
                    continue
                if (l[t] <= hi and c[t] > hi) if side > 0 else (h[t] >= lo and c[t] < lo):
                    out[col][t] = True
                keep.append(g)
            gaps[:] = keep
        if t >= 2 and l[t] > h[t - 2]:
            fvg_bull.append((h[t - 2], l[t], t))
        elif t >= 2 and h[t] < l[t - 2]:
            fvg_bear.append((h[t], l[t - 2], t))
        out["fvg_bull_open"][t] = len(fvg_bull)
        out["fvg_bear_open"][t] = len(fvg_bear)
    zones = {"fvg_bull": fvg_bull, "fvg_bear": fvg_bear, "ob_bull": ob_bull, "ob_bear": ob_bear}
    return out, events, zones, pivots


def structure(df, swing_n=3, zone_max_age=60):
    """Per-bar smart-money structure, each value knowable at that bar's close.

    Swing pivots are fractals over n bars each side, usable n bars later. A close through the last
    usable swing high/low is a BOS (with the running trend) or CHoCH (against it). A sweep trades through
    that swing level and closes back inside. FVGs (three-bar gaps) stay open until traded through; an
    order block is the last opposite-colour bar before a break, retested when price comes back into it and
    closes beyond it. Zones expire after `zone_max_age` bars."""
    out = _structure_walk(df, swing_n, zone_max_age)[0]
    return pd.DataFrame(out, index=df.index)[STRUCTURE_COLUMNS]


def structure_snapshot(df, swing_n=3, zone_max_age=60):
    """The structure as of df's last bar, for a chart: every break/sweep event, the confirmed swing pivots,
    and the FVG / order-block zones still open at that bar. Rows are bar positions in df."""
    out, events, zones, pivots = _structure_walk(df, swing_n, zone_max_age)
    return {
        "trend": int(out["struct_trend"][-1]) if len(df) else 0,
        "events": [{"i": t, "type": typ, "dir": d, "level": float(lvl)} for t, typ, d, lvl in events],
        "pivots": [{"i": i, "kind": k, "price": float(p)} for i, k, p in pivots],
        "zones": [{"kind": name, "lo": float(lo), "hi": float(hi), "born": born}
                  for name, zs in zones.items() for lo, hi, born in zs],
    }
