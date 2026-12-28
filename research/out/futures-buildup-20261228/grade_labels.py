"""Grade the four futures buildup labels (PREREGISTRATION.md, AF-20261113-03). Read-only.

Run outside 09:00-16:00 and 18:50-00:30 IST:  python research/out/futures-buildup-20261228/grade_labels.py [--selftest]
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, "src/server")
from signal_eval import calibrated_nw, holm  # noqa: E402

START, END, HS, COST = "2021-01-01", "2026-12-24", (1, 5, 10), 0.0050
LABELS = ("long_buildup", "short_buildup", "short_covering", "long_unwinding")
PAIRS = (("long_buildup", "short_covering"), ("short_buildup", "long_unwinding"))


def frame(rows, columns: list) -> pd.DataFrame:
    """db_compat rows are dicts: pandas would match `columns` to their keys and leave every renamed one blank."""
    df = pd.DataFrame([tuple(r.values()) if isinstance(r, dict) else r for r in rows], columns=columns)
    if df.empty or df[["symbol", "d"]].isna().any().any():
        raise ValueError("empty load or blank symbol/date: a join on it multiplies every row by every other")
    return df


def matched_oi_change(fut: pd.DataFrame) -> pd.DataFrame:
    """Open-interest change per symbol-day over the contracts present on both that session and the stock's previous one."""
    f = fut.sort_values(["symbol", "d"])
    days = f[["symbol", "d"]].drop_duplicates()
    days["prev"] = days.groupby("symbol")["d"].shift(1)
    m = f.merge(days, on=["symbol", "d"], validate="m:1").merge(
        f.rename(columns={"d": "prev", "oi": "oi0"}), on=["symbol", "prev", "e"], validate="1:1")
    g = m.groupby(["symbol", "d"])[["oi", "oi0"]].sum().reset_index()
    g = g[g["oi0"] > 0]
    return g.assign(chg=g["oi"] / g["oi0"] - 1)[["symbol", "d", "chg"]]


def label(ret: pd.Series, chg: pd.Series) -> np.ndarray:
    return np.select([(ret > 0) & (chg > 0), (ret < 0) & (chg > 0), (ret > 0) & (chg < 0), (ret < 0) & (chg < 0)], LABELS, default="")


def add_returns(px: pd.DataFrame) -> pd.DataFrame:
    px = px.sort_values(["symbol", "d"]).reset_index(drop=True)
    g = px.groupby("symbol", sort=False)
    px["ret1"] = np.where((px["sus"] == 0) & (g["sus"].shift(1) == 0), g["close"].pct_change(), np.nan)
    px["adt"] = (px["close"] * px["volume"]).groupby(px["symbol"]).transform(lambda s: s.rolling(20, min_periods=15).median())
    for h in HS:
        bad = (px["sus"] != 0) | (g["sus"].shift(-1).fillna(1) != 0) | (g["sus"].shift(-h).fillna(1) != 0)
        px[f"fwd{h}"] = np.where(bad, np.nan, g["close"].shift(-h) / g["open"].shift(-1) - 1)
    return px


def per_date(df: pd.DataFrame, h: int, clip: bool = True) -> pd.DataFrame:
    """One row per date: each label's mean return minus the mean of all labelled names, and the two label differences."""
    d = df[["d", "label", f"fwd{h}"]].dropna().rename(columns={f"fwd{h}": "y"})
    d = d[d.groupby("d")["y"].transform("size") >= 50].copy()
    if clip:
        q = d.groupby("d")["y"]
        d["y"] = d["y"].clip(q.transform(lambda s: s.quantile(.01)), q.transform(lambda s: s.quantile(.99)))
    t = d.pivot_table(index="d", columns="label", values="y", aggfunc=["mean", "size"])
    m = t["mean"].where(t["size"] >= 5).reindex(columns=LABELS)
    out = m.sub(d.groupby("d")["y"].mean(), axis=0)
    for a, b in PAIRS:
        out[f"{a} - {b}"] = m[a] - m[b]
    return out.sort_index()


