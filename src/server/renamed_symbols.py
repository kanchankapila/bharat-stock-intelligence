"""Count a renamed company once in panels that read every symbol of stock_ohlcv (AF-20261222-10).

A renamed company's earlier bars sit in stock_ohlcv under both tickers. A panel that keeps both weights the company
twice, and factor_backtest also books the old ticker as a -100% delisting on the day of the rename. The caller passes
its own read_df so a test or a pinned read applies here too.
"""
import sys

import pandas as pd

CLOSE_TOL = 0.005       # same date and a close within 0.5% is the same bar
MIN_COVERAGE = 0.90     # same bar as backtester.RENAMED_COVERAGE, which the survivorship fill applies
NEVER = "9999-12-31"


def _day(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s).dt.strftime("%Y-%m-%d")


def rename_pairs(isins: pd.DataFrame, stocks: pd.DataFrame) -> dict:
    """{(old, new): ticker_reused} for symbols that share an INE ISIN. The survivor is the symbol listed ACTIVE under
    that ISIN, then the one the exchange file showed last under it. ticker_reused marks an old symbol that now belongs
    to another company (TATAMOTORS after the 2025 demerger), whose later bars are its own."""
    seen: dict[str, dict] = {}
    by_isin: dict[str, dict] = {}
    for sym, isin, last in zip(isins["symbol"], isins["isin"], isins["last_seen"]):
        if str(isin).startswith("INE"):
            seen.setdefault(sym, {})[isin] = str(last)[:10]
            by_isin.setdefault(isin, {})[sym] = (False, str(last)[:10])
    active = set(stocks.loc[stocks["status"] == "ACTIVE", "symbol"])
    for sym, isin, status in zip(stocks["symbol"], stocks["isin"], stocks["status"]):
        if isin and str(isin).startswith("INE"):
            by_isin.setdefault(isin, {})[sym] = (status == "ACTIVE", seen.get(sym, {}).get(isin, ""))
    out: dict = {}
    for isin, syms in by_isin.items():
        if len(syms) < 2:
            continue
        new = max(sorted(syms), key=lambda s: syms[s])
        for old in set(syms) - {new}:
            later = any(i != isin and last > syms[old][1] for i, last in seen.get(old, {}).items())
            out[(old, new)] = out.get((old, new), False) or old in active or later
    return out


def never_traded_aliases(isins: pd.DataFrame, stocks: pd.DataFrame) -> set:
    """Retired nse_stocks spellings (LARSEN, MAHINDRA, NESTLE) that the exchange file has never shown as a ticker. Their
    bars are a vendor's second copy of a listed company, on its own dividend basis, so the bar-by-bar proof above
    does not match them; a symbol the exchange never listed is not a stock in any panel."""
    retired = stocks[(stocks["status"] != "ACTIVE") & stocks["isin"].astype(str).str.startswith("INE")]
    return set(retired["symbol"]) - set(isins["symbol"])


def plan_renamed(bars: pd.DataFrame, pairs: dict) -> dict:
    """{old: {'new', 'upto'}}: the old symbol's bars up to `upto` are already held under `new`. Proven bar by bar,
    never from the ISIN alone, so a history on another price scale (NOVARTIND / EVONILE) is left in the panel."""
    held = bars[bars["symbol"].isin({s for p in pairs for s in p})]
    closes = {s: g.drop_duplicates("date").set_index("date")["close"].astype(float) for s, g in held.groupby("symbol")}
    plan: dict = {}
    for (old, new), reused in sorted(pairs.items()):
        a, b = closes.get(old), closes.get(new)
        if a is None or b is None:
            continue
        common = a.index.intersection(b.index)
        same = common[((a[common] / b[common] - 1).abs() <= CLOSE_TOL).to_numpy()]
        if not len(same) or len(same) < MIN_COVERAGE * (a.index <= same.max()).sum():
            print(f"[RenamedSymbols] {old} -> {new}: {len(same)} of {len(a)} bars match; both kept")
            continue
        if old not in plan or len(same) > plan[old]["bars"]:
            plan[old] = {"new": new, "upto": same.max() if reused else NEVER, "bars": len(same)}
    return plan


def drop_renamed_duplicates(bars: pd.DataFrame, read_df) -> tuple[pd.DataFrame, dict]:
    """(bars without the duplicated history, plan). `bars` carries symbol, close and date as 'YYYY-MM-DD' text."""
    if bars.empty:
        return bars, {}
    try:
        isins = read_df("SELECT symbol, isin, last_seen FROM nse_symbol_isin")
        stocks = read_df("SELECT symbol, isin, status FROM nse_stocks")
        plan = plan_renamed(bars, rename_pairs(isins, stocks))
        aliases = never_traded_aliases(isins, stocks) & set(bars["symbol"]) if len(isins) else set()
    except Exception as e:                                  # noqa: BLE001
        print(f"[RenamedSymbols] WARNING: rename check skipped ({str(e)[:110]}); renamed companies are counted twice.",
              file=sys.stderr)
        return bars, {}
    if aliases:
        print(f"[RenamedSymbols] dropped {len(aliases)} retired spellings the exchange never listed: "
              f"{', '.join(sorted(aliases))}")
        bars = bars[~bars["symbol"].isin(aliases)]
    if not plan:
        return bars, plan
    dup = bars["date"] <= bars["symbol"].map({o: p["upto"] for o, p in plan.items()}).fillna("")
    print(f"[RenamedSymbols] dropped {int(dup.sum()):,} bars held twice under {len(plan)} old tickers")
    return bars[~dup], plan


def carry_to_new_symbol(df: pd.DataFrame, plan: dict, date_col: str = "date", unique: bool = True) -> pd.DataFrame:
    """Dated side data stored under the old ticker, relabelled to the new one. With `unique`, a (symbol, date) the
    new ticker already has wins; event tables (several rows a day) pass unique=False."""
    old = df[df["symbol"].isin(plan)] if plan else df.iloc[:0]
    if old.empty:
        return df
    moved = old[_day(old[date_col]) <= old["symbol"].map({o: p["upto"] for o, p in plan.items()})]
    rest = df.drop(index=moved.index)
    moved = moved.assign(symbol=moved["symbol"].map({o: p["new"] for o, p in plan.items()}))
    if unique:
        have = pd.MultiIndex.from_arrays([rest["symbol"], _day(rest[date_col])])
        key = pd.MultiIndex.from_arrays([moved["symbol"], _day(moved[date_col])])
        moved = moved[~key.isin(have) & ~key.duplicated()]
    return pd.concat([rest, moved], ignore_index=True)
