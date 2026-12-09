"""Basis-break exclusion shared by the 2026-12-08 sensitivity amendments (AF-20261208-22).

Flags, per symbol, the bars where a return can cross a basis error in the Mac LOCAL-PANEL:
every zero-volume placeholder bar, and the transition bars of every >=10% break in
research/out/basis-scan-20261208/local_panel_all.csv (spike: every bar; stretch: first and last;
seam: first). `filtered(per_symbol)` wraps a study's frozen per_symbol and removes every window
[t-5, t+h+1] touching a flagged bar from both its eligible panel and its events.
"""
import csv
import math
import pathlib
from collections import defaultdict

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[3]
BREAKS = ROOT / "research/out/basis-scan-20261208/local_panel_all.csv"
MIN_LOG_RATIO = math.log(1.10)


def break_flags():
    flags = defaultdict(set)
    with open(BREAKS) as fh:
        for r in csv.DictReader(fh):
            if abs(math.log(float(r["ratio"]))) < MIN_LOG_RATIO:
                continue
            start, end = pd.Timestamp(r["start"]), pd.Timestamp(r["end"])
            flags[r["symbol"]].add(start)
            if r["kind"] in ("spike", "stretch"):
                flags[r["symbol"]].add(end)
            if r["kind"] == "spike":
                flags[r["symbol"]].update(pd.bdate_range(start, end))
    return flags


def filtered(per_symbol, horizons, flags):
    stats = {"events_dropped": 0, "events_kept": 0}

    def wrapped(sym, g, *rest):
        panel, events = per_symbol(sym, g, *rest)
        gg = g.set_index("date").sort_index()
        gg = gg[~gg.index.duplicated(keep="last")]
        dates = pd.DatetimeIndex(gg.index)
        bad = (gg["volume"].to_numpy(float) == 0) | dates.isin(list(flags.get(sym, ())))
        cbad = np.concatenate([[0], np.cumsum(bad)])
        n, idx = len(dates), np.arange(len(dates))
        pos = {d: i for i, d in enumerate(dates)}
        badwin = {}
        for h in horizons:
            lo, hi = np.maximum(0, idx - 5), np.minimum(n, idx + h + 2)
            badwin[h] = (cbad[hi] - cbad[lo]) > 0
            panel[f"elig{h}"] = panel[f"elig{h}"].to_numpy() & ~badwin[h]
        kept = []
        for e in events:
            if badwin[e[1]][pos[pd.Timestamp(e[3])]]:
                stats["events_dropped"] += 1
            else:
                kept.append(e)
        stats["events_kept"] += len(kept)
        return panel, kept

    return wrapped, stats