def grade(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for h in HS:
        s, raw = per_date(df, h), per_date(df, h, clip=False)
        for c in s:
            x = s[c].dropna()
            r = calibrated_nw(x, h)
            half = len(x) // 2
            yrs = x.groupby(x.index.str[:4]).mean()
            rows.append(dict(what=c, h=h, dates=len(x), effective=round(len(x) / h, 1), mean_pct=x.mean() * 100, raw_pct=raw[c].mean() * 100,
                             t=r["t_nw"], p=r["p_cal"], half1=x.iloc[:half].mean() * 100, half2=x.iloc[half:].mean() * 100,
                             years_same=f"{int((np.sign(yrs) == np.sign(x.mean())).sum())}/{len(yrs)}", net50_pct=(x.mean() - COST) * 100))
    out = pd.DataFrame(rows)
    out["holm"] = holm(out["p"].tolist())
    return out


def selftest() -> None:
    assert frame([{"symbol": "A", "trade_date": "1"}], ["symbol", "d"]).values.tolist() == [["A", "1"]]
    try:
        frame([{"symbol": "A", "trade_date": None}], ["symbol", "d"])
        raise AssertionError("a blank date was accepted")
    except ValueError:
        pass
    fut = pd.DataFrame([("A", "1", "x", 100.), ("A", "1", "y", 10.), ("A", "2", "y", 20.), ("A", "2", "z", 900.)], columns=["symbol", "d", "e", "oi"])
    assert matched_oi_change(fut)["chg"].tolist() == [1.0]  # only contract y is on both days: a rollover is not a buildup
    assert list(label(pd.Series([1, -1, 1, -1, 0.]), pd.Series([1, 1, -1, -1, 1.]))) == [*LABELS, ""]
    px = add_returns(pd.DataFrame({"symbol": "A", "d": list("123"), "open": [9., 10, 20], "close": [10., 11, 22], "volume": 1., "sus": 0}))
    assert abs(px["fwd1"].iloc[0] - 0.10) < 1e-12 and np.isnan(px["fwd1"].iloc[2])  # next open to that session's close
    rng = np.random.default_rng(1)
    n = 60 * 400
    df = pd.DataFrame({"d": np.repeat([f"20{20 + i // 100}-{i:03d}" for i in range(400)], 60), "label": rng.choice(LABELS, n), "y": rng.normal(0, .02, n)})
    df["y"] += np.where(df["label"] == "long_buildup", .004, 0)
    for h in HS:
        df[f"fwd{h}"] = df["y"]
    r = grade(df).set_index(["what", "h"])
    assert r.loc[("long_buildup", 1), "holm"] and abs(r.loc[("long_buildup", 1), "mean_pct"] - .3) < .06  # planted 0.4%, less its quarter share
    assert not r.loc[("short_buildup - long_unwinding", 1), "holm"]
    print("selftest ok")


def main() -> None:
    import db_compat
    conn = db_compat.connect()
    conn.execute("SET statement_timeout = '120s'")
    fut = frame(conn.execute("SELECT symbol, trade_date::text, expiry::text, open_interest FROM stock_futures_eod_history "
                                    "WHERE instrument = 'STK' AND trade_date BETWEEN ? AND ?", (START, END)).fetchall(), ["symbol", "d", "e", "oi"])
    px = frame(conn.execute("SELECT symbol, date::text, open, close, volume, COALESCE(is_suspect, 0) FROM stock_ohlcv WHERE symbol = ANY(?) "
                                   "AND date BETWEEN (CAST(? AS date) - 60) AND CAST(? AS date)", (sorted(fut["symbol"].unique()), START, END)).fetchall(),
                      ["symbol", "d", "open", "close", "volume", "sus"])
    conn.close()
    fut["oi"] = fut["oi"].astype(float)
    px[["open", "close", "volume"]] = px[["open", "close", "volume"]].astype(float)
    df = matched_oi_change(fut).merge(add_returns(px), on=["symbol", "d"], validate="1:1")
    df = df[(df["chg"].abs() <= 1) & (df["adt"] >= 5e7) & (df["close"] >= 15)].copy()
    df["label"] = label(df["ret1"], df["chg"])
    df = df[df["label"] != ""]
    pd.set_option("display.width", 220)
    print(f"panel {len(df):,} symbol-days, {df['symbol'].nunique()} names, {df['d'].nunique()} dates, {df['d'].min()}..{df['d'].max()}")
    print(df["label"].value_counts(normalize=True).round(3).to_dict())
    out = grade(df)
    print(out.round(3).to_string(index=False))
    out.to_csv(Path(__file__).with_name("results.csv"), index=False)
    rng = np.random.default_rng(0)
    ctl = df.assign(label=df.groupby("d")["label"].transform(lambda s: rng.permutation(s.to_numpy())))
    print("\ncontrol: labels shuffled within each date\n" + grade(ctl)[["what", "h", "mean_pct", "t", "p", "holm"]].round(3).to_string(index=False))


if __name__ == "__main__":
    selftest() if "--selftest" in sys.argv else main()
